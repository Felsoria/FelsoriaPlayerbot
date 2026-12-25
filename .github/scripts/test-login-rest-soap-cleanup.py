#!/usr/bin/env python3
"""Check production REST context ownership against the bundled gSOAP runtime.

No listener or database is started. Allocation hooks count gSOAP-owned request
buffers without depending on LeakSanitizer or process RSS.
"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]

HOOK = r'''
#include <cstddef>
void* tracked_soap_malloc(std::size_t);
void tracked_soap_free(void*);
#define SOAP_MALLOC(context, size) tracked_soap_malloc(size)
#define SOAP_FREE(context, pointer) tracked_soap_free(pointer)
'''


def program(root):
    source = (root / 'src/server/bnetserver/REST/LoginRESTService.cpp').read_text(encoding='latin-1')
    start = source.index('std::shared_ptr<soap> soapClient')
    end = source.index('boost::asio::ip::address_v4 address', start)
    factory = source[start:end]
    return r'''
#include "soapH.h"
#include <cassert>
#include <cstdlib>
#include <iostream>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <unordered_set>

Namespace namespaces[] = {{nullptr, nullptr, nullptr, nullptr}};
static std::mutex allocationsLock;
static std::unordered_set<void*> allocations;
void* tracked_soap_malloc(std::size_t size) {
    void* memory = std::malloc(size);
    if (memory) {
        std::lock_guard<std::mutex> lock(allocationsLock);
        allocations.insert(memory);
    }
    return memory;
}
void tracked_soap_free(void* memory) {
    { std::lock_guard<std::mutex> lock(allocationsLock); allocations.erase(memory); }
    std::free(memory);
}
std::size_t outstanding() {
    std::lock_guard<std::mutex> lock(allocationsLock);
    return allocations.size();
}
struct TrackedObject {
    static int alive;
    TrackedObject() { ++alive; }
    ~TrackedObject() { --alive; }
};
int TrackedObject::alive = 0;
int deleteTracked(soap_clist* object) {
    delete static_cast<TrackedObject*>(object->ptr);
    return SOAP_OK;
}
std::shared_ptr<soap> makeClient(soap& soapServer) {
''' + factory + r'''
    return soapClient;
}
void fillRequest(soap* client) {
    assert(soap_malloc(client, 4096)); // Same managed pool used by soap_http_body.
    assert(soap_link(client, new TrackedObject, 0, -1, deleteTracked));
    assert(client->alist && client->clist);
}
int main() {
    {
        soap server(SOAP_C_UTFSTRING, SOAP_C_UTFSTRING);
        SSL_CTX* context = SSL_CTX_new(TLS_method());
        assert(context);
        server.ctx = context;
        auto const baseline = outstanding();
        for (int i = 0; i < 1000; ++i) {
            {
                auto client = makeClient(server);
                fillRequest(client.get());
                auto handler = client; // Shared request ownership in the worker.
                client.reset();
                assert(TrackedObject::alive == 1);
            }
            assert(TrackedObject::alive == 0);
            assert(outstanding() == baseline);
            assert(server.ctx == context);
            (void)SSL_CTX_get_options(context); // Borrowed TLS context remains usable.
        }
        try {
            auto client = makeClient(server);
            fillRequest(client.get());
            throw std::runtime_error("test request failure");
        } catch (std::runtime_error const&) { }
        assert(TrackedObject::alive == 0 && outstanding() == baseline);
        {
            auto client = makeClient(server); // Early exit before HTTP handling.
            assert(soap_malloc(client.get(), 128));
        }
        assert(outstanding() == baseline);
        server.ctx = nullptr;
        SSL_CTX_free(context);
        soap_destroy(&server);
        soap_end(&server);
    }
    assert(outstanding() == 0);
    std::cout << "PASS real gSOAP REST cleanup: 1000 shared request cycles, managed buffers, linked objects, early exit, unwind and borrowed TLS context\n";
}
'''


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source-root', type=Path, default=ROOT)
    cli.add_argument('--sanitizers', action='store_true')
    args = cli.parse_args()
    gsoap = args.source_root / 'dep/gsoap'
    with tempfile.TemporaryDirectory(prefix='felsoria-rest-soap-') as tmp:
        source, hook, executable = [Path(tmp) / name for name in ('cleanup.cpp', 'hook.h', 'cleanup')]
        source.write_text(program(args.source_root))
        hook.write_text(HOOK)
        command = ['g++', '-std=c++14', '-O1', '-g', '-pthread', '-DWITH_OPENSSL', '-Wno-deprecated-declarations']
        if args.sanitizers:
            command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        command += ['-include', str(hook), '-I', str(gsoap), str(source), str(gsoap / 'stdsoap2.cpp'),
                    str(gsoap / 'soapC.cpp'), '-lssl', '-lcrypto', '-o', str(executable)]
        subprocess.run(command, check=True)
        env = os.environ.copy()
        env.setdefault('ASAN_OPTIONS', 'detect_leaks=1:halt_on_error=1')
        subprocess.run([str(executable)], env=env, check=True, timeout=30)


if __name__ == '__main__':
    main()
