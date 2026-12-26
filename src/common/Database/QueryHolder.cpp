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

#include "MySQLConnection.h"
#include "QueryHolder.h"
#include "PreparedStatement.h"
#include "Log.h"
#include <utility>

bool SQLQueryHolder::SetQuery(size_t index, const char *sql)
{
    if (m_queries.size() <= index)
    {
        TC_LOG_ERROR(LOG_FILTER_SQL, "Query index (%u) out of range (size: %u) for query: %s", uint32(index), static_cast<uint32>(m_queries.size()), sql);
        return false;
    }

    /// not executed yet, just stored (it's not called a holder for nothing)
    SQLElementData element;
    element.type = SQL_ELEMENT_RAW;
    element.element.query = strdup(sql);

    SQLResultSetUnion result;
    result.qresult = NULL;

    m_queries[index] = SQLResultPair(element, result);
    return true;
}

bool SQLQueryHolder::SetPreparedQuery(size_t index, PreparedStatement* stmt)
{
    if (m_queries.size() <= index)
    {
        TC_LOG_ERROR(LOG_FILTER_SQL, "Query index (%u) out of range (size: %u) for prepared statement", index, static_cast<uint32>(m_queries.size()));
        return false;
    }

    /// not executed yet, just stored (it's not called a holder for nothing)
    SQLElementData element;
    element.type = SQL_ELEMENT_PREPARED;
    element.element.stmt = stmt;

    SQLResultSetUnion result;
    result.presult = NULL;

    m_queries[index] = SQLResultPair(element, result);
    return true;
}

QueryResult SQLQueryHolder::GetResult(size_t index)
{
    // Transfer this slot's result exactly once; the holder keeps unread results.
    if (index < m_queries.size())
    {
        std::unique_ptr<ResultSet> result(m_queries[index].second.qresult);
        m_queries[index].second.qresult = nullptr;
        if (!result || !result->GetRowCount())
            return QueryResult(NULL);

        result->NextRow();
        return QueryResult(std::move(result));
    }
    else
        return QueryResult(NULL);
}

PreparedQueryResult SQLQueryHolder::GetPreparedResult(size_t index)
{
    // Transfer this slot's result exactly once; the holder keeps unread results.
    if (index < m_queries.size())
    {
        std::unique_ptr<PreparedResultSet> result(m_queries[index].second.presult);
        m_queries[index].second.presult = nullptr;
        if (!result || !result->GetRowCount())
            return PreparedQueryResult(NULL);

        return PreparedQueryResult(std::move(result));
    }
    else
        return PreparedQueryResult(NULL);
}

void SQLQueryHolder::SetResult(size_t index, ResultSet* result)
{
    if (result && !result->GetRowCount())
    {
        delete result;
        result = NULL;
    }
    /// store the result in the holder
    if (index < m_queries.size())
        m_queries[index].second.qresult = result;
    else
        delete result;
}

void SQLQueryHolder::SetPreparedResult(size_t index, PreparedResultSet* result)
{
    if (result && !result->GetRowCount())
    {
        delete result;
        result = NULL;
    }
    /// store the result in the holder
    if (index < m_queries.size())
        m_queries[index].second.presult = result;
    else
        delete result;
}

SQLQueryHolder::~SQLQueryHolder()
{
    for (size_t i = 0; i < m_queries.size(); i++)
    {
        // Taken results have null slots; release only results still owned here.
        if (SQLElementData* data = &m_queries[i].first)
        {
            switch (data->type)
            {
            case SQL_ELEMENT_RAW:
                delete m_queries[i].second.qresult;
                free((void*)(const_cast<char*>(data->element.query)));
                break;
            case SQL_ELEMENT_PREPARED:
                delete m_queries[i].second.presult;
                delete data->element.stmt;
                break;
            }
        }
    }
}

void SQLQueryHolder::SetSize(size_t size)
{
    /// to optimize push_back, reserve the number of queries about to be executed
    m_queries.resize(size);
}

SQLQueryHolderTask::SQLQueryHolderTask(SQLQueryHolder* holder) : m_holder(holder)
{
}

SQLQueryHolderTask::~SQLQueryHolderTask() = default;

bool SQLQueryHolderTask::Execute()
{
    if (!m_holder)
        return false;

    /// we can do this, we are friends
    std::vector<SQLQueryHolder::SQLResultPair> &queries = m_holder->m_queries;

    for (size_t i = 0; i < queries.size(); i++)
    {
        /// execute all queries in the holder and pass the results
        if (SQLElementData* data = &queries[i].first)
        {
            switch (data->type)
            {
            case SQL_ELEMENT_RAW:
            {
                char const* sql = data->element.query;
                if (sql)
                    m_holder->SetResult(i, m_conn->Query(sql));
                break;
            }
            case SQL_ELEMENT_PREPARED:
            {
                PreparedStatement* stmt = data->element.stmt;
                if (stmt)
                    m_holder->SetPreparedResult(i, m_conn->Query(stmt));
                break;
            }
            }
        }
    }

    m_result.set_value(std::move(m_holder));
    return true;
}

QueryResultHolderFuture SQLQueryHolderTask::GetFuture()
{
    return m_result.get_future();
}
