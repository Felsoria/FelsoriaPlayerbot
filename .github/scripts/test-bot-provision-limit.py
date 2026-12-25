#!/usr/bin/env python3
"""Compile the production provisioning guard with controlled lease/config state.

Only the pre-database portion is exercised; real login/recovery and the full
Windows build remain integration checks. No database or account is created.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def program(root):
    source = (root / 'src/server/game/PlayerBot/PlayerBotMgr.cpp').read_text(encoding='latin-1')
    prefix = source.split('void PlayerBotMgr::CreateDynamicAccount()\n{', 1)[1].split(
        '    if (!CharacterDatabase.Query("SHOW TABLES LIKE', 1)[0]
    # Compile the actual existing usable-capacity filter alongside the new guard.
    capacity = source.split('uint32 PlayerBotMgr::DynamicUsableAccountCount() const\n', 1)[1].split(
        '\nvoid PlayerBotMgr::QuarantineDynamicAccount', 1)[0]
    return r'''
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <limits>
#include <map>
#include <string>
#include <utility>
using uint32 = std::uint32_t;
static uint32 tick = 1;
uint32 getMSTime() { return tick; }
static unsigned logCount = 0;
constexpr int LOG_FILTER_PLAYER = 0;
void TC_LOG_ERROR(int, char const*, uint32, uint32) { ++logCount; }
struct Config {
    int limit = 32;
    int GetIntDefault(char const* key, int fallback) const {
        return std::string(key) == "LegionForge.DynamicBots.ProvisionQuarantineLimit" ? limit : fallback;
    }
} config;
Config* sConfigMgr = &config;
struct PlayerBotMgr {
    struct DynamicLease { bool quarantined=false; unsigned purpose=0; };
    std::map<uint32, DynamicLease> m_dynamicLeases;
    uint32 m_dynamicProvisionAt=0, m_dynamicProvisionBlockedAt=0, m_dynamicWorldCapacity=50;
    bool m_dynamicProvisionCreated=false;
    std::string m_dynamicProvisionName;
    unsigned databaseEntries=0;
    uint32 DynamicUsableAccountCount() const;
    void CreateDynamicAccount();
};
uint32 PlayerBotMgr::DynamicUsableAccountCount() const
''' + capacity + '\nvoid PlayerBotMgr::CreateDynamicAccount()\n{' + prefix + r'''
    ++databaseEntries; // Reached the first database operation.
}
int main() {
    // Each admitted account fails and enters quarantine. Sustained retry stops.
    for (int limit : {1, 32, 64, 0, -1, std::numeric_limits<int>::min()}) {
        config.limit=limit;
        PlayerBotMgr mgr;
        unsigned admitted=0;
        unsigned effective=unsigned(std::max(1, limit));
        for (unsigned attempt=0; attempt<10000; ++attempt) {
            tick += 1001;
            unsigned before=mgr.databaseEntries;
            mgr.CreateDynamicAccount();
            if (mgr.databaseEntries != before) {
                auto& failed=mgr.m_dynamicLeases[++admitted];
                failed.quarantined=true;
            }
        }
        assert(admitted == effective);
        assert(mgr.databaseEntries == effective);
    }
    config.limit=32;
    PlayerBotMgr mgr;
    for (unsigned i=1; i<=32; ++i) mgr.m_dynamicLeases[i].quarantined=true;
    // Preserved party leases are exempt from usable capacity, but are healthy.
    for (unsigned i=100; i<1100; ++i) mgr.m_dynamicLeases[i].purpose=4;
    tick=100000;
    mgr.CreateDynamicAccount(); assert(mgr.databaseEntries == 0);
    // A name alone must not bypass the guard before AccountMgr accepted it.
    mgr.m_dynamicProvisionName="LF_DYN_PENDING";
    mgr.CreateDynamicAccount(); assert(mgr.databaseEntries == 0);
    // An accepted account must finish its existing ledger registration.
    mgr.m_dynamicProvisionCreated=true;
    mgr.CreateDynamicAccount(); assert(mgr.databaseEntries == 1);
    mgr.m_dynamicProvisionCreated=false; mgr.m_dynamicProvisionName.clear();
    // Native recovery below the threshold reopens provisioning automatically.
    mgr.m_dynamicLeases[1].quarantined=false;
    mgr.CreateDynamicAccount(); assert(mgr.databaseEntries == 2);
    // Existing healthy-capacity and one-second rate limits still apply.
    PlayerBotMgr full;
    for (unsigned i=0; i<210; ++i) full.m_dynamicLeases[i];
    full.CreateDynamicAccount(); assert(full.databaseEntries == 0);
    PlayerBotMgr throttled;
    throttled.m_dynamicProvisionAt=tick;
    throttled.CreateDynamicAccount(); assert(throttled.databaseEntries == 0);
    tick+=1000; throttled.CreateDynamicAccount(); assert(throttled.databaseEntries == 1);
    // Log throttling uses unsigned elapsed time, including clock wrap.
    mgr.m_dynamicLeases[1].quarantined=true;
    mgr.m_dynamicProvisionBlockedAt=UINT32_MAX-100;
    tick=50; unsigned before=logCount;
    mgr.CreateDynamicAccount(); assert(logCount == before);
    tick=60000; mgr.CreateDynamicAccount(); assert(logCount == before+1);
    config.limit=std::numeric_limits<int>::max();
    mgr.CreateDynamicAccount(); assert(mgr.databaseEntries == 3);
    std::cout << "PASS provisioning guard: 60000 failure attempts, bounded replacements, pending registration, recovery, healthy parties, capacity, rate and clock wrap\n";
}
'''


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source-root', type=Path, default=ROOT)
    args = cli.parse_args()
    with tempfile.TemporaryDirectory(prefix='felsoria-provision-') as tmp:
        source = Path(tmp) / 'guard.cpp'
        binary = Path(tmp) / 'guard'
        source.write_text(program(args.source_root))
        subprocess.run(['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror',
                        str(source), '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True)


if __name__ == '__main__':
    main()
