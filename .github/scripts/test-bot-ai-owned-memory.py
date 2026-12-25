#!/usr/bin/env python3
"""Compile source-extracted destructors with instrumented owned allocations.

This narrow ownership harness uses the production destructor/Clear bodies.
It does not replace the full Windows build or an in-game AI lifecycle test.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def body(text, signature):
    match = re.search(signature + r'\s*\{', text)
    if not match:
        raise AssertionError('Function not found: ' + signature)
    start = match.end() - 1
    depth = 1
    end = start + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def program(root):
    ai = root / 'src/server/game/AI/PlayerAI'
    header = (ai / 'BotAITool.h').read_text(encoding='latin-1')
    tool = (ai / 'BotAITool.cpp').read_text(encoding='latin-1')
    code = [r'''
#include <cassert>
#include <cstddef>
#include <vector>
#include <iostream>
struct Tracked {
    static int alive;
    std::vector<int> payload;
    Tracked() : payload(32, 7) { ++alive; }
    ~Tracked() { --alive; }
};
int Tracked::alive = 0;
using Position = Tracked;
using BotBGAIMovement = Tracked;
using BotAIHorrorState = Tracked;
using BotAIVehicleMovement3D = Tracked;
struct Base { virtual ~Base() = default; };
''']
    helpers = [('BotAIFlee', 'Clear', 'm_FleeTarget'),
               ('BotAIIDLEMovement', 'Clear', 'm_IDLETarget'),
               ('BotAICruxMovement', 'ClearMovement', 'm_MovementTarget'),
               ('BotAITankTarget', 'ClearTarget', 'm_MovementTarget')]
    for cls, clear, pointer in helpers:
        section = header.split('class ' + cls + '\n', 1)[1].split('\nclass ', 1)[0]
        destructor = body(section, '~' + cls + r'\(\)')
        clear_body = (body(tool, 'void ' + cls + '::' + clear + r'\(\)') if cls == 'BotAITankTarget'
                      else body(section, 'void ' + clear + r'\(\)'))
        code.append(f'''struct {cls} {{
Position* {pointer}=nullptr;
unsigned m_FleeTick=0, m_cruxTime=0, m_IDLETick=0, m_DynamicPauseTicks=0, m_MovementTick=0;
float m_LastFleeDistance=0;
std::vector<unsigned> m_Targets;
void {clear}() {clear_body}
~{cls}() {destructor}
}};''')
    classes = [('BotFieldAI', 'BotFieldAI/BotFieldAI.cpp'),
               ('BotGroupAI', 'BotGroupAI/BotGroupAI.cpp'),
               ('BotArenaAI', 'BotArenaAI/BotArenaAI.cpp'),
               ('BotDuelAI', 'BotDuelAI/BotDuelAI.cpp'),
               ('BotBGAI', 'BotAI.cpp')]
    for cls, file in classes:
        destructor = body((ai / file).read_text(encoding='latin-1'), cls + '::~' + cls + r'\(\)')
        code.append(f'''struct {cls} : Base {{
BotBGAIMovement* m_Movement=nullptr;
BotAIHorrorState* pHorrorState=nullptr;
BotAIVehicleMovement3D* m_VehicleMovement3D=nullptr;
~{cls}() override {destructor}
}};''')
    code.append('int main() {')
    for cls, _ in classes:
        vehicle = 'p->m_VehicleMovement3D = new BotAIVehicleMovement3D;' if cls == 'BotGroupAI' else ''
        code.append(f'''for (int i=0; i<10000; ++i) {{
{{ Base* empty = new {cls}; delete empty; }}
auto* p = new {cls};
p->m_Movement = new BotBGAIMovement;
p->pHorrorState = new BotAIHorrorState;
{vehicle}
Base* base = p; delete base;
assert(Tracked::alive == 0);
}}
std::cout << "PASS {cls}: 10000 empty/active destruction cycles\\n";''')
    movement = (ai / 'BotMovementAI.h').read_text(encoding='latin-1')
    destructor = body(movement, '~BotMovementAI' + r'\(\)')
    code.append(f"struct BotMovementAI : Base {{ BotAIHorrorState* pHorrorState=nullptr; ~BotMovementAI() override {destructor} }};")
    code.append('''for (int i=0; i<10000; ++i) {
{ Base* empty = new BotMovementAI; delete empty; }
auto* p = new BotMovementAI;
p->pHorrorState = new BotAIHorrorState;
Base* base = p; delete base;
assert(Tracked::alive == 0);
}
std::cout << "PASS BotMovementAI: 10000 empty/active fear-state destruction cycles\\n";''')
    for cls, clear, pointer in helpers:
        code.append(f'''for (int i=0; i<10000; ++i) {{
{{ {cls} empty; }}
{{ {cls} active; active.{pointer} = new Position; }}
assert(Tracked::alive == 0);
{{ {cls} cleared; cleared.{pointer} = new Position; cleared.{clear}(); cleared.{clear}(); }}
assert(Tracked::alive == 0);
}}
std::cout << "PASS {cls}: active, empty and repeated-clear destruction\\n";''')
    code.append('return 0; }')
    return '\n'.join(code)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source-root', type=Path, default=ROOT)
    cli.add_argument('--sanitizers', action='store_true')
    args = cli.parse_args()
    with tempfile.TemporaryDirectory(prefix='felsoria-ai-owners-') as tmp:
        source = Path(tmp) / 'ownership.cpp'
        executable = Path(tmp) / 'ownership'
        source.write_text(program(args.source_root))
        command = ['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', '-O1', '-g']
        if args.sanitizers:
            command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        subprocess.run(command + [str(source), '-o', str(executable)], check=True)
        env = os.environ.copy()
        env.setdefault('ASAN_OPTIONS', 'detect_leaks=1:halt_on_error=1')
        subprocess.run([str(executable)], env=env, check=True)


if __name__ == '__main__':
    main()
