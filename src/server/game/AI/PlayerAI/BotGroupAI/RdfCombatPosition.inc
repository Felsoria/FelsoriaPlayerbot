namespace
{
float PartyPathLength(Position const& start, std::vector<G3D::Vector3> const& points)
{
    using namespace FelsoriaMechanics;
    Vec previous{start.GetPositionX(), start.GetPositionY(), start.GetPositionZ()};
    float length = 0.0f;
    for (auto const& point : points)
    {
        Vec const next{point.x, point.y, point.z};
        length += distance(previous, next);
        previous = next;
    }
    return length;
}
}

bool BotGroupAI::UsesGroundPartyPathing() const
{
    Map const* map = me->GetMap();
    return me->GetGroup() && map && !map->IsScenario() && !map->IsBattlegroundOrArena() &&
        !me->IsFlying() && !me->IsInWater() && !me->GetTransport() && !me->GetVehicleBase() &&
        !me->HasUnitMovementFlag(MOVEMENTFLAG_FALLING | MOVEMENTFLAG_FALLING_FAR);
}

bool BotGroupAI::ReachedPartyPosition(Position const& goal, float radius, PathGenerator const& path) const
{
    if (path.GetPathType() != PATHFIND_NORMAL || path.GetPath().size() < 2 ||
        me->GetPosition().GetExactDist(&goal) > radius)
        return false;

    auto const& end = path.GetPath().back();
    float const gap = goal.GetExactDist(end.x, end.y, end.z);
    if (gap > 0.75f || PartyPathLength(me->GetPosition(), path.GetPath()) + gap > radius + 0.25f)
        return false;

    return me->GetMap()->isInLineOfSight(me->GetPositionX(), me->GetPositionY(), me->GetPositionZ() + 0.75f,
        goal.GetPositionX(), goal.GetPositionY(), goal.GetPositionZ() + 0.75f, me->GetPhases());
}

bool BotGroupAI::TryPartyFollowPath(Position const& goal, float radius)
{
    PathGenerator path(me);
    if (!path.CalculatePath(goal.GetPositionX(), goal.GetPositionY(), goal.GetPositionZ(), false, false, false) ||
        path.GetPath().size() < 2)
        return false;

    auto const& end = path.GetPath().back();
    if (path.GetPathType() == PATHFIND_NORMAL)
    {
        if (ReachedPartyPosition(goal, radius, path))
        {
            m_Movement->ClearMovement();
            return true;
        }

        float const dx = end.x - goal.GetPositionX(), dy = end.y - goal.GetPositionY();
        return dx * dx + dy * dy <= 2.25f && std::fabs(end.z - goal.GetPositionZ()) <= 2.0f &&
            LaunchRdfValidatedPath(path);
    }

    // Repath to the end of a useful partial walk. SHORT can contain a shortcut
    // through geometry and must never be treated as a navigable partial walk.
    if (path.GetPathType() != PATHFIND_INCOMPLETE ||
        me->GetPosition().GetExactDist(end.x, end.y, end.z) < 2.0f ||
        goal.GetExactDist(end.x, end.y, end.z) + 1.0f >= me->GetPosition().GetExactDist(&goal))
        return false;

    Position const step{end.x, end.y, end.z};
    PathGenerator segment(me);
    if (!segment.CalculatePath(step.GetPositionX(), step.GetPositionY(), step.GetPositionZ(), false, false, false) ||
        segment.GetPathType() != PATHFIND_NORMAL || segment.GetPath().size() < 2)
        return false;
    auto const& segmentEnd = segment.GetPath().back();
    return step.GetExactDist(segmentEnd.x, segmentEnd.y, segmentEnd.z) <= 0.75f &&
        LaunchRdfValidatedPath(segment);
}

bool BotGroupAI::TryCordanaApproachFollow()
{
    using namespace FelsoriaMechanics;
    constexpr uint32 VaultOfTheWardens = 1493;
    constexpr uint32 CordanaDoor = 246049;
    // Encounter indices match vault_of_the_wardens.h.
    constexpr uint32 DoorSpiritEncounter = 4;
    constexpr uint32 CordanaEncounter = 5;
    // The instance spawn data puts the door at (4216.83, -297.158, -281.589)
    // and its guardian at (4234.51, -297.597, -281.4). The arena starts at x=4081.06.
    constexpr float doorX = 4216.83f;
    constexpr float approachEndX = 4082.0f;

    Player* leader = m_MasterPlayer;
    if (me->GetMapId() != VaultOfTheWardens || !leader || leader->IsPlayerBot() || !leader->isAlive() ||
        !me->isAlive() || me->isInCombat() || m_MechanicOwned || m_StopFollow || m_ForceFlee ||
        me->HasUnitState(UNIT_STATE_STUNNED | UNIT_STATE_CONFUSED | UNIT_STATE_FLEEING) ||
        leader->HasUnitMovementFlag(MOVEMENTFLAG_FALLING | MOVEMENTFLAG_FALLING_FAR))
        return false;

    Vec const here{me->GetPositionX(), me->GetPositionY(), me->GetPositionZ()};
    Vec const anchor{leader->GetPositionX(), leader->GetPositionY(), leader->GetPositionZ()};
    auto onApproachLevel = [](Vec const& p) {
        return std::isfinite(p.x) && std::fabs(p.y + 297.5f) <= 8.0f && std::fabs(p.z + 281.5f) <= 2.5f;
    };
    if (here.x < approachEndX || here.x > 4235.0f || anchor.x > here.x - 1.0f || anchor.x < 4020.0f ||
        !onApproachLevel(here) || !onApproachLevel(anchor))
        return false;

    auto blocked = [&](char const* reason) {
        if (m_RdfTraceTick == 10000)
            TC_LOG_INFO(LOG_FILTER_LFG, "VAULT_CORDANA_APPROACH_BLOCKED account=%u reason=%s bot=(%.2f,%.2f,%.2f) leader=(%.2f,%.2f,%.2f)",
                me->GetSession()->GetAccountId(), reason, here.x, here.y, here.z, anchor.x, anchor.y, anchor.z);
        return false;
    };

    InstanceScript* instance = me->GetInstanceScript();
    if (!instance || instance->GetBossState(DoorSpiritEncounter) != DONE ||
        instance->GetBossState(CordanaEncounter) == IN_PROGRESS ||
        instance->GetBossState(CordanaEncounter) == DONE)
        return blocked("encounter_state");

    if (here.x >= doorX - 2.0f)
    {
        GameObject* door = me->FindNearestGameObject(CordanaDoor, 25.0f);
        if (!door || !door->IsInWorld() || !door->isSpawned() || !me->InSamePhase(door) ||
            door->GetGoState() != GO_STATE_ACTIVE)
            return blocked("door_not_open");
    }

    for (GroupReference* ref = me->GetGroup()->GetFirstMember(); ref; ref = ref->next())
        if (Player* member = ref->getSource())
            if (member->IsInWorld() && member->GetMap() == me->GetMap() && member->isInCombat())
                return false;

    float const dx = anchor.x - here.x;
    float const dy = anchor.y - here.y;
    float const horizontal = std::sqrt(dx * dx + dy * dy);
    float const maxFraction = std::min((approachEndX - here.x) / dx, (horizontal - 1.5f) / horizontal);
    auto floor = [&](Vec point) {
        return me->GetHeight(point.x, point.y, point.z + 2.0f, true, 6.0f);
    };
    auto sight = [&](Vec a, Vec b) {
        return me->GetMap()->isInLineOfSight(a.x, a.y, a.z + 0.75f, b.x, b.y, b.z + 0.75f, me->GetPhases());
    };
    for (float distance : {12.0f, 6.0f, 3.0f})
    {
        float const fraction = std::min(distance / horizontal, maxFraction);
        if (fraction * horizontal < 1.0f)
            break;

        Vec end = lerp(here, anchor, fraction);
        end.z = floor(end);
        if (!onApproachLevel(end) || !walkableEscape({here, end}, floor, sight, 13.0f))
            continue;

        Movement::PointsArray points{{here.x, here.y, here.z}, {end.x, end.y, end.z}};
        if (LaunchPartyValidatedRoute(points))
        {
            if (m_RdfTraceTick == 10000)
                TC_LOG_INFO(LOG_FILTER_LFG, "VAULT_CORDANA_APPROACH_WALK account=%u x=%.2f toX=%.2f",
                    me->GetSession()->GetAccountId(), here.x, end.x);
            return true;
        }
    }

    return blocked("no_safe_ground_segment");
}

// FELSORIA_DUNGEON_COMBAT_V1: no second pathfinder or floor projection.
bool BotGroupAI::LaunchRdfValidatedPath(PathGenerator const& path)
{
    if(!(path.GetPathType()&PATHFIND_NORMAL) ||
       (path.GetPathType()&(PATHFIND_NOPATH|PATHFIND_NOT_USING_PATH|PATHFIND_INCOMPLETE|PATHFIND_SHORTCUT|PATHFIND_SHORT)))return false;
    return LaunchPartyValidatedRoute(path.GetPath());
}

bool BotGroupAI::LaunchPartyValidatedRoute(std::vector<G3D::Vector3> const& points)
{
    if (points.size() < 2 || m_MechanicOwned || PathApproachesBlockedBoss(points))
        return false;
    auto const& end=points.back();
    if (UsesGroundPartyPathing() && me->GetPosition().GetExactDist(end.x, end.y, end.z) < 0.25f &&
        PartyPathLength(me->GetPosition(), points) < 0.25f)
        return false;
    std::vector<FelsoriaMechanics::Vec> route;
    route.push_back({me->GetPositionX(),me->GetPositionY(),me->GetPositionZ()});
    for(auto const& p:points)route.push_back({p.x,p.y,p.z});
    if(!AllowsDungeonRoute(route))return false;
    uint32 now=getMSTime();
    if(me->movespline && !me->movespline->Finalized()) {
        auto old=me->movespline->FinalDestination();
        float dx=old.x-end.x,dy=old.y-end.y,dz=old.z-end.z;
        if(dx*dx+dy*dy+dz*dz<=1.0f) {
            float px=me->GetPositionX()-m_RdfPathProgressPosition.GetPositionX();
            float py=me->GetPositionY()-m_RdfPathProgressPosition.GetPositionY();
            float pz=me->GetPositionZ()-m_RdfPathProgressPosition.GetPositionZ();
            if(px*px+py*py+pz*pz>0.0625f) {
                m_RdfPathProgressPosition=me->GetPosition();m_RdfPathProgressTime=now;
            }
            if(!RdfRotationPolicy::elapsed(now,m_RdfPathProgressTime,4000))return true;
            TC_LOG_INFO(LOG_FILTER_LFG,"RDF_PATH_RETRY account=%u reason=no_progress",me->GetSession()->GetAccountId());
        }
    }
    // FELSORIA_FORMATION_RECOVERY_V1: a previous generator must not restart
    // its old path after we launch this validated raw spline.
    m_Movement->ClearMovement();
    me->GetMotionMaster()->Clear();
    Movement::MoveSplineInit init(*me);
    init.MovebyPath(points);init.SetWalk(false);
    if(init.Launch()<=0)return false;
    m_RdfPathProgressPosition=me->GetPosition();m_RdfPathProgressTime=now;
    return true;
}

// FELSORIA_AOE_RESUME_V1: full-ring recovery and at most two short detour legs.
bool BotGroupAI::ProcessRdfCombatPosition(Unit* target,float minRange,float maxRange)
{
    if(m_MechanicOwned || ShouldBlockBossPull(target))return true;
    if(!target || !target->IsInWorld() || target->GetMap()!=me->GetMap() ||
       me->IsBeingTeleported() || me->IsChangeMap() || IsNotMovement())return false;
    bool const targetVisible = me->IsWithinLOSInMap(target);
    bool const cornerRoute = UsesGroundPartyPathing() && !targetVisible;
    bool closeCombat=(IsTankBotAI() || IsMeleeBotAI()) && target->IsHostileTo(me);
    if(closeCombat && me->IsWithinMeleeRange(target) && targetVisible){
        m_RdfCombatDetourMoving=false;m_RdfCombatDetourSteps=0;return true;
    }
    float current=me->GetDistance(target);
    if(m_RdfCombatDetourTarget!=target->GetGUID() ||
       target->GetDistance(m_RdfCombatDetourAnchor)>2.0f){
        m_RdfCombatDetourTarget=target->GetGUID();m_RdfCombatDetourAnchor=target->GetPosition();
        m_RdfCombatDetourMoving=false;m_RdfCombatDetourSteps=0;
    }
    if(m_RdfCombatDetourMoving){
        bool keep=false;
        if(me->movespline && !me->movespline->Finalized()){
            auto end=me->movespline->FinalDestination();
            float dx=end.x-m_RdfCombatDetourDestination.GetPositionX();
            float dy=end.y-m_RdfCombatDetourDestination.GetPositionY();
            float dz=end.z-m_RdfCombatDetourDestination.GetPositionZ();
            keep=dx*dx+dy*dy+dz*dz<=1.0f && me->GetDistance(m_RdfCombatDetourDestination)>1.0f;
        }
        if(keep && me->GetDistance(m_RdfPathProgressPosition)>0.25f){
            m_RdfPathProgressPosition=me->GetPosition();m_RdfPathProgressTime=getMSTime();
        }
        if(keep && !RdfRotationPolicy::elapsed(getMSTime(),m_RdfPathProgressTime,4000))return true;
        m_RdfCombatDetourMoving=false;
    }
    if(!closeCombat && current>=minRange && current<=maxRange && targetVisible){
        m_RdfCombatDetourMoving=false;m_RdfCombatDetourSteps=0;return true;
    }
    if(closeCombat){minRange=0;maxRange=4.0f;}
    uint32 now=getMSTime();
    if(m_RdfPositionTick && !RdfRotationPolicy::elapsed(now,m_RdfPositionTick,500))return true;
    m_RdfPositionTick=now;
    float desired=FelsoriaMechanics::combatRadius(current,minRange,maxRange,closeCombat);
    float base=std::atan2(me->GetPositionY()-target->GetPositionY(),me->GetPositionX()-target->GetPositionX())-target->GetOrientation();
    ++m_RdfPositionAttempt;
    NearCreatureVec idleCreatures;
    SearchCreatureListFromRange(me,idleCreatures,70.0f,false);
    auto tryPoint=[&](Position const& dest,bool detour)->bool{
        float dx=dest.GetPositionX()-target->GetPositionX(),dy=dest.GetPositionY()-target->GetPositionY();
        float distance=std::sqrt(dx*dx+dy*dy);
        if((!detour && (distance<minRange || distance>maxRange)) || std::fabs(dest.GetPositionZ()-target->GetPositionZ())>4.5f)return false;
        bool const needsSight = !detour || !cornerRoute;
        if(needsSight && !me->GetMap()->isInLineOfSight(dest.GetPositionX(),dest.GetPositionY(),dest.GetPositionZ()+0.75f,
           target->GetPositionX(),target->GetPositionY(),target->GetPositionZ()+0.75f,me->GetPhases()))return false;
        PathGenerator path(me);
        if(!path.CalculatePath(dest.GetPositionX(),dest.GetPositionY(),dest.GetPositionZ(),false,false,false) || path.GetPathType()!=PATHFIND_NORMAL)return false;
        auto const& points=path.GetPath();if(points.size()<2)return false;
        auto const& end=points.back();dx=end.x-dest.GetPositionX();dy=end.y-dest.GetPositionY();
        if(dx*dx+dy*dy>0.25f || std::fabs(end.z-dest.GetPositionZ())>0.5f)return false;
        float tx=end.x-target->GetPositionX(),ty=end.y-target->GetPositionY();
        float actualRange=std::sqrt(tx*tx+ty*ty);
        if(!detour && (actualRange<minRange || actualRange>maxRange))return false;
        if(needsSight && !me->GetMap()->isInLineOfSight(end.x,end.y,end.z+0.75f,
           target->GetPositionX(),target->GetPositionY(),target->GetPositionZ()+0.75f,me->GetPhases()))return false;
        float const direct = me->GetPosition().GetExactDist(end.x, end.y, end.z);
        // A wall makes the straight-line distance a poor budget for a walk.
        float const limit = cornerRoute ? (detour ? 18.0f : 55.0f) : std::min(55.0f, direct * 1.75f + 4.0f);
        if (PartyPathLength(me->GetPosition(), points) > limit)
            return false;
        // Expanded approaches must not body-pull a new pack.
        for(Creature* creature:idleCreatures){
            if(!creature || !creature->IsInWorld() || !creature->isAlive() ||
               creature->isInCombat() || !me->InSamePhase(creature) ||
               !creature->IsHostileTo(me) || creature->GetReactState()!=REACT_AGGRESSIVE)continue;
            float radius=creature->GetAttackDistance(me)+2.0f;
            FelsoriaMechanics::Vec previousPoint{me->GetPositionX(),me->GetPositionY(),me->GetPositionZ()};
            for(auto const& point:points){
                FelsoriaMechanics::Vec next{point.x,point.y,point.z};
                if(std::fabs(next.z-creature->GetPositionZ())<6.0f &&
                   FelsoriaMechanics::segmentDistance2({creature->GetPositionX(),creature->GetPositionY()},previousPoint,next)<radius*radius)return false;
                previousPoint=next;
            }
        }
        if(!LaunchRdfValidatedPath(path))return false;
        if(detour){
            m_RdfCombatDetourDestination.Relocate(end.x,end.y,end.z);
            m_RdfCombatDetourMoving=true;++m_RdfCombatDetourSteps;
            TC_LOG_INFO(LOG_FILTER_LFG,"RDF_COMBAT_DETOUR account=%u target=%u step=%u",
                me->GetSession()->GetAccountId(),target->GetEntry(),m_RdfCombatDetourSteps);
        }else m_RdfCombatDetourSteps=0;
        return true;
    };
    // Nearest side first; widened angles cover the rest of the target ring.
    float offsets[]={0.0f,0.25f,-0.25f,0.5f,-0.5f,1.0f,-1.0f,
        1.5f,-1.5f,2.0f,-2.0f,2.5f,-2.5f,3.14159265f};
    for(float offset:offsets){
        Position dest;target->GetFirstCollisionPosition(dest,desired,base+offset);
        if(tryPoint(dest,false))return true;
    }
    // Live hazards do not alter the native mmap mesh. Reach a safe side waypoint
    // first, then recompute the final native path from that real position.
    // Limit lateral steps until the target moves or a combat route succeeds.
    if(m_RdfCombatDetourSteps<2){
        float radius=std::max(desired+4.0f,std::min(14.0f,std::max(8.0f,current)));
        for(float offset:{1.57079633f,-1.57079633f}){
            Position via;target->GetFirstCollisionPosition(via,radius,base+offset);
            if(me->GetDistance(via)<=2.0f)continue;
            if(tryPoint(via,true))return true;
        }
    }
    if(m_RdfPositionAttempt%10==0)
        TC_LOG_INFO(LOG_FILTER_LFG,"RDF_COMBAT_POSITION_BLOCKED account=%u target=%u reason=no_safe_combat_path",
            me->GetSession()->GetAccountId(),target->GetEntry());
    return false;
}
