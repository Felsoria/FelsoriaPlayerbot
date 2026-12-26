#!/usr/bin/env python3
"""Compile the production reset-event declaration, constructors and equality.

No database or map is created. This checks that the 32-bit identity survives
construction, copying and storage in the reset queue.
"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def block(source, signature):
    start = source.index(signature)
    opening = source.index('{', start)
    depth, end = 1, opening + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


def program(root):
    directory = root / 'src/server/game/Instances'
    header = (directory / 'InstanceSaveMgr.h').read_text(encoding='latin-1')
    source = (directory / 'InstanceSaveMgr.cpp').read_text(encoding='latin-1')
    declaration = block(header, 'struct InstResetEvent') + ';'
    default = block(source, 'InstanceSaveManager::InstResetEvent::InstResetEvent()')
    constructor = block(source, 'InstanceSaveManager::InstResetEvent::InstResetEvent(uint8')
    equality = block(source, 'bool InstanceSaveManager::InstResetEvent::operator==')
    return r'''
#include <cassert>
#include <cstdint>
#include <ctime>
#include <iostream>
#include <map>
using uint8 = std::uint8_t;
using uint16 = std::uint16_t;
using uint32 = std::uint32_t;
enum Difficulty { DIFFICULTY_NORMAL = 1, DIFFICULTY_HEROIC = 2 };
struct InstanceSaveManager {
''' + declaration + '\n};\n' + default + '\n' + constructor + '\n' + equality + r'''
int main() {
    using Event = InstanceSaveManager::InstResetEvent;
    Event empty;
    assert(empty.instanceId == 0 && empty.mapid == 0 && empty.type == 0);
    assert(empty.difficulty == DIFFICULTY_NORMAL);
    for (uint32 id : {0u, 1u, 65534u, 65535u, 65536u, 65537u, 131071u, 0x7fffffffu, 0xffffffffu}) {
        Event original(0, 33, DIFFICULTY_HEROIC, id);
        assert(original.instanceId == id);
        assert(original.mapid == 33 && original.type == 0 && original.difficulty == DIFFICULTY_HEROIC);
        auto copy = original;
        assert(copy.instanceId == id && copy == original);
        std::multimap<std::time_t, Event> queue;
        queue.emplace(100, original);
        assert(queue.begin()->second.instanceId == id);
    }
    uint32 lowId = 7, highId = 65543;
    Event low(0, 33, DIFFICULTY_NORMAL, lowId);
    Event high(0, 33, DIFFICULTY_NORMAL, highId);
    assert(!(low == high));
    std::cout << "PASS reset-event identity: 16-bit boundary, full uint32 range, copy, queue and distinct high-bit IDs\n";
}
'''


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source-root', type=Path, default=ROOT)
    cli.add_argument('--sanitizers', action='store_true')
    args = cli.parse_args()
    with tempfile.TemporaryDirectory(prefix='felsoria-reset-id-') as tmp:
        source, executable = [Path(tmp) / name for name in ('identity.cpp', 'identity')]
        source.write_text(program(args.source_root))
        command = ['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', '-O1', '-g']
        if args.sanitizers:
            command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        subprocess.run(command + [str(source), '-o', str(executable)], check=True)
        env = os.environ.copy()
        env.setdefault('ASAN_OPTIONS', 'detect_leaks=1:halt_on_error=1')
        subprocess.run([str(executable)], env=env, check=True, timeout=15)


if __name__ == '__main__':
    main()
