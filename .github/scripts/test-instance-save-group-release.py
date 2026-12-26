#!/usr/bin/env python3
"""Test production save release/reset/manager cleanup with tracked lifecycle adapters.

Save methods and manager cleanup bodies are extracted unchanged. Group/player
callbacks and map presence are fixtures; mutexes use the production safe_ptr.h.
No database, native dungeon or server is started. Cross-list concurrent teardown
is outside this single-owner lifecycle test.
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
// Keep the legacy native mutex unchanged; silence its existing init-order warning.
#if defined(__GNUC__)
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wreorder"
#endif
#include "safe_ptr.h"
#if defined(__GNUC__)
#pragma GCC diagnostic pop
#endif
#include <cassert>
#include <cstdint>
#include <iostream>
#include <list>
#include <map>
#include <string>
#define ASSERT(x) assert(x)
using uint32=std::uint32_t;
struct TrackedLock {
    sf::contention_free_shared_mutex<> native;
    int depth=0;
    void lock(){native.lock();++depth;}
    void unlock(){assert(depth>0);--depth;native.unlock();}
    ~TrackedLock(){assert(depth==0);} // Self-delete must never destroy a held mutex.
};
struct Counter {
    static int alive,destroyed;
    Counter(){++alive;}
    ~Counter(){--alive;++destroyed;}
};
int Counter::alive=0;int Counter::destroyed=0;
class InstanceSave;
struct Group { InstanceSave* save=nullptr;void UnbindInstance(uint32,uint32,bool); };
struct Player { InstanceSave* save=nullptr;void UnbindInstance(uint32,uint32,bool); };
struct Map { bool occupied=false;bool HavePlayers(){return occupied;} };
struct MapManager { Map* loaded=nullptr;Map* FindMap(uint32,uint32){return loaded;} } maps;
auto* sMapMgr=&maps;
struct InstanceSaveManager {
    using InstanceSaveHashMap=std::map<uint32,InstanceSave*>;
    InstanceSaveHashMap m_instanceSaveById;
    bool lock_instLists=false;
    TrackedLock _instanceSaveLock;
    ~InstanceSaveManager();
    InstanceSave* GetInstanceSave(uint32 InstanceId);
    void RemoveInstanceSave(uint32 InstanceId);
    void UnloadInstanceSave(uint32 InstanceId);
    void UnloadAll();
    void _ResetSave(InstanceSaveHashMap::iterator& itr);
};
using InstanceSaveHashMap=InstanceSaveManager::InstanceSaveHashMap;
InstanceSaveManager* sInstanceSaveMgr=nullptr;
namespace Trinity { namespace Containers {
template<class C,class K> auto MapGetValuePtr(C& c,K key)->typename C::mapped_type {
    auto it=c.find(key);return it==c.end()?nullptr:it->second;
}
}}
struct InstanceSave {
    using PlayerListType=std::list<Player*>;
    using GroupListType=std::list<Group*>;
    PlayerListType m_playerList;
    GroupListType m_groupList;
    TrackedLock _playerListLock,_groupListLock;
    Counter lifetime;
    uint32 id;
    bool m_toDelete=false;
    explicit InstanceSave(uint32 n):id(n){}
    ~InstanceSave();
    uint32 GetMapId(){return 33;}
    uint32 GetInstanceId(){return id;}
    uint32 GetDifficultyID(){return 1;}
    bool RemoveGroup(Group*);
    bool RemovePlayer(Player*);
    bool UnloadIfEmpty();
    void SetToDelete(bool);
    void AddGroup(Group*);
    void AddPlayer(Player*);
};
'''

TEST = r'''
void Group::UnbindInstance(uint32,uint32,bool){auto* old=save;save=nullptr;if(old)old->RemoveGroup(this);}
void Player::UnbindInstance(uint32,uint32,bool){auto* old=save;save=nullptr;if(old)old->RemovePlayer(this);}
InstanceSave* make(InstanceSaveManager& manager,uint32 id){
    auto* save=new InstanceSave(id);manager.m_instanceSaveById[id]=save;return save;
}
void bind(InstanceSave* save,Group& group){group.save=save;save->AddGroup(&group);}
void bind(InstanceSave* save,Player& player){player.save=save;save->AddPlayer(&player);}
void check(int expected){assert(Counter::alive==expected);}
void run(std::string const& mode){
    Group a,b;Player player;Map map;
    {
        InstanceSaveManager manager;sInstanceSaveMgr=&manager;maps.loaded=nullptr;
        auto* save=make(manager,100);bind(save,a);
        if(mode=="empty-map")maps.loaded=&map;
        if(mode=="last"||mode=="empty-map"){
            assert(!save->RemoveGroup(&a));a.save=nullptr;
            assert(manager.m_instanceSaveById.empty());check(0);
        }else if(mode=="other-group"){
            bind(save,b);assert(save->RemoveGroup(&a));a.save=nullptr;check(1);
            assert(save->m_groupList.size()==1 && manager.GetInstanceSave(100)==save);
            b.UnbindInstance(33,1,false);check(0);
        }else if(mode=="player"){
            bind(save,player);a.UnbindInstance(33,1,false);check(1);
            assert(manager.GetInstanceSave(100)==save);player.UnbindInstance(33,1,false);check(0);
        }else if(mode=="occupied"){
            maps.loaded=&map;map.occupied=true;
            assert(save->RemoveGroup(&a));a.save=nullptr;check(1);
            assert(!save->m_toDelete && manager.GetInstanceSave(100)==save);
            map.occupied=false;manager.UnloadInstanceSave(100);check(0);
        }else if(mode=="locked"){
            manager.lock_instLists=true;assert(!save->RemoveGroup(&a));a.save=nullptr;
            assert(!save->m_toDelete && manager.GetInstanceSave(100)==save);check(1);
            manager.lock_instLists=false;manager.UnloadInstanceSave(100);check(0);
        }else if(mode=="reset"){
            bind(save,b);bind(save,player);
            auto it=manager.m_instanceSaveById.begin();manager._ResetSave(it);
            assert(it==manager.m_instanceSaveById.end() && !manager.lock_instLists);
            assert(!a.save && !b.save && !player.save);check(0);
        }else if(mode=="unload"){
            bind(save,b);bind(save,player);manager.UnloadAll();
            assert(manager.m_instanceSaveById.empty() && !a.save && !b.save && !player.save);check(0);
        }else if(mode=="destructor"){
            bind(save,b);bind(save,player);check(1); // Actual manager destructor unbinds and owns final delete.
        }else if(mode=="replacement"){
            auto* next=make(manager,200);
            auto* old=a.save;a.save=next;old->RemoveGroup(&a);next->AddGroup(&a);
            assert(manager.m_instanceSaveById.size()==1 && manager.GetInstanceSave(200)==next);check(1);
            a.UnbindInstance(33,1,false);check(0);
        }else assert(false);
    }
    assert(!a.save && !b.save && !player.save);check(0);maps.loaded=nullptr;
}
int main(int argc,char** argv){
    std::string mode=argc>1?argv[1]:"all";
    if(mode!="all")run(mode);
    else {
        for(auto const& name:{"last","empty-map","other-group","player","occupied","locked","reset","unload","destructor","replacement"})run(name);
        for(int i=0;i<1000;++i)run("last");
    }
    std::cout << "PASS production InstanceSave release: " << mode << "; " << Counter::destroyed << " saves destroyed exactly once\n";
}
'''


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source-root', type=Path, default=ROOT)
    cli.add_argument('--sanitizers', action='store_true')
    cli.add_argument('--case', default='all')
    args = cli.parse_args()
    source = (args.source_root / 'src/server/game/Instances/InstanceSaveMgr.cpp').read_text()
    signatures = ['InstanceSave::~InstanceSave()', 'void InstanceSave::AddGroup(',
                  'void InstanceSave::AddPlayer(', 'bool InstanceSave::RemoveGroup(',
                  'bool InstanceSave::RemovePlayer(', 'bool InstanceSave::UnloadIfEmpty()',
                  'void InstanceSave::SetToDelete(', 'void InstanceSaveManager::RemoveInstanceSave(',
                  'InstanceSave* InstanceSaveManager::GetInstanceSave(',
                  'void InstanceSaveManager::UnloadInstanceSave(', 'void InstanceSaveManager::_ResetSave(',
                  'void InstanceSaveManager::UnloadAll()', 'InstanceSaveManager::~InstanceSaveManager()']
    program = PREFIX + '\n'.join(function(source, name) for name in signatures) + TEST
    with tempfile.TemporaryDirectory(prefix='felsoria-save-release-') as name:
        tmp = Path(name)
        shutil.copyfile(ROOT / 'src/common/Utilities/safe_ptr.h', tmp / 'safe_ptr.h')
        (tmp / 'test.cpp').write_text(program)
        binary = tmp / 'save-release'
        command = ['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-pthread']
        if args.sanitizers:
            command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        subprocess.run(command + ['-I', str(tmp), str(tmp / 'test.cpp'), '-o', str(binary)], check=True)
        env = os.environ.copy()
        env.setdefault('ASAN_OPTIONS', 'detect_leaks=1:halt_on_error=1')
        subprocess.run([str(binary), args.case], env=env, check=True, timeout=30)


if __name__ == '__main__':
    main()
