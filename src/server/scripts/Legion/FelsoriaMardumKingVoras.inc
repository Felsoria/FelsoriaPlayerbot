namespace MardumKingVoras
{
    constexpr uint32 MapId = 1481;
    constexpr uint32 VorasEntry = 97059;
    constexpr uint64 VorasSpawn = 368978;
    constexpr uint32 EggsEntry = 100719;
    constexpr uint32 HatchlingEntry = 100723;
    constexpr uint32 LeechEntry = 100703;

    constexpr uint32 AcidSpit = 198163;
    constexpr uint32 LeechingSpiderVehicle = 198164;
    constexpr uint32 LeechingSpiderAura = 198204;
    constexpr uint32 Hatch = 198242;

    constexpr uint32 HatchDelay = 20 * IN_MILLISECONDS;
    constexpr uint32 LeechDuration = 30 * IN_MILLISECONDS;
    constexpr float AcidSpitArc = float(M_PI / 2.0);

    // Positions of the four egg markers from the Doom Fortress spawn data.
    Position const EggPositions[] =
    {
        { 1155.76f, 1244.70f, 119.540f, 0.00000f },
        { 1152.09f, 1233.63f, 119.556f, 0.00000f },
        { 1138.71f, 1255.69f, 119.544f, 4.59920f },
        { 1132.34f, 1250.14f, 119.551f, 5.29861f },
    };

    enum Events
    {
        EventAcidSpit = 1,
        EventEggs,
        EventLeech,
    };

    enum Texts
    {
        SayDeath = 2,
        SayAggro = 3,
        WarnEggs = 5,
    };

    bool IsVoras(Creature const* creature)
    {
        return creature && creature->GetMapId() == MapId && creature->GetEntry() == VorasEntry &&
            creature->GetDBTableGUIDLow() == VorasSpawn;
    }

    struct VorasAI : ScriptedAI
    {
        explicit VorasAI(Creature* creature) : ScriptedAI(creature), _summons(creature) { }

        void Reset() override
        {
            _events.Reset();
            CleanupSummons();
            me->SetReactState(REACT_AGGRESSIVE);
        }

        void EnterCombat(Unit* /*who*/) override
        {
            Talk(SayAggro);
            _events.ScheduleEvent(EventAcidSpit, urand(4000, 5000));
            _events.ScheduleEvent(EventEggs, 9000);
            _events.ScheduleEvent(EventLeech, 16000);
        }

        void JustDied(Unit* /*killer*/) override
        {
            _events.Reset();
            CleanupSummons();
            Talk(SayDeath);
        }

        void JustSummoned(Creature* summon) override
        {
            _summons.Summon(summon);
            if (summon->GetEntry() == HatchlingEntry && summon->IsAIEnabled)
                if (Unit* target = SelectTarget(SELECT_TARGET_RANDOM, 0, 50.0f, true))
                    summon->AI()->AttackStart(target);
        }

        void SummonedCreatureDies(Creature* summon, Unit* /*killer*/) override
        {
            if (summon->GetGUID() == _leechGuid)
                ClearLeechAuras();
        }

        void SummonedCreatureDespawn(Creature* summon) override
        {
            if (summon->GetGUID() == _leechGuid)
                ClearLeechAuras();
            _summons.Despawn(summon);
        }

        void UpdateAI(uint32 diff) override
        {
            if (!UpdateVictim() || !me->getVictim())
                return;

            _events.Update(diff);
            if (me->HasUnitState(UNIT_STATE_CASTING))
                return;

            switch (_events.ExecuteEvent())
            {
                case EventAcidSpit:
                    me->SetInFront(me->getVictim());
                    DoCastVictim(AcidSpit);
                    _events.ScheduleEvent(EventAcidSpit, urand(9000, 11000));
                    break;
                case EventEggs:
                    Talk(WarnEggs);
                    _summons.RemoveNotExisting();
                    for (Position const& position : EggPositions)
                        me->SummonCreature(EggsEntry, position, TEMPSUMMON_CORPSE_DESPAWN);
                    _events.ScheduleEvent(EventEggs, 30000);
                    break;
                case EventLeech:
                    _events.ScheduleEvent(EventLeech, SummonLeech() ? LeechDuration : 3000);
                    break;
            }

            DoMeleeAttackIfReady();
        }

    private:
        bool SummonLeech()
        {
            if (!_leechGuid.IsEmpty())
            {
                if (ObjectAccessor::GetCreature(*me, _leechGuid))
                    return false;
                ClearLeechAuras();
            }

            Unit* target = SelectTarget(SELECT_TARGET_RANDOM, 0, 40.0f, true);
            if (!target || target->GetVehicle() || target->GetVehicleKit() || target->HasAura(LeechingSpiderVehicle))
                return false;

            if (!me->AddAura(LeechingSpiderVehicle, target) || !target->GetVehicleKit())
            {
                target->RemoveAurasDueToSpell(LeechingSpiderVehicle, me->GetGUID());
                return false;
            }

            Creature* leech = me->SummonCreature(LeechEntry, target->GetPosition(),
                TEMPSUMMON_TIMED_OR_CORPSE_DESPAWN, LeechDuration);
            if (!leech)
            {
                target->RemoveAurasDueToSpell(LeechingSpiderVehicle, me->GetGUID());
                return false;
            }

            leech->SetReactState(REACT_PASSIVE);
            _leechGuid = leech->GetGUID();
            _leechTargetGuid = target->GetGUID();
            leech->CastSpell(target, LeechingSpiderAura, true);
            if (target->HasAura(LeechingSpiderAura, _leechGuid))
                return true;

            ClearLeechAuras();
            leech->DespawnOrUnsummon();
            return false;
        }

        void ClearLeechAuras()
        {
            ObjectGuid guid = _leechGuid;
            Player* target = ObjectAccessor::GetPlayer(*me, _leechTargetGuid);
            _leechGuid.Clear();
            _leechTargetGuid.Clear();

            if (target)
            {
                // Remove the passenger aura before removing the player's vehicle kit.
                target->RemoveAurasDueToSpell(LeechingSpiderAura, guid);
                target->RemoveAurasDueToSpell(LeechingSpiderVehicle, me->GetGUID());
            }
        }

        void CleanupSummons()
        {
            if (!_leechGuid.IsEmpty())
            {
                ObjectGuid guid = _leechGuid;
                ClearLeechAuras();
                if (Creature* leech = ObjectAccessor::GetCreature(*me, guid))
                    leech->DespawnOrUnsummon();
            }
            _summons.DespawnAll();
        }

        EventMap _events;
        SummonList _summons;
        ObjectGuid _leechGuid;
        ObjectGuid _leechTargetGuid;
    };

    struct EggsAI : ScriptedAI
    {
        explicit EggsAI(Creature* creature) : ScriptedAI(creature) { }

        void Reset() override
        {
            me->SetReactState(REACT_PASSIVE);
            _hatchTimer = HatchDelay;
        }

        void AttackStart(Unit* /*target*/) override { }
        void MoveInLineOfSight(Unit* /*who*/) override { }

        void JustSummoned(Creature* hatchling) override
        {
            // The hatch spell makes the egg the immediate summoner. Let Voras own cleanup.
            if (Creature* voras = GetVoras())
                voras->AI()->JustSummoned(hatchling);
        }

        void UpdateAI(uint32 diff) override
        {
            if (!_hatchTimer)
                return;

            if (_hatchTimer > diff)
            {
                _hatchTimer -= diff;
                return;
            }

            _hatchTimer = 0;
            if (Creature* voras = GetVoras())
                if (voras->isAlive() && voras->isInCombat())
                    DoCast(me, Hatch, true);

            me->DespawnOrUnsummon(1000);
        }

        Creature* GetVoras() const
        {
            Unit* summoner = me->ToTempSummon()->GetSummoner();
            Creature* voras = summoner ? summoner->ToCreature() : nullptr;
            return IsVoras(voras) && voras->IsAIEnabled ? voras : nullptr;
        }

    private:
        uint32 _hatchTimer = HatchDelay;
    };

    class VorasScript : public CreatureScript
    {
    public:
        VorasScript() : CreatureScript("npc_mardum_king_voras") { }

        CreatureAI* GetAI(Creature* creature) const override
        {
            return IsVoras(creature) ? new VorasAI(creature) : nullptr;
        }
    };

    class EggsScript : public CreatureScript
    {
    public:
        EggsScript() : CreatureScript("npc_mardum_voras_eggs") { }

        CreatureAI* GetAI(Creature* creature) const override
        {
            if (TempSummon* egg = creature->ToTempSummon())
                if (Unit* summoner = egg->GetSummoner())
                    if (IsVoras(summoner->ToCreature()))
                        return new EggsAI(creature);
            return nullptr;
        }
    };

    class AcidSpitScriptLoader : public SpellScriptLoader
    {
    public:
        AcidSpitScriptLoader() : SpellScriptLoader("spell_mardum_voras_acid_spit") { }

        class AcidSpitScript : public SpellScript
        {
            PrepareSpellScript(AcidSpitScript);

            bool Load() override { return IsVoras(GetCaster()->ToCreature()); }

            void KeepFrontalTargets(std::list<WorldObject*>& targets)
            {
                Unit* caster = GetCaster();
                targets.remove_if([caster](WorldObject const* target)
                {
                    return !caster->HasInArc(AcidSpitArc, target);
                });
            }

            void Register() override
            {
                OnObjectAreaTargetSelect += SpellObjectAreaTargetSelectFn(AcidSpitScript::KeepFrontalTargets,
                    EFFECT_0, TARGET_UNIT_SRC_AREA_ENEMY);
            }
        };

        SpellScript* GetSpellScript() const override { return new AcidSpitScript(); }
    };
}

static void RegisterMardumKingVoras()
{
    new MardumKingVoras::VorasScript();
    new MardumKingVoras::EggsScript();
    new MardumKingVoras::AcidSpitScriptLoader();
}
