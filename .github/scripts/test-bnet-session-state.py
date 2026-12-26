#!/usr/bin/env python3
"""Exercise production session state handlers directly with tracked adapters.

No sockets, protocol messages or server are used. Ticket lookup, protocol types,
database, listener and random-byte provider are fixtures. The existing validation
branches and state-changing handler bodies are extracted unchanged.
"""
import argparse
import os
from pathlib import Path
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
#include <arpa/inet.h>
#include <array>
#include <cassert>
#include <cstdint>
#include <cstring>
#include <functional>
#include <iostream>
#include <map>
#include <memory>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>
using uint8=std::uint8_t;using uint32=std::uint32_t;using uint64=std::uint64_t;using int32=std::int32_t;
#define UI64LIT(x) UINT64_C(x)
#define TC_LOG_TRACE(...) do {} while(0)
#define TC_LOG_DEBUG(...) do {} while(0)
#define TC_LOG_ERROR(...) do {} while(0)
enum {ERROR_OK,ERROR_DENIED,ERROR_RISK_ACCOUNT_LOCKED,ERROR_PARENTAL_CONTROL_RESTRICTION,
 ERROR_GAME_ACCOUNT_BANNED,ERROR_GAME_ACCOUNT_SUSPENDED,ERROR_RPC_MALFORMED_REQUEST,ERROR_RPC_NOT_IMPLEMENTED};
struct EntityId {uint64 low=0,high=0;void set_low(uint64 n){low=n;}void set_high(uint64 n){high=n;}};
struct Options {bool field_privacy_info()const{return true;}bool field_game_level_info()const{return true;}bool field_game_status()const{return true;}};
struct Node {
 std::string name;bool banned=false,suspended=false;
 Node* mutable_state(){return this;}Node* mutable_tags(){return this;}Node* mutable_privacy_info(){return this;}
 Node* mutable_game_level_info(){return this;}Node* mutable_game_status(){return this;}
 void set_name(std::string s){name=s;}void set_program(uint32){}void set_game_level_info_tag(uint32){}void set_game_status_tag(uint32){}
 void set_is_suspended(bool b){suspended=b;}void set_is_banned(bool b){banned=b;}void set_suspension_expires(uint64){}
 void set_is_using_rid(bool){}void set_is_real_id_visible_for_view_friends(bool){}void set_is_hidden_from_friend_finder(bool){}void set_privacy_info_tag(uint32){}
};
namespace authentication {namespace v1 {
 struct VerifyWebCredentialsRequest {std::string web_credentials()const{return "fixture";}};
 struct LogonResult {uint32 error=99;EntityId account,game;
  void set_error_code(uint32 n){error=n;}EntityId* mutable_account_id(){return &account;}EntityId* add_game_account_id(){return &game;}
  void set_geoip_country(std::string const&){}void set_session_key(uint8 const*,int){}
 };
 struct AuthenticationListener {};
}}
namespace account {namespace v1 {
 struct GetAccountStateRequest {Options options()const{return {};}};using GetAccountStateResponse=Node;
 using GetGameAccountStateRequest=GetAccountStateRequest;using GetGameAccountStateResponse=Node;
}}
struct Variant {};
struct Attribute {std::string key="Command_Probe";Variant data;std::string const& name()const{return key;}Variant const& value()const{return data;}};
namespace game_utilities {namespace v1 {
 struct ClientRequest {Attribute attr;int32 attribute_size()const{return 1;}Attribute const& attribute(int32)const{return attr;}};
 struct ClientResponse {uint32 selected=0;};
 struct GetAllValuesForAttributeRequest {std::string attribute_key()const{return "Command_RealmListRequest_v1_b9";}};
 struct GetAllValuesForAttributeResponse {};
}}
struct Regions {int calls=0;void WriteSubRegions(game_utilities::v1::GetAllValuesForAttributeResponse*){++calls;}} regions;
auto* sRealmList=&regions;
bool keyFailure=false;
struct BigNumber {
 void SetRand(int n){assert(n==512);if(keyFailure)throw std::runtime_error("fixture provider");}
 std::unique_ptr<uint8[]> AsByteArray(int n){assert(n==64);return std::unique_ptr<uint8[]>(new uint8[n]());}
};
struct PreparedStatement {void setUInt32(int index,uint32){assert(index==0);}};
struct Field {std::string value;char const* GetCString(){return value.c_str();}};
struct Rows {std::array<Field,2> fields;Field* Fetch(){return fields.data();}bool NextRow(){return false;}};
using PreparedQueryResult=std::shared_ptr<Rows>;
constexpr int LOGIN_SEL_ACCOUNT_IP_ACCESS=1;
struct DB {PreparedQueryResult rows;int calls=0;
 PreparedStatement* GetPreparedStatement(int n){assert(n==LOGIN_SEL_ACCOUNT_IP_ACCESS);return new PreparedStatement;}
 PreparedQueryResult Query(PreparedStatement* p){std::unique_ptr<PreparedStatement> owner(p);++calls;return rows;}
} LoginDatabase;
struct Listener {std::function<void(authentication::v1::LogonResult const*)> notify;int calls=0;
 void OnLogonComplete(authentication::v1::LogonResult const* r){++calls;if(notify)notify(r);}
} listener;
template<class T,class S>Listener& Service(S*){return listener;}
namespace Battlenet {
struct Session {
 struct AccountInfo {
  static int alive;uint32 Id=0,Pid=0,UnbanDate=0;std::string Login="fixture",DisplayName="display",LastIP="198.51.100.10",LockCountry;
  bool IsLockedToIP=false,IsActivated=true,IsBanned=false,IsSuspended=false;
  AccountInfo(){++alive;}~AccountInfo(){--alive;}
 };
 std::unique_ptr<AccountInfo> _accountInfo{new AccountInfo};bool _authed=false;std::string _ipCountry="HU";
 struct Address {std::string to_string(){return "198.51.100.10";}};
 Address GetRemoteIpAddress(){return {};}std::string GetClientInfo(){return "fixture";}
 uint32 GetAccountId()const;
 using ClientRequestHandler=uint32(Session::*)(std::unordered_map<std::string,Variant const*>const&,game_utilities::v1::ClientResponse*);
 static std::unordered_map<std::string,ClientRequestHandler> const ClientRequestHandlers;
 uint32 Probe(std::unordered_map<std::string,Variant const*>const&,game_utilities::v1::ClientResponse* r){assert(_authed&&_accountInfo);r->selected=_accountInfo->Id;return ERROR_OK;}
 uint32 HandleVerifyWebCredentials(authentication::v1::VerifyWebCredentialsRequest const*);
 uint32 HandleGetAccountState(account::v1::GetAccountStateRequest const*,account::v1::GetAccountStateResponse*);
 uint32 HandleGetGameAccountState(account::v1::GetGameAccountStateRequest const*,account::v1::GetGameAccountStateResponse*);
 uint32 HandleProcessClientRequest(game_utilities::v1::ClientRequest const*,game_utilities::v1::ClientResponse*);
 uint32 HandleGetAllValuesForAttribute(game_utilities::v1::GetAllValuesForAttributeRequest const*,game_utilities::v1::GetAllValuesForAttributeResponse*);
'''

MIDDLE = r'''
};
int Session::AccountInfo::alive=0;
std::unordered_map<std::string,Session::ClientRequestHandler> const Session::ClientRequestHandlers={{"Command_Probe",&Session::Probe}};
}
struct Tickets {std::unique_ptr<Battlenet::Session::AccountInfo> next;std::function<void()> observe;
 std::unique_ptr<Battlenet::Session::AccountInfo> VerifyLoginTicket(std::string const&){if(observe)observe();return std::move(next);}
} tickets;
auto& sLoginService=tickets;
'''

TEST = r'''
using Session=Battlenet::Session;
auto identity(uint32 id)->std::unique_ptr<Session::AccountInfo>{auto p=std::make_unique<Session::AccountInfo>();p->Id=id;return p;}
uint32 verify(Session& s){authentication::v1::VerifyWebCredentialsRequest request;return s.HandleVerifyWebCredentials(&request);}
void denied(Session& s){
 account::v1::GetAccountStateRequest a;account::v1::GetAccountStateResponse ar;
 account::v1::GetGameAccountStateRequest g;account::v1::GetGameAccountStateResponse gr;
 game_utilities::v1::ClientRequest c;game_utilities::v1::ClientResponse cr;
 game_utilities::v1::GetAllValuesForAttributeRequest v;game_utilities::v1::GetAllValuesForAttributeResponse vr;
 assert(s.HandleGetAccountState(&a,&ar)==ERROR_DENIED);assert(s.HandleGetGameAccountState(&g,&gr)==ERROR_DENIED);
 assert(s.HandleProcessClientRequest(&c,&cr)==ERROR_DENIED);assert(s.HandleGetAllValuesForAttribute(&v,&vr)==ERROR_DENIED);
 assert(s.GetAccountId()==0 && gr.name.empty() && cr.selected==0);
}
void reset(){tickets.next.reset();tickets.observe={};listener.notify={};listener.calls=0;LoginDatabase.rows.reset();LoginDatabase.calls=0;keyFailure=false;}
void check(std::string const& mode){
 reset();
 {
  Session s;denied(s);
  tickets.next=identity(42);assert(verify(s)==ERROR_OK && s.GetAccountId()==42);
  int completed=listener.calls;
  tickets.next=identity(99);
  if(mode=="missing")tickets.next.reset();
  if(mode=="ip") {tickets.next->IsLockedToIP=true;tickets.next->LastIP="198.51.100.20";}
  if(mode=="country")tickets.next->LockCountry="GB";
  if(mode=="inactive")tickets.next->IsActivated=false;
  if(mode=="banned")tickets.next->IsBanned=true;
  if(mode=="suspended")tickets.next->IsSuspended=true;
  if(mode=="access-denied"||mode=="access-ok"||mode=="access-empty")tickets.next->Pid=7;
  if(mode=="access-denied"||mode=="access-ok") {
   LoginDatabase.rows=std::make_shared<Rows>();std::string ip=mode=="access-ok"?"198.51.100.10":"198.51.100.20";
   LoginDatabase.rows->fields={Field{ip},Field{ip}};
  }
  if(mode=="ip-ok")tickets.next->IsLockedToIP=true;
  if(mode=="country-ok")tickets.next->LockCountry="HU";
  tickets.observe=[&]{assert(!s._authed && !s._accountInfo);denied(s);};
  listener.notify=[&](authentication::v1::LogonResult const* r){assert(s._authed&&s._accountInfo&&s.GetAccountId()==99&&r->account.low==99&&r->error==0);};
  if(mode=="throw-lookup")tickets.observe=[&]{assert(!s._authed&&!s._accountInfo);throw std::runtime_error("lookup fixture");};
  if(mode=="throw-key")keyFailure=true;
  bool threw=false;uint32 result=ERROR_DENIED;
  try {result=verify(s);}catch(std::runtime_error const&){threw=true;}
  bool success=mode=="success"||mode=="ip-ok"||mode=="country-ok"||mode=="access-ok"||mode=="access-empty";
  if(success){
   assert(result==ERROR_OK && listener.calls==completed+1 && s.GetAccountId()==99);
   account::v1::GetGameAccountStateRequest g;account::v1::GetGameAccountStateResponse response;
   assert(s.HandleGetGameAccountState(&g,&response)==ERROR_OK && response.name=="display");
   game_utilities::v1::ClientRequest c;game_utilities::v1::ClientResponse cr;
   assert(s.HandleProcessClientRequest(&c,&cr)==ERROR_OK && cr.selected==99);
  }else{
   assert(threw==(mode=="throw-lookup"||mode=="throw-key"));
   if(!threw){uint32 expected=ERROR_RISK_ACCOUNT_LOCKED;
    if(mode=="missing")expected=ERROR_DENIED;
    if(mode=="inactive")expected=ERROR_PARENTAL_CONTROL_RESTRICTION;
    if(mode=="banned")expected=ERROR_GAME_ACCOUNT_BANNED;
    if(mode=="suspended")expected=ERROR_GAME_ACCOUNT_SUSPENDED;
    assert(result==expected);
   }
   assert(!s._authed&&!s._accountInfo&&listener.calls==completed);denied(s);
  }
 }
 reset();assert(Session::AccountInfo::alive==0);
}
int main(int argc,char** argv){
 if(argc>1 && std::string(argv[1])=="invariant") {
  Session s;s._authed=true;s._accountInfo=identity(42);tickets.next.reset();verify(s);
  assert(!s._authed || bool(s._accountInfo));return 0;
 }
 for(auto const& mode:{"missing","ip","country","inactive","banned","suspended","access-denied","success","ip-ok","country-ok","access-ok","access-empty","throw-lookup","throw-key"})check(mode);
 {
  Session s;s._authed=true;s._accountInfo.reset();denied(s);
  s._authed=false;s._accountInfo=identity(42);denied(s);
 }
 for(int i=0;i<1000;++i)check(i%2?"success":"missing");
 {
  Session s;
  tickets.observe=[&]{assert(!s._authed&&!s._accountInfo);};
  for(uint32 i=0;i<1000;++i){
   tickets.next=i%2?identity(i+1):nullptr;
   uint32 result=verify(s);
   if(i%2)assert(result==ERROR_OK && s.GetAccountId()==i+1);
   else{assert(result==ERROR_DENIED);denied(s);}
  }
 }
 reset();
 assert(Session::AccountInfo::alive==0);
 std::cout << "PASS production session state: validation failures/success, exception ownership, four handler guards, stale states, 1000 lifecycle and 1000 same-session cycles\n";
}
'''


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source-root', type=Path, default=ROOT)
    cli.add_argument('--sanitizers', action='store_true')
    cli.add_argument('--case', choices=['all', 'invariant'], default='all')
    args = cli.parse_args()
    directory = args.source_root / 'src/server/bnetserver/Server'
    source = (directory / 'Session.cpp').read_text()
    header = (directory / 'Session.h').read_text()
    guard = function(header, 'bool IsAuthenticated() const') if 'bool IsAuthenticated() const' in header else 'bool IsAuthenticated()const{return _authed&&_accountInfo;}'
    signatures = ['uint32 Battlenet::Session::GetAccountId() const',
                  'uint32 Battlenet::Session::HandleVerifyWebCredentials(',
                  'uint32 Battlenet::Session::HandleGetAccountState(',
                  'uint32 Battlenet::Session::HandleGetGameAccountState(',
                  'uint32 Battlenet::Session::HandleProcessClientRequest(',
                  'uint32 Battlenet::Session::HandleGetAllValuesForAttribute(']
    program = PREFIX + guard + MIDDLE + '\n'.join(function(source, s) for s in signatures) + TEST
    with tempfile.TemporaryDirectory(prefix='felsoria-session-state-') as name:
        tmp = Path(name)
        cpp, binary = tmp / 'test.cpp', tmp / 'state'
        cpp.write_text(program)
        command = ['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', '-O1', '-g']
        if args.sanitizers:
            command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        subprocess.run(command + [str(cpp), '-o', str(binary)], check=True)
        env = os.environ.copy()
        env.setdefault('ASAN_OPTIONS', 'detect_leaks=1:halt_on_error=1')
        subprocess.run([str(binary), args.case], env=env, check=True, timeout=30)


if __name__ == '__main__':
    main()
