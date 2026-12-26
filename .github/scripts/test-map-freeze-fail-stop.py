#!/usr/bin/env python3
"""Check production watchdog fail-stop with synthetic maps in isolated processes.

Linux and Windows preprocessor branches are compiled against adapters. This is
not a real hung-map/native Windows test. Fatal cases kill only the test child.
"""
import argparse
import os
from pathlib import Path
import resource
import signal
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]

PREFIX = r'''
#if FELSORIA_WINDOWS_MODEL
#define WIN32
#endif
#include <chrono>
#include <ctime>
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstdlib>
#include <map>
#include <string>
#include <vector>
using uint32=std::uint32_t;
namespace boost { namespace system { struct error_code { bool error=false; bool operator!() const { return !error; } }; } namespace posix_time { int seconds(int n){return n;} } }
#define LOG_FILTER_WORLDSERVER 0
#define TC_LOG_ERROR(...) do {} while(0)
#define ASSERT(x) assert(x)
bool m_worldCrashChecker=false;
struct World { static std::atomic<uint32> m_worldLoopCounter; };
std::atomic<uint32> World::m_worldLoopCounter{1};
uint32 _worldLoopCounter=0,_lastChangeMsTime=0,_maxCoreStuckTimeInMs=10,_maxMapStuckTimeInMs=10;
uint32 getMSTime(){return 100;}
uint32 getMSTimeDiff(uint32 a,uint32 b){return b-a;}
std::vector<uint32> _lastMapChangeMsTime(1),_mapLoopCounter(1,1),_lastZoneChangeMsTime(1),_zoneLoopCounter(1,1);
struct Map { bool zones=false; std::atomic<uint32> m_mapLoopCounter{1}; bool CanCreatedZone(){return zones;} uint32 GetInstanceId(){return 0;} };
using InstancedMaps=std::map<uint32,Map*>;
struct MapInstanced:Map { InstancedMaps m_InstancedMaps; };
struct Manager { Map* current=nullptr; Map* FindBaseMap(uint32){return current;} } manager;
auto* sMapMgr=&manager;
struct Timer { int scheduled=0;void expires_from_now(int){};template<class F>void async_wait(F){++scheduled;} } _freezeCheckTimer;

using SystemClock=std::chrono::system_clock;
int GetPID(){return 42;}
struct Log { template<class... A>void outFreeze(A...){ } } logger;auto* sLog=&logger;
'''

MAIN = r'''
int main(int argc,char** argv){
 assert(argc==2);std::string mode=argv[1];Map map,child;MapInstanced instances;
 if(mode=="instance-stuck"||mode=="instance-active"){instances.zones=true;instances.m_InstancedMaps[0]=&child;manager.current=&instances;}else manager.current=&map;
 if(mode=="base-active")map.m_mapLoopCounter=2;
 if(mode=="instance-active")child.m_mapLoopCounter=2;
 if(mode=="error") { FreezeDetectorHandler({true});assert(!_freezeCheckTimer.scheduled);return 0; }
 if(mode=="crash-check") {m_worldCrashChecker=true;FreezeDetectorHandler({});assert(!_freezeCheckTimer.scheduled);return 0;}
 if(mode=="missing")manager.current=nullptr;
 if(mode=="boundary")_lastMapChangeMsTime[0]=90;
 if(mode=="world-stuck"){_worldLoopCounter=1;_lastChangeMsTime=0;}
 if(mode=="zero-zone") {instances.zones=true;instances.m_InstancedMaps[0]=&child;manager.current=&instances;child.m_mapLoopCounter=0;}
 FreezeDetectorHandler({});assert(_freezeCheckTimer.scheduled==1);
 if(mode=="base-active")assert(_lastMapChangeMsTime[0]==100&&_mapLoopCounter[0]==2);
 if(mode=="instance-active")assert(_lastZoneChangeMsTime[0]==100&&_zoneLoopCounter[0]==2);
 if(mode=="missing")assert(_lastMapChangeMsTime[0]==100&&_mapLoopCounter[0]==0);
}
'''

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--sanitizers', action='store_true')
    args = cli.parse_args()
    source = (ROOT / 'src/server/worldserver/Main.cpp').read_text()
    signature = 'void FreezeDetectorHandler(const boost::system::error_code& error)\n{'
    start = source.index(signature)
    brace = source.index('{', start)
    depth, end = 1, brace + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    body = source[start:end]
    for forbidden in ['native_handle', 'detach(', 'pthread_cancel', 'TerminateThread', 'new std::thread']:
        assert forbidden not in body, forbidden
    assert body.count('std::abort();') == 2
    assert 'GetIntDefault("MaxCoreStuckTime", 0)' in source
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    with tempfile.TemporaryDirectory(prefix='felsoria-map-freeze-') as name:
        tmp = Path(name)
        (tmp / 'test.cpp').write_text(PREFIX + body + MAIN)
        for windows in [0, 1]:
            binary = tmp / ('watchdog-' + str(windows))
            command = ['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-pthread',
                       '-DFELSORIA_WINDOWS_MODEL=' + str(windows)]
            if args.sanitizers:
                command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
            subprocess.run(command + [str(tmp / 'test.cpp'), '-o', str(binary)], check=True)
            env = os.environ.copy()
            env.setdefault('ASAN_OPTIONS', 'detect_leaks=1:halt_on_error=1')
            cases = ['base-active', 'instance-active', 'error', 'crash-check', 'missing', 'zero-zone',
                     'boundary', 'base-stuck', 'instance-stuck', 'world-stuck']
            for mode in cases:
                result = subprocess.run([str(binary), mode], env=env, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, timeout=10)
                expected = -signal.SIGABRT if mode.endswith('stuck') else 0
                assert result.returncode == expected, (windows, mode, result.returncode, result.stdout.decode())
                print('PASS production watchdog branch', windows, mode, 'exit', result.returncode)


if __name__ == '__main__':
    main()
