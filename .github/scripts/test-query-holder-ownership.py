#!/usr/bin/env python3
"""Compile unchanged production holder sources with tracked database fixtures.

QueryHolder.cpp/.h, DatabaseEnvFwd.h and SQLOperation.h are copied byte for byte.
Only the connection, result objects, statements, MySQL SDK flag and logger are
fixtures. The legacy MyBot caller is extracted unchanged and run against an
explicit owning-callee fixture. No MySQL instance or world map is started.
"""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]

RESULT = r'''
#pragma once
#include <cassert>
#include <cstdint>
#include <cstring>
#include <cstdlib>
#include <memory>
#include <utility>
#include <vector>
#include "DatabaseEnvFwd.h"
using uint32 = std::uint32_t;
struct ResultSet {
    static int alive;
    unsigned rows, advances = 0;
    std::vector<int> payload;
    explicit ResultSet(unsigned n = 1) : rows(n), payload(64, 42) { ++alive; }
    ~ResultSet() { --alive; }
    unsigned GetRowCount() const { return rows; }
    bool NextRow() { ++advances; return advances <= rows; }
};
struct PreparedResultSet {
    static int alive;
    unsigned rows;
    std::vector<int> payload;
    explicit PreparedResultSet(unsigned n = 1) : rows(n), payload(64, 43) { ++alive; }
    ~PreparedResultSet() { --alive; }
    unsigned GetRowCount() const { return rows; }
};
'''

STATEMENT = r'''
#pragma once
struct PreparedStatement {
    static int alive;
    unsigned rows;
    explicit PreparedStatement(unsigned n = 1) : rows(n) { ++alive; }
    ~PreparedStatement() { --alive; }
};
'''

CONNECTION = r'''
#pragma once
#include "QueryResult.h"
#include "PreparedStatement.h"
#include "SQLOperation.h"
class MySQLConnection {
public:
    ResultSet* Query(char const* sql) { return new ResultSet(std::strcmp(sql, "empty") ? 1 : 0); }
    PreparedResultSet* Query(PreparedStatement* stmt) { return new PreparedResultSet(stmt->rows); }
};
'''

TEST = r'''
#include "MySQLConnection.h"
#include "QueryHolder.h"
#include <future>
#include <iostream>
#include <type_traits>

int ResultSet::alive = 0;
int PreparedResultSet::alive = 0;
int PreparedStatement::alive = 0;
struct DerivedHolder : SQLQueryHolder {
    static int alive;
    DerivedHolder() { ++alive; }
    ~DerivedHolder() { --alive; }
};
int DerivedHolder::alive = 0;

void noObjects() {
    assert(ResultSet::alive == 0);
    assert(PreparedResultSet::alive == 0);
    assert(PreparedStatement::alive == 0);
    assert(DerivedHolder::alive == 0);
}
SQLQueryHolder* filled() {
    auto* holder = new DerivedHolder;
    holder->SetSize(3); // Include a never-initialized slot.
    assert(holder->SetQuery(0, "raw"));
    assert(holder->SetPreparedQuery(1, new PreparedStatement));
    return holder;
}
void run(SQLQueryHolderTask& task) {
    MySQLConnection connection;
    task.SetConnection(&connection);
    assert(task.Execute());
}
void unreadAndTakenResults() {
    {
        SQLQueryHolder holder;
        holder.SetSize(2);
        assert(holder.SetQuery(0, "raw"));
        assert(holder.SetPreparedQuery(1, new PreparedStatement));
        holder.SetResult(0, new ResultSet);
        holder.SetPreparedResult(1, new PreparedResultSet);
    }
    noObjects(); // The original implementation fails here: unread results leak.
    QueryResult raw;
    PreparedQueryResult prepared;
    {
        SQLQueryHolder holder;
        holder.SetSize(3);
        assert(holder.SetQuery(0, "raw"));
        assert(holder.SetPreparedQuery(1, new PreparedStatement));
        holder.SetResult(0, new ResultSet);
        holder.SetPreparedResult(1, new PreparedResultSet);
        raw = holder.GetResult(0);
        prepared = holder.GetPreparedResult(1);
        assert(raw && raw->advances == 1 && prepared);
        assert(!holder.GetResult(0) && !holder.GetPreparedResult(1));
        assert(!holder.GetResult(9) && !holder.GetPreparedResult(9));
    }
    assert(raw->payload.at(63) == 42 && prepared->payload.at(63) == 43);
    raw.reset();
    prepared.reset();
    noObjects();
    {
        SQLQueryHolder holder;
        holder.SetSize(2);
        assert(holder.SetQuery(0, "raw"));
        assert(holder.SetPreparedQuery(1, new PreparedStatement));
        holder.SetResult(0, new ResultSet(0));
        holder.SetPreparedResult(1, new PreparedResultSet(0));
        holder.SetResult(9, new ResultSet);
        holder.SetPreparedResult(9, new PreparedResultSet);
        assert(!holder.GetResult(0) && !holder.GetPreparedResult(1));
    }
    noObjects();
}
void cancelledOrAbandoned() {
    {
        QueryResultHolderFuture future;
        { SQLQueryHolderTask queued(filled()); future = queued.GetFuture(); }
        bool broken = false;
        try { (void)future.get(); }
        catch (std::future_error const&) { broken = true; }
        assert(broken);
    }
    noObjects();
    {
        SQLQueryHolderTask task(filled());
        { auto abandoned = task.GetFuture(); }
        run(task);
    }
    noObjects(); // Abandoned before the database work completed.
    {
        auto task = std::make_unique<SQLQueryHolderTask>(filled());
        auto abandoned = task->GetFuture();
        run(*task);
        task.reset();
        assert(DerivedHolder::alive == 1);
    }
    noObjects(); // Completed future discarded without get().
    {
        SQLQueryHolderTask first(filled()), second(filled());
        auto future = first.GetFuture();
        future = second.GetFuture(); // Legacy bot callback overwritten by a newer login.
        run(first);
        run(second);
        std::unique_ptr<SQLQueryHolder> received(future.get());
        assert(received);
    }
    noObjects();
}
void successfulAndEarlyExit() {
    QueryResult keepRaw;
    {
        SQLQueryHolderTask task(filled());
        auto future = task.GetFuture();
        run(task);
        std::unique_ptr<SQLQueryHolder> holder(future.get());
        keepRaw = holder->GetResult(0);
        // A failed character load can leave the prepared result unread.
    }
    assert(ResultSet::alive == 1 && PreparedResultSet::alive == 0);
    assert(keepRaw->advances == 1 && keepRaw->payload.at(63) == 42);
    keepRaw.reset();
    noObjects();
    {
        SQLQueryHolderTask task(filled());
        auto future = task.GetFuture();
        run(task);
        std::unique_ptr<SQLQueryHolder> holder(future.get());
        auto raw = holder->GetResult(0);
        auto prepared = holder->GetPreparedResult(1);
        assert(raw && prepared);
    }
    noObjects();
}
int main() {
    unreadAndTakenResults();
    cancelledOrAbandoned();
    successfulAndEarlyExit();
    for (int i = 0; i < 1000; ++i) {
        cancelledOrAbandoned();
        successfulAndEarlyExit();
    }
    std::cout << "PASS production query holders: unread/taken/empty results, exactly-once transfer, queued cancellation, abandoned/overwritten futures, derived cleanup and 1000 lifecycle cycles\n";
}
'''

LEGACY_FIXTURES = r'''
#include <cassert>
#include <iostream>
#include <map>
#include <memory>
#include <string>
using ObjectGuid = unsigned;
struct WorldSocket {};
enum { SEC_PLAYER, LOCALE_zhCN, AT_AUTH_FLAG_NONE, LOG_FILTER_SERVER_LOADING };
#define TC_LOG_INFO(...) ((void)0)
struct LoginQueryHolder {
    static int alive;
    ObjectGuid guid;
    explicit LoginQueryHolder(ObjectGuid value) : guid(value) { ++alive; }
    ~LoginQueryHolder() { --alive; }
    unsigned GetAccountId() const { return 7; }
    ObjectGuid GetGuid() const { return guid; }
};
int LoginQueryHolder::alive = 0;
struct Player { bool m_bot = false; unsigned m_plguid = 99; };
struct WorldSession {
    static int alive;
    static bool loadSucceeds;
    static WorldSession* last;
    Player* player = nullptr;
    template <class... Args> explicit WorldSession(Args&&...) { ++alive; last = this; }
    ~WorldSession() { delete player; --alive; last = nullptr; }
    void SetAddress(char const*) {}
    void Setexpansion(unsigned) {}
    // Fixture for the callee's owning contract, on both failed and successful loads.
    void HandleBotPlayerLogin(LoginQueryHolder* raw) {
        std::unique_ptr<LoginQueryHolder> owner(raw);
        if (loadSucceeds) player = new Player;
    }
    Player* GetPlayer() { return player; }
};
int WorldSession::alive = 0;
bool WorldSession::loadSucceeds = false;
WorldSession* WorldSession::last = nullptr;
struct MyBot {
    std::map<ObjectGuid, Player*> m_playerBots;
    void HandlePlayerBotLogin(LoginQueryHolder*);
};
'''

LEGACY_TEST = r'''
void empty() { assert(LoginQueryHolder::alive == 0 && WorldSession::alive == 0); }
int main() {
    MyBot bot;
    bot.HandlePlayerBotLogin(nullptr);
    empty();
    bot.HandlePlayerBotLogin(new LoginQueryHolder(0)); // Invalid GUID, before handoff.
    empty();
    for (int i = 0; i < 1000; ++i) {
        WorldSession::loadSucceeds = false;
        bot.HandlePlayerBotLogin(new LoginQueryHolder(1)); // Callee consumes even on failure.
        empty();
        assert(bot.m_playerBots.empty());
        WorldSession::loadSucceeds = true;
        bot.HandlePlayerBotLogin(new LoginQueryHolder(1));
        assert(LoginQueryHolder::alive == 0 && WorldSession::alive == 1);
        auto* player = bot.m_playerBots.at(1);
        assert(player->m_bot && player->m_plguid == 0);
        bot.m_playerBots.clear();
        delete WorldSession::last;
        empty();
    }
    std::cout << "PASS unchanged legacy bot caller: null/invalid GUID, failed and successful callee handoffs, 1000 cycles\n";
}
'''


def block(source, signature):
    start = source.index(signature)
    opening = source.index('{', start)
    depth, end = 1, opening + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


def verify_consumers(root):
    character = (root / 'src/server/game/Handlers/CharacterHandler.cpp').read_text(encoding='latin-1')
    for signature in ('void WorldSession::HandlePlayerLogin(', 'void WorldSession::HandleBotPlayerLogin('):
        body = block(character, signature)
        assert 'std::unique_ptr<LoginQueryHolder> holderOwner(holder);' in body
        assert 'delete holder;' not in body
    session = (root / 'src/server/game/Server/WorldSession.cpp').read_text(encoding='latin-1')
    assert '_charLoginCallback.get().release()' in session
    assert 'InitializeSessionCallback(realmHolder.get(), accountHolder.get())' in session
    callback = block(session, 'void WorldSession::InitializeSessionCallback(')
    assert 'delete holder;' not in callback and 'delete realmHolder;' not in callback
    bot = (root / 'src/server/scripts/Custom/_Bot.cpp').read_text(encoding='latin-1')
    body = block(bot, 'void MyBot::HandlePlayerBotLogin(')
    assert 'std::unique_ptr<LoginQueryHolder> holderOwner(holder);' in body
    assert 'HandleBotPlayerLogin(holderOwner.release())' in body
    assert 'delete holder;' not in body and '_charBotLoginCallback.get().release()' in bot


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source-root', type=Path, default=ROOT)
    cli.add_argument('--sanitizers', action='store_true')
    cli.add_argument('--core-only', action='store_true', help='Run the lifecycle test on the unmodified baseline.')
    cli.add_argument('--legacy-only', action='store_true', help='Run only the extracted legacy caller, including against the baseline.')
    args = cli.parse_args()
    directory = args.source_root / 'src/common/Database'
    with tempfile.TemporaryDirectory(prefix='felsoria-query-holder-') as tmp:
        tmp = Path(tmp)
        for name in ('QueryHolder.cpp', 'QueryHolder.h', 'DatabaseEnvFwd.h', 'SQLOperation.h'):
            shutil.copyfile(directory / name, tmp / name)
        completion = directory / 'DatabaseTaskCompletion.h'
        if completion.exists():
            shutil.copyfile(completion, tmp / completion.name)
        (tmp / 'mysql.h').write_text('#pragma once\nstruct MYSQL_BIND { unsigned char* is_null; };\n')
        for name, content in {'QueryResult.h': RESULT, 'PreparedStatement.h': STATEMENT,
                              'MySQLConnection.h': CONNECTION, 'Log.h': '#pragma once\n#define TC_LOG_ERROR(...) ((void)0)\n',
                              'test.cpp': TEST}.items():
            (tmp / name).write_text(content)
        executable = tmp / 'ownership'
        command = ['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-pthread']
        if args.sanitizers:
            command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        command += ['-I', str(tmp), str(tmp / 'QueryHolder.cpp'), str(tmp / 'test.cpp'), '-o', str(executable)]
        subprocess.run(command, check=True)
        env = os.environ.copy()
        env.setdefault('ASAN_OPTIONS', 'detect_leaks=1:halt_on_error=1')
        if not args.legacy_only:
            subprocess.run([str(executable)], env=env, check=True, timeout=30)
        if not args.core_only:
            bot = (args.source_root / 'src/server/scripts/Custom/_Bot.cpp').read_text(encoding='latin-1')
            source = block(bot, 'void MyBot::HandlePlayerBotLogin(')
            (tmp / 'legacy.cpp').write_text(LEGACY_FIXTURES + source + LEGACY_TEST)
            legacy = tmp / 'legacy'
            legacy_command = command[:command.index('-I')] + [str(tmp / 'legacy.cpp'), '-o', str(legacy)]
            subprocess.run(legacy_command, check=True)
            subprocess.run([str(legacy)], env=env, check=True, timeout=30)
    if not args.core_only and not args.legacy_only:
        verify_consumers(args.source_root)
        print('PASS all WorldSession/legacy bot holder handoffs use the matching ownership contract')


if __name__ == '__main__':
    main()
