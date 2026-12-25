#!/usr/bin/env python3
"""Compile the actual release handler with instrumented player/database boundaries."""
import argparse
from pathlib import Path
import subprocess
import tempfile


def function(source, signature):
    start = source.index(signature)
    brace = source.index('{', start)
    depth = 1
    end = brace + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source-root', type=Path, default=Path(__file__).resolve().parents[2])
    args = cli.parse_args()
    handler = (args.source_root / 'src/server/game/Handlers/BattlePetHandler.cpp').read_text()
    player = (args.source_root / 'src/server/game/Entities/Player/Player.cpp').read_text()
    enum = function(handler, 'enum PetReleasableFlags') + ';'
    release = function(handler, 'void WorldSession::HandleBattlePetDelete(')
    update = function(player, 'void Player::UpdateBattlePetCombatTeam()')
    code = r'''
#include <array>
#include <cassert>
#include <cstdint>
#include <map>
#include <memory>
#include <algorithm>
#include <iostream>
using uint8 = uint8_t; using uint32 = uint32_t; using uint64 = uint64_t; using int32 = int32_t;
constexpr int UNIT_FIELD_BATTLE_PET_COMPANION_GUID = 1;
constexpr int BATTLEPET_SPECIES_FLAG_RELEASABLE = 8;
namespace WorldPackets { namespace BattlePet {
struct BattlePetGuidRead { uint64 BattlePetGUID; };
}}
struct BattlePet {
    uint32 Species = 7; int Slot = 0; bool removed = false;
    void Remove(void*) { removed = true; }
    void UpdateAbilities() {}
};
struct Creature {
    uint64 guid = 42;
    uint64 GetGuidValue(int) const { return guid; }
};
struct Player {
    uint64 _petBattleId = 0;
    std::map<uint64, std::shared_ptr<BattlePet>> _battlePets;
    std::array<std::shared_ptr<BattlePet>, 3> _battlePetCombatTeam;
    Creature summoned; bool hasSummon = false; bool unsummoned = false;
    std::shared_ptr<BattlePet> GetBattlePet(uint64 guid) {
        auto it = _battlePets.find(guid);
        return it == _battlePets.end() ? nullptr : it->second;
    }
    uint8 GetBattlePetCountForSpecies(uint32 species) const {
        return std::count_if(_battlePets.begin(), _battlePets.end(),
            [species](auto const& pet) { return pet.second->Species == species; });
    }
    uint32 GetUnlockedPetBattleSlot() const { return 3; }
    Creature* GetSummonedBattlePet() { return hasSummon ? &summoned : nullptr; }
    void UnsummonCurrentBattlePetIfAny(bool) { hasSummon = false; unsummoned = true; }
    void UpdateBattlePetCombatTeam();
};
struct DB2Manager {
    bool protectedSpecies = false;
    bool HasBattlePetSpeciesFlag(uint32, uint32) const { return protectedSpecies; }
} sDB2Manager;
struct WorldSession {
    Player* _player; bool m_IsPetBattleJournalLocked = false; int deletes = 0;
    void SendBattlePetDeleted(uint64) { ++deletes; }
    void HandleBattlePetDelete(WorldPackets::BattlePet::BattlePetGuidRead&);
};
'''
    code += enum + '\n' + update + '\n' + release
    code += r'''
int main() {
    for (bool protectedSpecies : {false, true})
    for (int copies : {1, 2, 3})
    for (int locked : {0, 1})
    for (int activeBattle : {0, 1}) {
        Player player;
        for (int i = 0; i < copies; ++i) {
            auto pet = std::make_shared<BattlePet>(); pet->Slot = i;
            player._battlePets.emplace(42 + i, pet);
        }
        player.UpdateBattlePetCombatTeam();
        auto released = player.GetBattlePet(42);
        player.hasSummon = true;
        player._petBattleId = activeBattle;
        sDB2Manager.protectedSpecies = protectedSpecies;
        WorldSession session{&player}; session.m_IsPetBattleJournalLocked = locked;
        WorldPackets::BattlePet::BattlePetGuidRead packet{42};
        session.HandleBattlePetDelete(packet);
        bool expected = !locked && !activeBattle && (!protectedSpecies || copies > 1);
        assert(released->removed == expected);
        assert(session.deletes == int(expected));
        assert(player._battlePets.size() == size_t(copies - int(expected)));
        assert(player.unsummoned == expected);
        assert((player._battlePetCombatTeam[0] == nullptr) == expected);
        if (copies > 1) assert(player._battlePetCombatTeam[1] == player.GetBattlePet(43));
        // A replay or a foreign/missing GUID must never delete another pet.
        int previous = session.deletes;
        packet.BattlePetGUID = 9999;
        session.HandleBattlePetDelete(packet);
        assert(session.deletes == previous);
    }
    Player player;
    player._battlePets.emplace(42, std::make_shared<BattlePet>());
    player.hasSummon = true; player.summoned.guid = 999;
    sDB2Manager.protectedSpecies = false;
    WorldSession session{&player};
    WorldPackets::BattlePet::BattlePetGuidRead packet{42};
    session.HandleBattlePetDelete(packet);
    assert(!player.unsummoned && player.hasSummon);
    assert(session.deletes == 1);
    std::cout << "PASS release: 24 flag/count/lock/battle cases, missing GUIDs, combat slots and summoned pets\n";
}
'''
    with tempfile.TemporaryDirectory(prefix='felsoria-pet-release-') as tmp:
        source = Path(tmp) / 'test.cpp'
        binary = Path(tmp) / 'test'
        source.write_text(code)
        subprocess.run(['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror',
                        '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
                        str(source), '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True)


if __name__ == '__main__':
    main()
