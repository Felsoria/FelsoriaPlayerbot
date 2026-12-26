#!/usr/bin/env python3
"""Exercise production collection ownership and product restrictions with fake stores."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile


def function(source, signature):
    start = source.index(signature)
    brace = source.index('{', start)
    depth, end = 1, brace + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source-root', type=Path, default=Path(__file__).resolve().parents[2])
    args = cli.parse_args()
    root = args.source_root / 'src/server/game'
    source = (root / 'BattlePay/BattlePayMgr.cpp').read_text()
    header = (root / 'BattlePay/BattlePayMgr.h').read_text()
    handler = (root / 'Handlers/BattlePayHandler.cpp').read_text()
    own = function(source, 'bool BattlepayManager::AlreadyOwnProduct(')
    product_filter = function(source, 'auto BattlepayManager::ProductFilter(')
    typed = 'uint8 websiteType' in own
    code = r'''
#include <cassert>
#include <cstdint>
#include <map>
#include <set>
#include <vector>
#include <iostream>
using uint8 = uint8_t; using uint32 = uint32_t;
namespace Battlepay {
'''
    code += function(header, 'enum WebsiteType') + ';\n'
    code += r'''
struct ProductItem { uint32 ItemID; };
struct Product {
    uint32 ProductID = 1001, ClassMask = 0;
    uint8 WebsiteType = Item;
    std::vector<ProductItem> Items;
};
}
using namespace Battlepay;
constexpr int ITEM_SPELLTRIGGER_LEARN_SPELL_ID = 6;
constexpr int SPELL_ATTR7_HORDE_ONLY = 1, SPELL_ATTR7_ALLIANCE_ONLY = 2;
constexpr uint32 RACEMASK_HORDE = 2, RACEMASK_ALLIANCE = 1;
struct Species { uint32 ID; };
struct Stores {
    std::map<uint32, Species> species;
    Species const* GetSpeciesByCreatureID(uint32 id) const {
        auto it = species.find(id); return it == species.end() ? nullptr : &it->second;
    }
} sDB2Manager;
struct Effect { int TriggerType = 6; uint32 SpellID = 500; };
struct ItemTemplate {
    uint32 AllowableClass = 0, AllowableRace = 0, faction = 0, reputation = 0;
    std::vector<Effect*> Effects;
    uint32 GetMinFactionID() const { return faction; }
    uint32 GetMinReputation() const { return reputation; }
};
struct Objects {
    std::map<uint32, ItemTemplate> items;
    ItemTemplate const* GetItemTemplate(uint32 id) const {
        auto it = items.find(id); return it == items.end() ? nullptr : &it->second;
    }
} objects;
auto sObjectMgr = &objects;
struct SpellInfo {
    int attributes = 0;
    bool HasAttribute(int attr) const { return (attributes & attr) != 0; }
};
struct Spells {
    SpellInfo spell;
    SpellInfo const* GetSpellInfo(uint32) const { return &spell; }
} spells;
auto sSpellMgr = &spells;
struct Collection {
    std::set<uint32> mounts, toys;
    bool HasMount(uint32 id) const { return mounts.count(id); }
    bool HasToy(uint32 id) const { return toys.count(id); }
};
struct Player {
    uint32 classMask = 1, raceMask = 1, reputation = 0;
    std::set<uint32> learned;
    std::map<uint32, uint8> pets;
    Collection collection;
    uint8 GetBattlePetCountForSpecies(uint32 id) const {
        auto it = pets.find(id); return it == pets.end() ? 0 : it->second;
    }
    bool HasSpell(uint32 id) const { return learned.count(id); }
    Collection* GetCollectionMgr() { return &collection; }
    uint32 getClassMask() const { return classMask; }
    uint32 getRaceMask() const { return raceMask; }
    uint32 GetReputationRank(uint32) const { return reputation; }
    bool IsPlayerBot() const { return false; }
};
struct Session {
    Player* player;
    Player* GetPlayer() const { return player; }
    bool IsAccountBotSession() const { return false; }
};
struct CharacterService {
    static uint32 GetBoostLevel(uint32) { return 0; }
};
struct BattlepayManager {
    Session* _session;
    bool AlreadyOwnProduct(uint32 itemId'''
    code += ', uint8 websiteType = Battlepay::Item' if typed else ''
    code += ') const;\n    auto ProductFilter(Product product) -> bool;\n};\n'
    code += own + '\n' + product_filter + '\n'
    code += '#define OWNED(id, type) manager.AlreadyOwnProduct(id' + (', type' if typed else '') + ')\n'
    code += r'''
int main() {
    Player player; Session session{&player}; BattlepayManager manager{&session};
    sDB2Manager.species.emplace(74402, Species{123});
    // Pet creature IDs need not exist in Item.db2.
    assert(!OWNED(74402, Battlepay::BattlePet));
    Product pet; pet.WebsiteType = Battlepay::BattlePet; pet.Items.push_back({74402});
    assert(manager.ProductFilter(pet));
    // An unrelated item with the same numeric ID must not affect pet ownership.
    Effect itemEffect; objects.items[74402].Effects.push_back(&itemEffect);
    player.learned.insert(500);
    assert(!OWNED(74402, Battlepay::BattlePet));
    assert(manager.ProductFilter(pet));
    player.pets[123] = 1;
    assert(OWNED(74402, Battlepay::BattlePet));
    assert(!manager.ProductFilter(pet));
    player.pets.clear(); player.learned.clear();
    assert(OWNED(99999, Battlepay::BattlePet));
    assert(OWNED(99999, Battlepay::Item));
    Product mount; mount.WebsiteType = ItemMount; mount.Items.push_back({95341});
    objects.items[95341].Effects.push_back(&itemEffect);
    assert(manager.ProductFilter(mount));
    player.collection.mounts.insert(500);
    assert(OWNED(95341, ItemMount));
    assert(!manager.ProductFilter(mount));
    player.collection.mounts.clear();
    player.learned.insert(500); assert(!manager.ProductFilter(mount));
    player.learned.clear();
    auto& item = objects.items[95341];
    item.AllowableRace = 2; assert(!manager.ProductFilter(mount)); item.AllowableRace = 0;
    item.AllowableClass = 2; assert(!manager.ProductFilter(mount)); item.AllowableClass = 0;
    item.faction = 7; item.reputation = 2;
    assert(!manager.ProductFilter(mount)); player.reputation = 2;
    assert(manager.ProductFilter(mount)); item.faction = 0;
    spells.spell.attributes = SPELL_ATTR7_HORDE_ONLY;
    assert(!manager.ProductFilter(mount)); player.raceMask = 2;
    assert(manager.ProductFilter(mount));
    spells.spell.attributes = SPELL_ATTR7_ALLIANCE_ONLY;
    assert(!manager.ProductFilter(mount)); player.raceMask = 1;
    assert(manager.ProductFilter(mount)); spells.spell.attributes = 0;
    // Existing ordinary item/toy behavior must remain intact.
    player.collection.toys.insert(95341); assert(OWNED(95341, Battlepay::Item));
    player.collection.toys.clear(); assert(!OWNED(95341, Battlepay::Item));
    std::cout << "PASS ownership and restrictions: pet/item ID collision, duplicates, invalid IDs, mount collection, race, class, faction, reputation and toys\n";
}
'''
    with tempfile.TemporaryDirectory(prefix='felsoria-shop-') as tmp:
        cpp, binary = Path(tmp) / 'test.cpp', Path(tmp) / 'test'
        cpp.write_text(code)
        subprocess.run(['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror',
                        '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
                        str(cpp), '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True)
    # Check that both real purchase stages use the typed ownership check, bypass
    # bag checks only for pets, and reject invalid/empty collections before payment.
    for label, body in [('start', handler.split('auto MakePurchase =', 1)[1].split('void WorldSession::HandleBattlePayStartPurchase', 1)[0]),
                        ('confirm', function(handler, 'void WorldSession::HandleBattlePayConfirmPurchase('))]:
        assert 'AlreadyOwnProduct(itr.ItemID, product.WebsiteType)' in body, label
        assert 'product.WebsiteType != Battlepay::BattlePet && !product.Items.empty()' in body, label
        assert re.search(r'product.Items.empty\(\) \|\| !(?:mgr|GetBattlePayMgr\(\))->ProductFilter\(product\)', body), label
        guard = body.index('product.Items.empty() || !')
        payment = 'player->ChangeDonateTokenCount(' if label == 'confirm' else 'mgr->RegisterStartPurchase('
        assert guard < body.index(payment), label
    print('PASS start/confirm: typed checks and collection eligibility precede purchase registration/payment; pets use no bag slots')


if __name__ == '__main__':
    main()
