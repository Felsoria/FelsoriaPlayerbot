#!/usr/bin/env python3
"""Compile Player's production final AI cleanup with the real EventProcessor.

This verifies ownership and teardown order with instrumented AIs. Aura removal,
logout, charm and dungeon gameplay still require a full-server integration test.
"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def program(root):
    source = (root / 'src/server/game/Entities/Player/Player.cpp').read_text(encoding='latin-1')
    cleanup = source.split('Player::~Player()\n{', 1)[1].split(
        '    // it must be unloaded already in PlayerLogout', 1)[0]
    return r'''
#include "EventProcessor.h"
#include "FelsoriaDeferredBotAI.h"
#include <cassert>
#include <iostream>
#include <vector>
struct UnitAI {
    static int alive, destroyed;
    std::vector<int> payload;
    UnitAI() : payload(128, 7) { ++alive; }
    virtual ~UnitAI() { --alive; ++destroyed; }
};
int UnitAI::alive=0, UnitAI::destroyed=0;
struct Player {
    EventProcessor m_Events;
    UnitAI* i_AI=nullptr;
    UnitAI* i_disabledAI=nullptr;
    bool IsAIEnabled=true;
    ~Player();
};
Player::~Player() {
''' + cleanup + r'''
    assert(!i_AI && !i_disabledAI && !IsAIEnabled);
}
struct InstrumentedAI : UnitAI {
    Player* owner;
    explicit InstrumentedAI(Player* p) : owner(p) {}
    ~InstrumentedAI() override {
        // Final AIs must be destroyed before Player fields become unavailable,
        // after their public pointers and update flag have been detached.
        assert(!owner->i_AI && !owner->i_disabledAI && !owner->IsAIEnabled);
    }
};
int main() {
    for (int i=0; i<10000; ++i) {
        { Player p; }
        assert(UnitAI::alive == 0);
        { Player p; p.i_AI=new InstrumentedAI(&p); }
        assert(UnitAI::alive == 0);
        { Player p; p.i_disabledAI=new InstrumentedAI(&p); }
        assert(UnitAI::alive == 0);
        { Player p; p.i_AI=new InstrumentedAI(&p); p.i_disabledAI=new InstrumentedAI(&p); }
        assert(UnitAI::alive == 0);
        { Player p; p.i_AI=p.i_disabledAI=new InstrumentedAI(&p); }
        assert(UnitAI::alive == 0);
        {
            Player p;
            UnitAI* retired=new UnitAI;
            Felsoria::RetireBotAI(p.m_Events, retired);
            p.i_AI=new InstrumentedAI(&p);
            // Native non-final cleanup must leave the retired event owned.
            p.m_Events.KillAllEvents(false);
            assert(UnitAI::alive == 2);
        }
        assert(UnitAI::alive == 0);
    }
    assert(UnitAI::destroyed == 70000);
    std::cout << "PASS Player final AI ownership: 60000 destruction cycles, all 70000 AIs freed, active/disabled/alias/null and retired-event coexistence\n";
}
'''


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source-root', type=Path, default=ROOT)
    cli.add_argument('--sanitizers', action='store_true')
    args = cli.parse_args()
    with tempfile.TemporaryDirectory(prefix='felsoria-player-ai-') as tmp:
        source = Path(tmp) / 'ownership.cpp'
        binary = Path(tmp) / 'ownership'
        source.write_text(program(args.source_root))
        command = ['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-pthread']
        if args.sanitizers:
            command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        command += ['-I', str(args.source_root / 'src/common'),
                    '-I', str(args.source_root / 'src/common/Utilities'),
                    '-I', str(args.source_root / 'src/server/game/PlayerBot')]
        subprocess.run(command + [str(source), str(args.source_root / 'src/common/Utilities/EventProcessor.cpp'),
                                  '-o', str(binary)], check=True)
        env = os.environ.copy()
        env.setdefault('ASAN_OPTIONS', 'detect_leaks=1:halt_on_error=1')
        subprocess.run([str(binary)], env=env, check=True)


if __name__ == '__main__':
    main()
