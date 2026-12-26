/*
 * Copyright (C) 2008-2016 TrinityCore <http://www.trinitycore.org/>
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

#include "Session.h"
#include "BattlenetRpcErrorCodes.h"
#include "ByteConverter.h"
#include "Database/DatabaseEnv.h"
#include "LoginRESTService.h"
#include "JSON/ProtobufJSON.h"
#include "RealmList.h"
#include "ServiceDispatcher.h"
#include "RealmList.pb.h"
#include "StringFormat.h"

#include <zlib.h>
#include <memory>
#include <new>
#include "Timer.h"

#pragma pack(push, 1)

void Battlenet::Session::AccountInfo::LoadResult(PreparedQueryResult result)
{
    // SELECT a.id, a.username, a.locked, a.lock_country, a.last_ip, a.failed_logins, ab.unbandate > UNIX_TIMESTAMP(), ab.unbandate = ab.bandate, a.activate, a.access_ip, ab.unbandate, aa.gmlevel
    Field* fields = result->Fetch();
    Id = fields[0].GetUInt32();
    Login = fields[1].GetString();
    DisplayName = Login;
    IsLockedToIP = fields[2].GetBool();
    LockCountry = fields[3].GetString();
    LastIP = fields[4].GetString();
    FailedLogins = fields[5].GetUInt32();
    IsSuspended = fields[6].GetUInt64() != 0;
    IsBanned = fields[7].GetUInt64() != 0;
    IsActivated = fields[8].GetUInt8();
    Pid = fields[9].GetUInt32();

    // a.id, a.username, ab.unbandate, ab.unbandate = ab.bandate, aa.gmlevel
    UnbanDate = fields[10].GetUInt32();
    SecurityLevel = AccountTypes(fields[11].GetUInt8());
}

uint32 Battlenet::Session::_maxIncomingPayloadSize = Battlenet::Session::DefaultMaxIncomingPayload;
uint32 Battlenet::Session::_incomingFrameTimeoutMs = 1000 * Battlenet::Session::DefaultIncomingFrameTimeout;
std::shared_ptr<Battlenet::IncomingBufferBudget> Battlenet::Session::_incomingBudget =
    std::make_shared<Battlenet::IncomingBufferBudget>(uint64(Battlenet::Session::DefaultIncomingBudgetMiB) * 1024 * 1024);

bool Battlenet::Session::ConfigureIncomingBuffers(int32 payloadBytes, int32 budgetMiB, int32 timeoutSeconds)
{
    if (payloadBytes < 1 || payloadBytes > 16 * 1024 * 1024 || budgetMiB < 1 || budgetMiB > 16384 ||
        timeoutSeconds < 1 || timeoutSeconds > 300)
        return false;

    uint64 const budgetBytes = uint64(budgetMiB) * 1024 * 1024;
    if (budgetBytes < uint64(payloadBytes) + 65535)
        return false;

    _incomingBudget = std::make_shared<IncomingBufferBudget>(budgetBytes);
    _maxIncomingPayloadSize = uint32(payloadBytes);
    _incomingFrameTimeoutMs = uint32(timeoutSeconds) * 1000;
    return true;
}

void Battlenet::Session::ReleaseIncomingFrame()
{
    _headerBuffer = MessageBuffer(0);
    _packetBuffer = MessageBuffer(0);
    _incomingFrame.Release();
    _incomingHeaderPrepared = false;
    _incomingPayloadPrepared = false;
}

Battlenet::Session::Session(tcp::socket&& socket) : BattlenetSocket(std::move(socket)), _incomingFrame(_incomingBudget),
_headerLengthBuffer(2), _headerBuffer(0), _packetBuffer(0), _accountInfo(new AccountInfo()), _build(0), _authed(false), _requestToken(0)
{
}

Battlenet::Session::~Session() = default;

void Battlenet::Session::AsyncHandshake()
{
    underlying_stream().async_handshake(boost::asio::ssl::stream_base::server, std::bind(&Session::HandshakeHandler, shared_from_this(), std::placeholders::_1));
}

void Battlenet::Session::Start()
{
    std::string ip_address = GetRemoteIpAddress().to_string();
    TC_LOG_TRACE(LOG_FILTER_BATTLENET, "%s Accepted connection", GetClientInfo().c_str());

    // Verify that this IP is not in the ip_banned table
    LoginDatabase.Execute(LoginDatabase.GetPreparedStatement(LOGIN_DEL_EXPIRED_IP_BANS));

    PreparedStatement* stmt = LoginDatabase.GetPreparedStatement(LOGIN_SEL_IP_INFO);
    stmt->setString(0, ip_address);
    PreparedQueryResult result = LoginDatabase.Query(stmt);

    if (result)
    {
        TC_LOG_DEBUG(LOG_FILTER_BATTLENET, "%s tries to log in using banned IP!", GetClientInfo().c_str());
        CloseSocket();
        return;
    }

    AsyncHandshake();
}

bool Battlenet::Session::Update()
{
    if (_incomingFrame.Bytes() && getMSTimeDiff(_incomingFrameStarted, getMSTime()) > _incomingFrameTimeoutMs)
    {
        CloseSocket();
        ReleaseIncomingFrame();
        return false;
    }

    if (!BattlenetSocket::Update())
    {
        TC_LOG_TRACE(LOG_FILTER_BATTLENET, "%s BattlenetSocket::Update() failture", GetClientInfo().c_str());
        ReleaseIncomingFrame();
        return false;
    }

    return true;
}

uint32 Battlenet::Session::GetAccountId() const
{
    return IsAuthenticated() ? _accountInfo->Id : 0;
}

void Battlenet::Session::SendRequest(uint32 serviceHash, uint32 methodId, pb::Message const* request, std::function<void(MessageBuffer)> callback)
{
    _responseCallbacks[_requestToken] = std::move(callback);
    SendRequest(serviceHash, methodId, request);
}

void Battlenet::Session::AsyncWrite(MessageBuffer* packet)
{
    if (!IsOpen())
    {
        TC_LOG_TRACE(LOG_FILTER_BATTLENET, "%s Battlenet::Session::AsyncWrite !IsOpen()", GetClientInfo().c_str());
        return;
    }

    QueuePacket(std::move(*packet));
}

void Battlenet::Session::SendResponse(uint32 token, pb::Message const* response)
{
    Header header;
    header.set_token(token);
    header.set_service_id(0xFE);
    header.set_size(response->ByteSize());

    uint16 headerSize = header.ByteSize();
    EndianConvertReverse(headerSize);

    // Allocate the complete wire packet before taking any write pointer.
    int const headerBytes = header.ByteSize();
    int const payloadBytes = response->ByteSize();
    MessageBuffer packet(sizeof(headerSize) + std::size_t(headerBytes) + std::size_t(payloadBytes));
    packet.Write(&headerSize, sizeof(headerSize));
    if (!header.SerializeToArray(packet.GetWritePointer(), headerBytes))
    {
        TC_LOG_ERROR(LOG_FILTER_BATTLENET, "Failed to serialize bnet packet header");
        CloseSocket();
        return;
    }
    packet.WriteCompleted(headerBytes);
    if (!response->SerializeToArray(packet.GetWritePointer(), payloadBytes))
    {
        TC_LOG_ERROR(LOG_FILTER_BATTLENET, "Failed to serialize bnet packet payload");
        CloseSocket();
        return;
    }
    packet.WriteCompleted(payloadBytes);

    AsyncWrite(&packet);
}

void Battlenet::Session::SendResponse(uint32 token, uint32 status)
{
    Header header;
    header.set_token(token);
    header.set_status(status);
    header.set_service_id(0xFE);

    uint16 headerSize = header.ByteSize();
    EndianConvertReverse(headerSize);

    int const headerBytes = header.ByteSize();
    MessageBuffer packet(sizeof(headerSize) + std::size_t(headerBytes));
    packet.Write(&headerSize, sizeof(headerSize));
    if (!header.SerializeToArray(packet.GetWritePointer(), headerBytes))
    {
        TC_LOG_ERROR(LOG_FILTER_BATTLENET, "Failed to serialize bnet status header");
        CloseSocket();
        return;
    }
    packet.WriteCompleted(headerBytes);

    AsyncWrite(&packet);
}

void Battlenet::Session::SendRequest(uint32 serviceHash, uint32 methodId, pb::Message const* request)
{
    Header header;
    header.set_service_id(0);
    header.set_service_hash(serviceHash);
    header.set_method_id(methodId);
    header.set_size(request->ByteSize());
    header.set_token(_requestToken++);

    uint16 headerSize = header.ByteSize();
    EndianConvertReverse(headerSize);

    // Allocate the complete wire packet before taking any write pointer.
    int const headerBytes = header.ByteSize();
    int const payloadBytes = request->ByteSize();
    MessageBuffer packet(sizeof(headerSize) + std::size_t(headerBytes) + std::size_t(payloadBytes));
    packet.Write(&headerSize, sizeof(headerSize));
    if (!header.SerializeToArray(packet.GetWritePointer(), headerBytes))
    {
        TC_LOG_ERROR(LOG_FILTER_BATTLENET, "Failed to serialize bnet packet header");
        CloseSocket();
        return;
    }
    packet.WriteCompleted(headerBytes);
    if (!request->SerializeToArray(packet.GetWritePointer(), payloadBytes))
    {
        TC_LOG_ERROR(LOG_FILTER_BATTLENET, "Failed to serialize bnet packet payload");
        CloseSocket();
        return;
    }
    packet.WriteCompleted(payloadBytes);

    AsyncWrite(&packet);
}

uint32 Battlenet::Session::HandleLogon(authentication::v1::LogonRequest const* logonRequest)
{
    /*if (logonRequest->program() != "WoW" || logonRequest->program() != "WoWB")
    {
        TC_LOG_DEBUG(LOG_FILTER_BATTLENET, "[Battlenet::LogonRequest] %s attempted to log in with game other than WoW (using %s)!", GetClientInfo().c_str(), logonRequest->program().c_str());
        return ERROR_BAD_PROGRAM;
    }*/

    if (logonRequest->platform() != "Win" && logonRequest->platform() != "Wn64" && logonRequest->platform() != "Mc64")
    {
        TC_LOG_DEBUG(LOG_FILTER_BATTLENET, "[Battlenet::LogonRequest] %s attempted to log in from an unsupported platform (using %s)!", GetClientInfo().c_str(), logonRequest->platform().c_str());
        return ERROR_BAD_PLATFORM;
    }

    // FELSORIA_BNET_LOCALE_V29: enGB shares the canonical English server locale.
    std::string const requestedLocale = logonRequest->locale();
    std::string const canonicalLocale = requestedLocale == "enGB" ? "enUS" : requestedLocale;
    LocaleConstant const localeId = GetLocaleByName(canonicalLocale);
    if (localeId >= MAX_LOCALES || localeId == LOCALE_none || canonicalLocale != localeNames[localeId])
    {
        TC_LOG_DEBUG(LOG_FILTER_BATTLENET, "FELSORIA_BNET_LOCALE_V29 [Battlenet::LogonRequest] %s attempted to log in with unsupported locale (using %s)!", GetClientInfo().c_str(), logonRequest->locale().c_str());
        return ERROR_BAD_LOCALE;
    }

    _locale = canonicalLocale;
    _os = logonRequest->platform();

    auto const& endpoint = sLoginService.GetAddressForClient(GetRemoteIpAddress());

    challenge::v1::ChallengeExternalRequest externalChallenge;
    externalChallenge.set_payload_type("web_auth_url");
    externalChallenge.set_payload(Trinity::StringFormat("https://%s:%u/bnetserver/login/", endpoint.address().to_string().c_str(), endpoint.port()));
    Service<challenge::v1::ChallengeListener>(this).OnExternalChallenge(&externalChallenge);
    return ERROR_OK;
}

uint32 Battlenet::Session::HandleVerifyWebCredentials(authentication::v1::VerifyWebCredentialsRequest const* verifyWebCredentialsRequest)
{
    _authed = false;
    _accountInfo.reset();

    authentication::v1::LogonResult logonResult;
    logonResult.set_error_code(0);
    auto accountInfo = sLoginService.VerifyLoginTicket(verifyWebCredentialsRequest->web_credentials());
    if (!accountInfo)
    {
        TC_LOG_TRACE(LOG_FILTER_BATTLENET, "%s Battlenet::Session::HandleVerifyWebCredentials ERROR_DENIED", GetClientInfo().c_str());
        return ERROR_DENIED;
    }

    std::string ip_address = GetRemoteIpAddress().to_string();

    // If the IP is 'locked', check that the player comes indeed from the correct IP address
    if (accountInfo->IsLockedToIP)
    {
        TC_LOG_DEBUG(LOG_FILTER_BATTLENET, "[Session::HandleVerifyWebCredentials] Account '%s' is locked to IP - '%s' is logging in from '%s'",
            accountInfo->Login.c_str(), accountInfo->LastIP.c_str(), ip_address.c_str());

        if (accountInfo->LastIP != ip_address)
            return ERROR_RISK_ACCOUNT_LOCKED;
    }
    else
    {
        TC_LOG_DEBUG(LOG_FILTER_BATTLENET, "[Session::HandleVerifyWebCredentials] Account '%s' is not locked to ip", accountInfo->Login.c_str());
        if (accountInfo->LockCountry.empty() || accountInfo->LockCountry == "00")
            TC_LOG_DEBUG(LOG_FILTER_BATTLENET, "[Session::HandleVerifyWebCredentials] Account '%s' is not locked to country", accountInfo->Login.c_str());
        else if (!accountInfo->LockCountry.empty() && !_ipCountry.empty())
        {
            TC_LOG_DEBUG(LOG_FILTER_BATTLENET, "[Session::HandleVerifyWebCredentials] Account '%s' is locked to country: '%s' Player country is '%s'",
                accountInfo->Login.c_str(), accountInfo->LockCountry.c_str(), _ipCountry.c_str());

            if (_ipCountry != accountInfo->LockCountry)
                return ERROR_RISK_ACCOUNT_LOCKED;
        }
    }

    if (!accountInfo->IsActivated)
    {
        TC_LOG_DEBUG(LOG_FILTER_BATTLENET, "[Session::HandleVerifyWebCredentials] Account '%s' is not activate", accountInfo->Login.c_str());
        return ERROR_PARENTAL_CONTROL_RESTRICTION;
    }
    
    if (accountInfo->Pid > 0)
    {
        PreparedStatement* stmt = LoginDatabase.GetPreparedStatement(LOGIN_SEL_ACCOUNT_IP_ACCESS);
        stmt->setUInt32(0, accountInfo->Pid);

        PreparedQueryResult checkip = LoginDatabase.Query(stmt);
        if (checkip)
        {
            bool locked = true;
            const char* myip = ip_address.c_str();
            unsigned long my_ip = inet_addr(myip);            // Convert your IP to uint32
            do
            {                            
                Field* fields_ip = checkip->Fetch();
                const char* minip = fields_ip[0].GetCString();
                const char* maxip = fields_ip[1].GetCString();
                
                unsigned long min_ip = inet_addr(minip);
                
                if (min_ip == INADDR_NONE)
                    continue;
                
                unsigned long max_ip = inet_addr(maxip);
                
                if (max_ip == INADDR_NONE)
                    max_ip = min_ip;
                

                if ((my_ip >= min_ip) && (my_ip <= max_ip))  // all right
                {
                    locked = false;
                    break;
                }        
            } while (checkip->NextRow());
         
            if (locked)
                return ERROR_RISK_ACCOUNT_LOCKED;
        }
    }
   
    
    // If the account is banned, reject the logon attempt
    if (accountInfo->IsBanned)
    {
        TC_LOG_DEBUG(LOG_FILTER_BATTLENET, "%s [Session::HandleVerifyWebCredentials] Banned account %s tried to login!", GetClientInfo().c_str(), accountInfo->Login.c_str());
        return ERROR_GAME_ACCOUNT_BANNED;
    }
    else if (accountInfo->IsSuspended)
    {
        TC_LOG_DEBUG(LOG_FILTER_BATTLENET, "%s [Session::HandleVerifyWebCredentials] Temporarily banned account %s tried to login!", GetClientInfo().c_str(), accountInfo->Login.c_str());
        return ERROR_GAME_ACCOUNT_SUSPENDED;
    }

    logonResult.mutable_account_id()->set_low(accountInfo->Id);
    logonResult.mutable_account_id()->set_high(UI64LIT(0x100000000000000));
    EntityId* gameAccountId = logonResult.add_game_account_id();
    gameAccountId->set_low(accountInfo->Id);
    gameAccountId->set_high(UI64LIT(0x200000200576F57));

    if (!_ipCountry.empty())
        logonResult.set_geoip_country(_ipCountry);

    BigNumber k;
    k.SetRand(8 * 64);
    logonResult.set_session_key(k.AsByteArray(64).get(), 64);

    _accountInfo = std::move(accountInfo);
    _authed = true;

    Service<authentication::v1::AuthenticationListener>(this).OnLogonComplete(&logonResult);
    return ERROR_OK;
}

uint32 Battlenet::Session::HandleGetAccountState(account::v1::GetAccountStateRequest const* request, account::v1::GetAccountStateResponse* response)
{
    if (!IsAuthenticated())
    {
        TC_LOG_TRACE(LOG_FILTER_BATTLENET, "%s Battlenet::Session::HandleGetAccountState ERROR_DENIED", GetClientInfo().c_str());
        return ERROR_DENIED;
    }

    if (request->options().field_privacy_info())
    {
        response->mutable_state()->mutable_privacy_info()->set_is_using_rid(false);
        response->mutable_state()->mutable_privacy_info()->set_is_real_id_visible_for_view_friends(false);
        response->mutable_state()->mutable_privacy_info()->set_is_hidden_from_friend_finder(true);

        response->mutable_tags()->set_privacy_info_tag(0xD7CA834D);
    }

    return ERROR_OK;
}

uint32 Battlenet::Session::HandleGetGameAccountState(account::v1::GetGameAccountStateRequest const* request, account::v1::GetGameAccountStateResponse* response)
{
    if (!IsAuthenticated())
        return ERROR_DENIED;

    if (request->options().field_game_level_info())
    {
        response->mutable_state()->mutable_game_level_info()->set_name(_accountInfo->DisplayName);
        response->mutable_state()->mutable_game_level_info()->set_program(5730135); // WoW

        response->mutable_tags()->set_game_level_info_tag(0x5C46D483);
    }

    if (request->options().field_game_status())
    {
        response->mutable_state()->mutable_game_status()->set_is_suspended(_accountInfo->IsSuspended);
        response->mutable_state()->mutable_game_status()->set_is_banned(_accountInfo->IsBanned);
        response->mutable_state()->mutable_game_status()->set_suspension_expires(uint64(_accountInfo->UnbanDate) * 1000000);

        response->mutable_state()->mutable_game_status()->set_program(5730135); // WoW
        response->mutable_tags()->set_game_status_tag(0x98B75F99);
    }

    return ERROR_OK;
}

std::unordered_map<std::string, Battlenet::Session::ClientRequestHandler> const Battlenet::Session::ClientRequestHandlers =
{
    { "Command_RealmListTicketRequest_v1_b9", &Battlenet::Session::GetRealmListTicket },
    { "Command_LastCharPlayedRequest_v1_b9", &Battlenet::Session::GetLastCharPlayed },
    { "Command_RealmListRequest_v1_b9", &Battlenet::Session::GetRealmList },
    { "Command_RealmJoinRequest_v1_b9", &Battlenet::Session::JoinRealm },
};

uint32 Battlenet::Session::HandleProcessClientRequest(game_utilities::v1::ClientRequest const* request, game_utilities::v1::ClientResponse* response)
{
    if (!IsAuthenticated())
    {
        TC_LOG_ERROR(LOG_FILTER_BATTLENET, "%s sent ClientRequest with ERROR_DENIED", GetClientInfo().c_str());
        return ERROR_DENIED;
    }

    Attribute const* command = nullptr;
    std::unordered_map<std::string, Variant const*> params;

    for (int32 i = 0; i < request->attribute_size(); ++i)
    {
        Attribute const& attr = request->attribute(i);
        params[attr.name()] = &attr.value();
        if (strstr(attr.name().c_str(), "Command_") == attr.name().c_str())
            command = &attr;
    }

    if (!command)
    {
        TC_LOG_ERROR(LOG_FILTER_BATTLENET, "%s sent ClientRequest with no command.", GetClientInfo().c_str());
        return ERROR_RPC_MALFORMED_REQUEST;
    }

    auto itr = ClientRequestHandlers.find(command->name());
    if (itr == ClientRequestHandlers.end())
    {
        TC_LOG_ERROR(LOG_FILTER_BATTLENET, "%s sent ClientRequest with unknown command %s.", GetClientInfo().c_str(), command->name().c_str());
        return ERROR_RPC_NOT_IMPLEMENTED;
    }

    return (this->*itr->second)(params, response);
}

inline Variant const* GetParam(std::unordered_map<std::string, Variant const*> const& params, char const* paramName)
{
    auto itr = params.find(paramName);
    return itr != params.end() ? itr->second : nullptr;
}

uint32 Battlenet::Session::GetRealmListTicket(std::unordered_map<std::string, Variant const*> const& params, game_utilities::v1::ClientResponse* response)
{
    bool validIdentity = false;
    if (Variant const* identity = GetParam(params, "Param_Identity"))
    {
        ::JSON::RealmList::RealmListTicketIdentity data;
        std::size_t jsonStart = identity->blob_value().find(':');
        if (jsonStart != std::string::npos && ::JSON::Deserialize(identity->blob_value().substr(jsonStart + 1), &data))
            if (_accountInfo->Id == data.gameaccountid())
                validIdentity = true;
    }

    if (!validIdentity)
        return ERROR_UTIL_SERVER_INVALID_IDENTITY_ARGS;

    if (_accountInfo->IsBanned)
        return ERROR_GAME_ACCOUNT_BANNED;
    else if (_accountInfo->IsSuspended)
        return ERROR_GAME_ACCOUNT_SUSPENDED;

    if (Variant const* clientInfo = GetParam(params, "Param_ClientInfo"))
    {
        ::JSON::RealmList::RealmListTicketClientInformation data;
        std::size_t jsonStart = clientInfo->blob_value().find(':');
        if (jsonStart != std::string::npos && ::JSON::Deserialize(clientInfo->blob_value().substr(jsonStart + 1), &data))
        {
            if (_clientSecret.size() == data.info().secret().size())
            {
                _build = data.info().version().versionbuild();
                memcpy(_clientSecret.data(), data.info().secret().data(), _clientSecret.size());
            }
        }
    }

    if (!_build)
        return ERROR_WOW_SERVICES_DENIED_REALM_LIST_TICKET;

    PreparedStatement* stmt = LoginDatabase.GetPreparedStatement(LOGIN_UPD_LAST_LOGIN_INFO);
    stmt->setString(0, GetRemoteIpAddress().to_string());
    stmt->setUInt8(1, GetLocaleByName(_locale));
    stmt->setString(2, _os);
    stmt->setUInt32(3, _accountInfo->Id);

    LoginDatabase.Execute(stmt);

    Attribute* attribute = response->add_attribute();
    attribute->set_name("Param_RealmListTicket");
    attribute->mutable_value()->set_blob_value("AuthRealmListTicket");

    return ERROR_OK;
}

uint32 Battlenet::Session::GetLastCharPlayed(std::unordered_map<std::string, Variant const*> const& params, game_utilities::v1::ClientResponse* response)
{
    // FELSORIA_LAST_REALM_V1: resolve the last played character to its virtual realm.
    Variant const* subRegion = GetParam(params, "Command_LastCharPlayedRequest_v1_b9");
    if (!subRegion)
        return ERROR_UTIL_SERVER_UNKNOWN_REALM;

    bool const playerRealms = sRealmList->GetCanonicalRealmId(901) == 1 &&
        sConfigMgr->GetBoolDefault("Felsoria.VirtualRealms.PlayerRealms.Enable", false);
    LastPlayedCharacterInfo lastPlayedCharacter;
    bool found = false;

    if (playerRealms)
    {
        // Read again for realm switches during the same Battle.net session.
        // The login-ticket cache can predate the most recent worldserver save.
        PreparedStatement* stmt = LoginDatabase.GetPreparedStatement(LOGIN_SEL_BNET_LAST_PLAYER_CHARACTERS);
        stmt->setUInt32(0, _accountInfo->Id);
        if (PreparedQueryResult rows = LoginDatabase.Query(stmt))
        {
            do
            {
                Field* f = rows->Fetch();
                Battlenet::RealmHandle const savedRealm(f[1].GetUInt8(), f[2].GetUInt8(), f[3].GetUInt32());
                if (savedRealm.GetSubRegionAddress() != subRegion->string_value())
                    continue;

                uint32 const playedTime = f[6].GetUInt32();
                uint64 const guid = f[5].GetUInt64();
                if (!found || playedTime > lastPlayedCharacter.LastPlayedTime ||
                    (playedTime == lastPlayedCharacter.LastPlayedTime && guid > lastPlayedCharacter.CharacterGUID))
                {
                    lastPlayedCharacter.RealmId = savedRealm;
                    lastPlayedCharacter.CharacterName = f[4].GetString();
                    lastPlayedCharacter.CharacterGUID = guid;
                    lastPlayedCharacter.LastPlayedTime = playedTime;
                    found = true;
                }
            } while (rows->NextRow());
        }

        // An empty successful response leaves the client at the realm selector.
        // Never invent a history entry or fall back to the shared Felsoria realm.
        if (!found || !lastPlayedCharacter.CharacterGUID)
            return ERROR_OK;

        // Old saves contain the physical worldserver ID. The authoritative
        // character mapping also follows completed realm transfers.
        QueryResult mapping = LoginDatabase.PQuery(
            "SELECT m.realm_id,r.Region,r.Battlegroup FROM felsoria_character_realms m "
            "INNER JOIN realmlist r ON r.id=m.realm_id "
            "WHERE m.guid=" UI64FMTD " AND m.account_id=%u AND m.active=1",
            lastPlayedCharacter.CharacterGUID, _accountInfo->Id);
        if (!mapping)
            return ERROR_OK;

        Field* f = mapping->Fetch();
        uint32 const realmId = f[0].GetUInt32();
        if (!sRealmList->IsFelsoriaRealmVisible(realmId))
            return ERROR_OK;

        lastPlayedCharacter.RealmId = Battlenet::RealmHandle(f[1].GetUInt8(), f[2].GetUInt8(), realmId);
        if (lastPlayedCharacter.RealmId.GetSubRegionAddress() != subRegion->string_value())
            return ERROR_OK;

        Realm const* targetRealm = sRealmList->GetRealm(lastPlayedCharacter.RealmId);
        if (!targetRealm || targetRealm->AllowedSecurityLevel > _accountInfo->SecurityLevel)
            return ERROR_OK;
    }
    else
    {
        // Keep the original behavior when player virtual realms are disabled.
        auto const lastPlayerChar = _accountInfo->LastPlayedCharacters.find(subRegion->string_value());
        if (lastPlayerChar != _accountInfo->LastPlayedCharacters.end())
        {
            lastPlayedCharacter = lastPlayerChar->second;
            found = true;
        }
    }

    if (!found)
        return ERROR_OK;

    std::vector<uint8> compressed = sRealmList->GetRealmEntryJSON(lastPlayedCharacter.RealmId, _build);
    if (compressed.empty())
        return playerRealms ? ERROR_OK : ERROR_UTIL_SERVER_FAILED_TO_SERIALIZE_RESPONSE;

    Attribute* attribute = response->add_attribute();
    attribute->set_name("Param_RealmEntry");
    attribute->mutable_value()->set_blob_value(compressed.data(), compressed.size());

    attribute = response->add_attribute();
    attribute->set_name("Param_CharacterName");
    attribute->mutable_value()->set_string_value(lastPlayedCharacter.CharacterName);

    attribute = response->add_attribute();
    attribute->set_name("Param_CharacterGUID");
    attribute->mutable_value()->set_blob_value(&lastPlayedCharacter.CharacterGUID, sizeof(lastPlayedCharacter.CharacterGUID));

    attribute = response->add_attribute();
    attribute->set_name("Param_LastPlayedTime");
    attribute->mutable_value()->set_int_value(int32(lastPlayedCharacter.LastPlayedTime));
    return ERROR_OK;
}

uint32 Battlenet::Session::GetRealmList(std::unordered_map<std::string, Variant const*> const& params, game_utilities::v1::ClientResponse* response)
{
    // if this is the case, the wow account has not been properly loaded from the DB
    if (_accountInfo->Login == "")
        return ERROR_USER_SERVER_BAD_WOW_ACCOUNT;

    std::string subRegionId;
    if (Variant const* subRegion = GetParam(params, "Command_RealmListRequest_v1_b9"))
        subRegionId = subRegion->string_value();

    std::vector<uint8> compressed = sRealmList->GetRealmList(_build, subRegionId, sConfigMgr->GetIntDefault("Battlegroup", 1));

    if (compressed.empty())
        return ERROR_UTIL_SERVER_FAILED_TO_SERIALIZE_RESPONSE;

    Attribute* attribute = response->add_attribute();
    attribute->set_name("Param_RealmList");
    attribute->mutable_value()->set_blob_value(compressed.data(), compressed.size());

    // Felsoria P05: read current per-realm counts, including purchases this session.
    auto counts = _accountInfo->CharacterCounts;
    if (sRealmList->GetCanonicalRealmId(901) == 1 &&
        sConfigMgr->GetBoolDefault("Felsoria.VirtualRealms.PlayerRealms.Enable", false))
    {
        for (uint32 id : sRealmList->GetFelsoriaRealmIds(true))
            if (Realm const* r = sRealmList->GetRealm(Battlenet::RealmHandle(0,0,id)))
                counts[r->Id.GetAddress()] = 0;
        if (Realm const* canonical = sRealmList->GetRealm(Battlenet::RealmHandle(0,0,1)))
            counts[canonical->Id.GetAddress()] = 0;
        if (QueryResult rows = LoginDatabase.PQuery(
            "SELECT m.realm_id,COUNT(*) FROM felsoria_character_realms m "
            "WHERE m.account_id=%u "
            "AND m.active=1 GROUP BY m.realm_id", _accountInfo->Id))
            do
            {
                Field* f = rows->Fetch();
                uint32 id = f[0].GetUInt32();
                if (!sRealmList->IsFelsoriaRealmKnown(id))
                    continue;
                if (Realm const* r = sRealmList->GetRealm(Battlenet::RealmHandle(0,0,id)))
                    counts[r->Id.GetAddress()] = uint8(std::min<uint64>(255, f[1].GetUInt64()));
                if (id == 901)
                    if (Realm const* r = sRealmList->GetRealm(Battlenet::RealmHandle(0,0,1)))
                        counts[r->Id.GetAddress()] = uint8(std::min<uint64>(255, f[1].GetUInt64()));
            } while (rows->NextRow());
    }
    else
    {
    if (sRealmList->GetCanonicalRealmId(901) == 1)
    {
        if (Realm const* canonical = sRealmList->GetRealm(Battlenet::RealmHandle(0, 0, 1)))
        {
            auto found = counts.find(canonical->Id.GetAddress());
            uint8 count = found != counts.end() ? found->second : 0;
            for (uint32 aliasId : sRealmList->GetFelsoriaRealmIds(true))
                if (Realm const* alias = sRealmList->GetRealm(Battlenet::RealmHandle(0, 0, aliasId)))
                    counts[alias->Id.GetAddress()] = count;
        }
    }

    }

    ::JSON::RealmList::RealmCharacterCountList realmCharacterCounts;
    for (auto const& characterCount : counts)
    {
        ::JSON::RealmList::RealmCharacterCountEntry* countEntry = realmCharacterCounts.add_counts();
        countEntry->set_wowrealmaddress(characterCount.first);
        countEntry->set_count(characterCount.second);
    }

    std::string json = "JSONRealmCharacterCountList:" + ::JSON::Serialize(realmCharacterCounts);

    uLongf compressedLength = compressBound(json.length());
    compressed.resize(4 + compressedLength);
    *reinterpret_cast<uint32*>(compressed.data()) = json.length() + 1;

    if (compress(compressed.data() + 4, &compressedLength, reinterpret_cast<uint8 const*>(json.c_str()), json.length() + 1) != Z_OK)
        return ERROR_UTIL_SERVER_FAILED_TO_SERIALIZE_RESPONSE;

    attribute = response->add_attribute();
    attribute->set_name("Param_CharacterCountList");
    attribute->mutable_value()->set_blob_value(compressed.data(), compressedLength + 4);
    return ERROR_OK;
}

uint32 Battlenet::Session::JoinRealm(std::unordered_map<std::string, Variant const*> const& params, game_utilities::v1::ClientResponse* response)
{
    if (Variant const* realmAddress = GetParam(params, "Param_RealmAddress"))
        return sRealmList->JoinRealm(realmAddress->uint_value(), _build, GetRemoteIpAddress(), _clientSecret, GetLocaleByName(_locale), _os, _accountInfo->Login, response);

    return ERROR_WOW_SERVICES_INVALID_JOIN_TICKET;
}

uint32 Battlenet::Session::HandleGetAllValuesForAttribute(game_utilities::v1::GetAllValuesForAttributeRequest const* request, game_utilities::v1::GetAllValuesForAttributeResponse* response)
{
    if (!IsAuthenticated())
    {
        TC_LOG_TRACE(LOG_FILTER_BATTLENET, "%s Battlenet::Session::HandleGetAllValuesForAttribute ERROR_DENIED", GetClientInfo().c_str());
        return ERROR_DENIED;
    }

    if (request->attribute_key() == "Command_RealmListRequest_v1_b9")
    {
        sRealmList->WriteSubRegions(response);
        return ERROR_OK;
    }

    return ERROR_RPC_NOT_IMPLEMENTED;
}

void Battlenet::Session::HandshakeHandler(boost::system::error_code const& error)
{
    if (error)
    {
        TC_LOG_ERROR(LOG_FILTER_BATTLENET, "%s SSL Handshake failed %s", GetClientInfo().c_str(), error.message().c_str());
        CloseSocket();
        return;
    }

    AsyncRead();
}

template<bool(Battlenet::Session::*processMethod)(), MessageBuffer Battlenet::Session::*outputBuffer>
inline bool PartialProcessPacket(Battlenet::Session* session, MessageBuffer& inputBuffer)
{
    MessageBuffer& buffer = session->*outputBuffer;

    // We have full read header, now check the data payload
    if (buffer.GetRemainingSpace() > 0)
    {
        // need more data in the payload
        std::size_t readDataSize = std::min(inputBuffer.GetActiveSize(), buffer.GetRemainingSpace());
        buffer.Write(inputBuffer.GetReadPointer(), readDataSize);
        inputBuffer.ReadCompleted(readDataSize);
    }

    if (buffer.GetRemainingSpace() > 0)
    {
        TC_LOG_TRACE(LOG_FILTER_BATTLENET, "%s PartialProcessPacket", session->GetClientInfo().c_str());
        // Couldn't receive the whole data this time.
        ASSERT(inputBuffer.GetActiveSize() == 0);
        return false;
    }

    // just received fresh new payload
    if (!(session->*processMethod)())
    {
        TC_LOG_TRACE(LOG_FILTER_BATTLENET, "%s PartialProcessPacket processMethod", session->GetClientInfo().c_str());
        session->CloseSocket();
        return false;
    }

    return true;
}

void Battlenet::Session::ReadHandler()
{
    if (!IsOpen())
    {
        TC_LOG_TRACE(LOG_FILTER_BATTLENET, "%s ReadHandler() !IsOpen()", GetClientInfo().c_str());
        return;
    }

    MessageBuffer& packet = GetReadBuffer();
    while (packet.GetActiveSize() > 0)
    {
        if (!PartialProcessPacket<&Battlenet::Session::ReadHeaderLengthHandler, &Battlenet::Session::_headerLengthBuffer>(this, packet))
            break;

        if (!PartialProcessPacket<&Battlenet::Session::ReadHeaderHandler, &Battlenet::Session::_headerBuffer>(this, packet))
            break;

        if (!PartialProcessPacket<&Battlenet::Session::ReadDataHandler, &Battlenet::Session::_packetBuffer>(this, packet))
            break;

        _headerLengthBuffer.Reset();
        _headerBuffer.Reset();
    }

    AsyncRead();
}

bool Battlenet::Session::ReadHeaderLengthHandler()
{
    if (_incomingHeaderPrepared)
        return true;

    uint16 len = *reinterpret_cast<uint16*>(_headerLengthBuffer.GetReadPointer());
    EndianConvertReverse(len);
    if (!_incomingFrame.TryAdd(len))
        return false;
    _incomingFrameStarted = getMSTime();

    try
    {
        _headerBuffer = MessageBuffer(len);
        _incomingHeaderPrepared = true;
    }
    catch (std::bad_alloc const&)
    {
        ReleaseIncomingFrame();
        return false;
    }
    return true;
}

bool Battlenet::Session::ReadHeaderHandler()
{
    if (_incomingPayloadPrepared)
        return true;

    Header header;
    if (!header.ParseFromArray(_headerBuffer.GetReadPointer(), _headerBuffer.GetActiveSize()))
    {
        ReleaseIncomingFrame();
        return false;
    }

    if (header.size() > _maxIncomingPayloadSize || !_incomingFrame.TryAdd(header.size()))
    {
        ReleaseIncomingFrame();
        return false;
    }

    try
    {
        _packetBuffer = MessageBuffer(header.size());
        _incomingPayloadPrepared = true;
    }
    catch (std::bad_alloc const&)
    {
        ReleaseIncomingFrame();
        return false;
    }
    return true;
}

bool Battlenet::Session::ReadDataHandler()
{
    // Free framing storage and credits on return or exception; never delete Session.
    auto releaseFrame = [this](void*) { ReleaseIncomingFrame(); };
    std::unique_ptr<void, decltype(releaseFrame)> frameGuard(this, releaseFrame);

    Header header;
    ASSERT(header.ParseFromArray(_headerBuffer.GetReadPointer(), _headerBuffer.GetActiveSize()));

    if (header.service_id() != 0xFE)
    {
        sServiceDispatcher.Dispatch(this, header.service_hash(), header.token(), header.method_id(), std::move(_packetBuffer));
    }
    else
    {
        auto itr = _responseCallbacks.find(header.token());
        if (itr != _responseCallbacks.end())
        {
            itr->second(std::move(_packetBuffer));
            _responseCallbacks.erase(header.token());
        }
        else
            _packetBuffer.Reset();
    }

    return true;
}

std::string Battlenet::Session::GetClientInfo() const
{
    std::ostringstream stream;
    stream << '[' << GetRemoteIpAddress() << ':' << GetRemotePort();
    if (_accountInfo && !_accountInfo->Login.empty())
        stream << ", Account: " << _accountInfo->Login;

    stream << ']';

    return stream.str();
}
