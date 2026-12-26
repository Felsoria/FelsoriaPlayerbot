#!/usr/bin/env python3
"""Direct framing/quota lifecycle tests; no sockets or encoded protocol inputs.

Uses production MessageBuffer and quota plus complete extracted session read,
update and cleanup bodies. Decoded Header metadata, clock and dispatch are
adapters. Incomplete-frame expiry follows the existing Update scheduling.
"""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def function(source, signature):
    start = source.index(signature)
    brace = source.index('{', start)
    depth, end = 1, brace + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


PREFIX = r'''
#include <algorithm>
#include <array>
#include <atomic>
#include <cassert>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <functional>
#include <iostream>
#include <limits>
#include <map>
#include <memory>
#include <new>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>
#include "IncomingBufferBudget.h"
using uint8=std::uint8_t;using uint16=std::uint16_t;using uint32=std::uint32_t;using uint64=std::uint64_t;using int32=std::int32_t;
#define ASSERT(x) assert(x)
#define TC_LOG_TRACE(...) do {} while(0)
#define MessageBuffer NativeMessageBuffer
'''

SHELL = r'''
#undef MessageBuffer
int failAllocations=0,allocationCalls=0,liveBuffers=0;
std::size_t largestRequest=0;
struct MessageBuffer:NativeMessageBuffer {
 static std::size_t checked(std::size_t n){
  if(n){++allocationCalls;largestRequest=std::max(largestRequest,n);if(failAllocations){--failAllocations;throw std::bad_alloc();}}
  assert(n<=16u*1024u*1024u);return n;
 }
 explicit MessageBuffer(std::size_t n=2048):NativeMessageBuffer(checked(n)){++liveBuffers;}
 MessageBuffer(MessageBuffer&& other)noexcept:NativeMessageBuffer(std::move(other)){++liveBuffers;}
 MessageBuffer& operator=(MessageBuffer&& other)noexcept{NativeMessageBuffer::operator=(std::move(other));return *this;}
 ~MessageBuffer(){--liveBuffers;}
};
uint32 clockMs=100;
uint32 getMSTime(){return clockMs;}
uint16 headerLength=5;
void EndianConvertReverse(uint16& n){n=headerLength;} // decoded metadata, not wire bytes
struct Metadata {uint32 payload=13,service=1;bool valid=true;} metadata;
struct Header {
 bool ParseFromArray(void const*,std::size_t n){return metadata.valid&&n==headerLength;}
 uint32 size()const{return metadata.payload;}uint32 service_id()const{return metadata.service;}
 uint32 service_hash()const{return 1;}uint32 method_id()const{return 1;}uint32 token()const{return 7;}
};
namespace tcp {struct socket {};}
struct BaseSocket {
 MessageBuffer input{4096};bool open=true,baseFailure=false;int closes=0,reads=0;
 explicit BaseSocket(tcp::socket&&){}
 bool Update(){return open&&!baseFailure;}bool IsOpen()const{return open;}
 void CloseSocket(){open=false;++closes;}void AsyncRead(){if(open)++reads;}
 MessageBuffer& GetReadBuffer(){return input;}
};
struct Dispatcher {
 int calls=0;bool fail=false;std::function<void()> observe;
 template<class S>void Dispatch(S*,uint32,uint32,uint32,MessageBuffer buffer){
  assert(buffer.GetActiveSize()==metadata.payload);++calls;if(observe)observe();if(fail)throw std::runtime_error("dispatch adapter");
 }
} sServiceDispatcher;
namespace Battlenet {
struct Session:BaseSocket {
 using BattlenetSocket=BaseSocket;
 static constexpr int32 DefaultMaxIncomingPayload=1024*1024;
 static constexpr int32 DefaultIncomingBudgetMiB=128;
 static constexpr int32 DefaultIncomingFrameTimeout=30;
 static uint32 _maxIncomingPayloadSize,_incomingFrameTimeoutMs;
 static std::shared_ptr<IncomingBufferBudget> _incomingBudget;
 IncomingBufferReservation _incomingFrame;
 uint32 _incomingFrameStarted=0;
 bool _incomingHeaderPrepared=false,_incomingPayloadPrepared=false;
 MessageBuffer _headerLengthBuffer,_headerBuffer,_packetBuffer;
 struct AccountInfo{};std::unique_ptr<AccountInfo> _accountInfo;
 uint32 _build;bool _authed;uint32 _requestToken;
 std::map<uint32,std::function<void(MessageBuffer)>> _responseCallbacks;
 explicit Session(tcp::socket&&);~Session();
 static bool ConfigureIncomingBuffers(int32,int32,int32);
 void ReleaseIncomingFrame();bool Update();void ReadHandler();
 bool ReadHeaderLengthHandler();bool ReadHeaderHandler();bool ReadDataHandler();
 std::string GetClientInfo()const{return "fixture";}
};
}
'''

TEST = r'''
using Session=Battlenet::Session;
void reset(){
 assert(liveBuffers==0);assert(Session::_incomingBudget->Used()==0);
 assert(Session::ConfigureIncomingBuffers(1024*1024,128,30));
 metadata={};headerLength=5;clockMs=100;sServiceDispatcher={};
 failAllocations=0;allocationCalls=0;largestRequest=0;
}
void prepare(Session& s){
 assert(s.ReadHeaderLengthHandler());s._headerBuffer.WriteCompleted(headerLength);
 assert(s.ReadHeaderHandler());
}
void finish(Session& s){s._packetBuffer.WriteCompleted(metadata.payload);assert(s.ReadDataHandler());}
void clean(Session const& s){
 assert(s._incomingFrame.Bytes()==0&&s._headerBuffer.GetBufferSize()==0&&s._packetBuffer.GetBufferSize()==0);
 assert(!s._incomingHeaderPrepared&&!s._incomingPayloadPrepared);
}
void chunk(Session& s,std::size_t n){
 std::vector<uint8> dummy(n,0);s.input.Normalize();assert(n<=s.input.GetRemainingSpace());
 s.input.Write(dummy.data(),n);s.ReadHandler();
}
void boundaries(){
 reset();
 for(uint32 n:{0u,1u,1024u*1024u-1,1024u*1024u,1024u*1024u+1,std::numeric_limits<uint32>::max()}){
  Session s(tcp::socket{});metadata.payload=n;assert(s.ReadHeaderLengthHandler());s._headerBuffer.WriteCompleted(headerLength);
  int before=allocationCalls;
  if(n<=1024u*1024u){assert(s.ReadHeaderHandler());assert(s._incomingFrame.Bytes()==n+headerLength);finish(s);}
  else{assert(!s.ReadHeaderHandler());assert(allocationCalls==before);}
  clean(s);assert(Session::_incomingBudget->Used()==0);
 }
 assert(Session::ConfigureIncomingBuffers(16*1024*1024,17,300));
 {Session s(tcp::socket{});metadata.payload=16*1024*1024;headerLength=65535;prepare(s);
  assert(s._headerLengthBuffer.GetBufferSize()+s._headerBuffer.GetBufferSize()+s._packetBuffer.GetBufferSize()==2u+65535u+16u*1024u*1024u);
  finish(s);clean(s);}
}
void failures(){
 reset();
 {Session s(tcp::socket{});failAllocations=1;assert(!s.ReadHeaderLengthHandler());clean(s);}
 {Session s(tcp::socket{});assert(s.ReadHeaderLengthHandler());s._headerBuffer.WriteCompleted(headerLength);failAllocations=1;assert(!s.ReadHeaderHandler());clean(s);}
 {Session s(tcp::socket{});assert(s.ReadHeaderLengthHandler());s._headerBuffer.WriteCompleted(headerLength);metadata.valid=false;assert(!s.ReadHeaderHandler());clean(s);}
 metadata.valid=true;
 {Session s(tcp::socket{});prepare(s);sServiceDispatcher.fail=true;s._packetBuffer.WriteCompleted(metadata.payload);
  try{s.ReadDataHandler();assert(false);}catch(std::runtime_error const&){}clean(s);}
 sServiceDispatcher.fail=false;
 for(bool callback:{false,true}){
  Session s(tcp::socket{});metadata.service=0xfe;prepare(s);
  if(callback)s._responseCallbacks[7]=[](MessageBuffer bytes){assert(bytes.GetActiveSize()==metadata.payload);};
  finish(s);clean(s);assert(s._responseCallbacks.empty());
 }
 metadata.service=1;
 {Session s(tcp::socket{});prepare(s);assert(Session::_incomingBudget->Used()>0);} // destruction owns outstanding credits
 assert(Session::_incomingBudget->Used()==0);
}
void fragments(){
 reset();
 {Session s(tcp::socket{});assert(s._headerLengthBuffer.GetBufferSize()==2&&s._headerBuffer.GetBufferSize()==0&&s._packetBuffer.GetBufferSize()==0);
  for(auto n:{1u,1u,2u,3u,4u,9u})chunk(s,n);
  assert(sServiceDispatcher.calls==1&&s.IsOpen());clean(s);
  for(int i=0;i<1000;++i)chunk(s,40); // two complete frames per input batch
  assert(sServiceDispatcher.calls==2001);clean(s);
 }
 {Session s(tcp::socket{});metadata.payload=1024*1024+1;chunk(s,7);assert(!s.IsOpen()&&s.closes==1);clean(s);}
}
void pressureAndExpiry(){
 reset();assert(Session::ConfigureIncomingBuffers(600000,1,1));
 {
  Battlenet::IncomingBufferReservation hold(Session::_incomingBudget);
  assert(hold.TryAdd(Session::_incomingBudget->Limit()));
  Session s(tcp::socket{});int before=allocationCalls;chunk(s,2);
  assert(!s.IsOpen()&&s.closes==1&&allocationCalls==before);clean(s);
 }
 {
  Session s(tcp::socket{});assert(s.ReadHeaderLengthHandler());
  clockMs+=1001;assert(!s.Update());clean(s);
 }
 Session a(tcp::socket{}),b(tcp::socket{});metadata.payload=600000;prepare(a);
 assert(b.ReadHeaderLengthHandler());b._headerBuffer.WriteCompleted(headerLength);
 int before=allocationCalls;assert(!b.ReadHeaderHandler());assert(allocationCalls==before);clean(b);
 clockMs=a._incomingFrameStarted+1000;assert(a.Update());
 clockMs+=1;assert(!a.Update()&&!a.IsOpen());clean(a);assert(Session::_incomingBudget->Used()==0);
 prepare(b);assert(b.Update());b.baseFailure=true;assert(!b.Update());clean(b);
 {Session s(tcp::socket{});clockMs=std::numeric_limits<uint32>::max()-500;prepare(s);clockMs=2000;assert(!s.Update());clean(s);}
}
void configuration(){
 reset();auto previous=Session::_incomingBudget;
 for(auto args:std::vector<std::array<int32,3>>{{0,128,30},{-1,128,30},{16777217,128,30},{1,0,30},{1,16385,30},{1,1,0},{1,1,301},{1048576,1,30}}){
  assert(!Session::ConfigureIncomingBuffers(args[0],args[1],args[2]));assert(Session::_incomingBudget==previous);
 }
 assert(Session::ConfigureIncomingBuffers(1,1,1));
 {Session s(tcp::socket{});metadata.payload=1;prepare(s);finish(s);clean(s);}
}
void quotaConcurrency(){
 using Budget=Battlenet::IncomingBufferBudget;using Reservation=Battlenet::IncomingBufferReservation;
 auto state=std::make_shared<Budget>(4096);std::atomic<int> accepted{0};std::vector<std::thread> threads;
 auto started=std::chrono::steady_clock::now();
 for(int i=0;i<16;++i)threads.emplace_back([&]{for(int n=0;n<10000;++n){Reservation r(state);if(r.TryAdd(1024)){++accepted;assert(state->Used()<=state->Limit());}r.Release();r.Release();}});
 for(auto& thread:threads)thread.join();
 assert(state->Used()==0&&accepted>0);
 Reservation a(state);assert(a.TryAdd(4000));assert(!a.TryAdd(std::numeric_limits<uint64>::max()));assert(state->Used()==4000);a.Release();
 std::weak_ptr<Budget> weak;{auto owned=std::make_shared<Budget>(10);weak=owned;auto r=std::make_unique<Reservation>(owned);owned.reset();assert(!weak.expired());assert(r->TryAdd(10));r.reset();assert(weak.expired());}
 std::cout<<"quota: 16 threads, 160000 attempts, elapsed "<<std::chrono::duration<double>(std::chrono::steady_clock::now()-started).count()<<" s\n";
}
int main(){boundaries();failures();fragments();pressureAndExpiry();configuration();reset();quotaConcurrency();assert(liveBuffers==0);std::cout<<"PASS incoming framing budget: limits, reservations, fragments, allocation failure, deadline, callback/dispatch and 2001 completed frames\n";}
'''


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--sanitizers', action='store_true')
    cli.add_argument('--thread-sanitizer', action='store_true')
    args = cli.parse_args()
    assert not (args.sanitizers and args.thread_sanitizer)
    source = (ROOT / 'src/server/bnetserver/Server/Session.cpp').read_text()
    header = (ROOT / 'src/server/bnetserver/Server/Session.h').read_text()
    main_source = (ROOT / 'src/server/bnetserver/Main.cpp').read_text()
    assert main_source.index('Session::ConfigureIncomingBuffers(') < main_source.index('auto listener = AsyncAcceptor::Bind')
    for constant in ['DefaultMaxIncomingPayload = 1024 * 1024', 'DefaultIncomingBudgetMiB = 128', 'DefaultIncomingFrameTimeout = 30']:
        assert constant in header
    native_buffer = (ROOT / 'src/common/Utilities/MessageBuffer.cpp').read_text()
    program = PREFIX + native_buffer + SHELL
    timer = (ROOT / 'src/common/Utilities/Timer.h').read_text()
    program += function(timer, 'inline uint32 getMSTimeDiff(')
    program += source[source.index('uint32 Battlenet::Session::_maxIncomingPayloadSize'):source.index('bool Battlenet::Session::ConfigureIncomingBuffers(')]
    signatures = ['bool Battlenet::Session::ConfigureIncomingBuffers(', 'void Battlenet::Session::ReleaseIncomingFrame()',
                  'Battlenet::Session::Session(tcp::socket&& socket)', 'bool Battlenet::Session::Update()',
                  'bool Battlenet::Session::ReadHeaderLengthHandler()', 'bool Battlenet::Session::ReadHeaderHandler()',
                  'bool Battlenet::Session::ReadDataHandler()']
    program += '\n'.join(function(source, name) for name in signatures)
    program += '\nBattlenet::Session::~Session() = default;\n'
    template_start = source.index('template<bool(Battlenet::Session::*processMethod)()')
    program += source[template_start:source.index('void Battlenet::Session::ReadHandler()', template_start)]
    program += function(source, 'void Battlenet::Session::ReadHandler()') + TEST
    with tempfile.TemporaryDirectory(prefix='felsoria-inbound-budget-') as name:
        tmp = Path(name)
        shutil.copyfile(ROOT / 'src/common/Utilities/MessageBuffer.h', tmp / 'MessageBuffer.h')
        shutil.copyfile(ROOT / 'src/server/bnetserver/Server/IncomingBufferBudget.h', tmp / 'IncomingBufferBudget.h')
        (tmp / 'Define.h').write_text('#pragma once\n#include <cstddef>\n#include <cstdint>\n#include <cstring>\nusing uint8=std::uint8_t;\n')
        cpp, binary = tmp / 'test.cpp', tmp / 'budget'
        cpp.write_text(program)
        command = ['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-pthread']
        if args.sanitizers:
            command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        if args.thread_sanitizer:
            command += ['-fsanitize=thread', '-fno-omit-frame-pointer']
        subprocess.run(command + ['-I', str(tmp), str(cpp), '-o', str(binary)], check=True)
        env = os.environ.copy()
        env.setdefault('ASAN_OPTIONS', 'detect_leaks=1:halt_on_error=1')
        env.setdefault('TSAN_OPTIONS', 'halt_on_error=1')
        subprocess.run([str(binary)], env=env, check=True, timeout=60)


if __name__ == '__main__':
    main()
