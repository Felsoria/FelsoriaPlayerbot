/*
 * Copyright (C) 2008-2012 TrinityCore <http://www.trinitycore.org/>
 *
 * This program is free software; you can redistribute it and/or modify it
 * under the terms of the GNU General Public License as published by the
 * Free Software Foundation; either version 2 of the License, or (at your
 * option) any later version.
 *
 * This program is distributed in the hope that it will be useful, but WITHOUT
 * ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
 * FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License for
 * more details.
 *
 * You should have received a copy of the GNU General Public License along
 * with this program. If not, see <http://www.gnu.org/licenses/>.
 */

#include "ScriptMgr.h"
#include "InstanceScript.h"
#include "Map.h"

namespace
{
    class ClassicRdfInstanceMapScript final : public InstanceMapScript
    {
    public:
        ClassicRdfInstanceMapScript(char const* name, uint32 mapId) : InstanceMapScript(name, mapId) { }

        InstanceScript* GetInstanceScript(InstanceMap* map) const override
        {
            // The core keeps Dungeon Finder encounter credit on the instance.
            return new InstanceScript(map);
        }
    };
}

void AddSC_instance_classic_rdf()
{
    new ClassicRdfInstanceMapScript("instance_stormwind_stockade", 34);
    new ClassicRdfInstanceMapScript("instance_ragefire_chasm", 389);
    new ClassicRdfInstanceMapScript("instance_dire_maul", 429);
}
