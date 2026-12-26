#!/usr/bin/env python3
"""Compile the actual map heartbeat declaration, increment and both watchdog reads.

The surrounding shell models the map lifetime; no map update thread is killed,
no server starts, and this does not validate watchdog container/lifetime safety.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source-root', type=Path, default=ROOT)
    cli.add_argument('--sanitizers', action='store_true')
    cli.add_argument('--thread-sanitizer', action='store_true')
    args = cli.parse_args()
    assert not (args.sanitizers and args.thread_sanitizer)
    root = args.source_root
    header = (root / 'src/server/game/Maps/Map.h').read_text()
    update = (root / 'src/server/game/Maps/Map.cpp').read_text()
    main_source = (root / 'src/server/worldserver/Main.cpp').read_text()
    declaration = re.findall(r'^\s*((?:std::atomic<uint32>|uint32) m_mapLoopCounter;)', header, re.M)
    increment = re.findall(r'^\s*(m_mapLoopCounter(?:\+\+|\.fetch_add\(1, std::memory_order_relaxed\));)', update, re.M)
    reads = re.findall(r'uint32 mapLoopCounter = ((?:instanced|map)->m_mapLoopCounter(?:\.load\(std::memory_order_relaxed\))?);', main_source)
    assert len(declaration) == len(increment) == 1 and len(reads) == 2
    assert 'm_mapLoopCounter(0)' in update
    program = r'''
#include <atomic>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <limits>
#include <thread>
using uint32=std::uint32_t;
struct Map {
    DECLARATION
    Map() : m_mapLoopCounter(0) {}
    void tick() { INCREMENT }
};
uint32 zoneRead(Map* instanced) { return ZONE; }
uint32 baseRead(Map* map) { return BASE; }
int main() {
    Map map;
    assert(zoneRead(&map)==0 && baseRead(&map)==0);
    map.tick(); assert(zoneRead(&map)==1 && baseRead(&map)==1);
    map.m_mapLoopCounter=std::numeric_limits<uint32>::max();
    map.tick(); assert(zoneRead(&map)==0 && baseRead(&map)==0);
    map.m_mapLoopCounter=0;
    std::atomic<bool> start{false};
    auto read=[&](bool zone) {
        while (!start.load()) std::this_thread::yield();
        uint32 previous=0;
        for (unsigned i=0;i<300000;++i) {
            uint32 value=zone ? zoneRead(&map) : baseRead(&map);
            assert(value>=previous && value<=250000); previous=value;
        }
    };
    std::thread a([&] { read(true); }), b([&] { read(false); });
    start=true;
    for (unsigned i=0;i<250000;++i) map.tick();
    a.join(); b.join();
    assert(zoneRead(&map)==250000 && baseRead(&map)==250000);
    // Disabled watchdog: producer-only ticks continue normally.
    for (unsigned i=0;i<1000;++i) map.tick();
    assert(baseRead(&map)==251000);
    std::cout << "PASS production heartbeat: zero, tick, wrap, two concurrent watchdog readers, disabled observer\n";
}
'''
    for key, value in [('DECLARATION', declaration[0]), ('INCREMENT', increment[0]), ('ZONE', reads[0]), ('BASE', reads[1])]:
        program = program.replace(key, value)
    with tempfile.TemporaryDirectory(prefix='felsoria-heartbeat-') as name:
        tmp = Path(name)
        source, binary = tmp / 'test.cpp', tmp / 'heartbeat'
        source.write_text(program)
        command = ['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-pthread']
        if args.sanitizers:
            command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        if args.thread_sanitizer:
            command += ['-fsanitize=thread', '-fno-omit-frame-pointer']
        subprocess.run(command + [str(source), '-o', str(binary)], check=True)
        env = os.environ.copy()
        env.setdefault('ASAN_OPTIONS', 'detect_leaks=1:halt_on_error=1')
        env.setdefault('TSAN_OPTIONS', 'halt_on_error=1')
        subprocess.run([str(binary)], env=env, check=True, timeout=30)


if __name__ == '__main__':
    main()
