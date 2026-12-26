#!/usr/bin/env python3
"""Exercise the unchanged production address selector with synthetic endpoints.

Default: a small Boost address adapter, ASan/UBSan optional. --native-boost:
actual Boost/MSVC on Windows CI. No DNS, sockets, server or database is used.
"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]

PREFIX = r'''
#include <cassert>
#include <cstdint>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#if REST_NATIVE_BOOST
#define BOOST_ALL_NO_LIB
#define BOOST_ERROR_CODE_HEADER_ONLY
#include <boost/asio/ip/address.hpp>
#include <boost/asio/ip/tcp.hpp>
#else
namespace boost { namespace asio { namespace ip {
struct address_v4 {
    std::uint32_t value=0;
    unsigned long to_ulong() const { return value; }
    static address_v4 netmask(address_v4 a) {
        if ((a.value & 0x80000000u)==0) return {0xff000000u};
        if ((a.value & 0xc0000000u)==0x80000000u) return {0xffff0000u};
        if ((a.value & 0xe0000000u)==0xc0000000u) return {0xffffff00u};
        return {0xffffffffu};
    }
};
struct address {
    bool v4=true; address_v4 data; std::string text;
    static address from_string(std::string const& text) {
        address result;result.text=text;result.v4=text.find(':')==std::string::npos;
        if (result.v4) {
            std::istringstream input(text);unsigned part;char dot;
            for (int i=0;i<4;++i) {
                assert(input>>part && part<=255);
                result.data.value=(result.data.value<<8)|part;
                if(i!=3)assert(input>>dot && dot=='.');
            }
        }
        return result;
    }
    bool is_v4() const {return v4;}
    bool is_loopback() const {return v4 ? (data.value>>24)==127 : text=="::1";}
    address_v4 to_v4() const {if(!v4)throw std::runtime_error("not IPv4");return data;}
};
struct tcp { struct endpoint {
    boost::asio::ip::address value;unsigned short service;
    endpoint(boost::asio::ip::address a,unsigned short p):value(a),service(p){}
    boost::asio::ip::address address() const {return value;}
    unsigned short port() const {return service;}
}; };
}}}
#endif
struct LoginRESTService {
    boost::asio::ip::tcp::endpoint _localAddress,_externalAddress;
    LoginRESTService(char const* local,char const* external):
        _localAddress(boost::asio::ip::address::from_string(local),8081),
        _externalAddress(boost::asio::ip::address::from_string(external),9443){}
    boost::asio::ip::tcp::endpoint const& GetAddressForClient(boost::asio::ip::address const&) const;
};
'''

TEST = r'''
struct Case {char const* local;char const* client;bool useLocal;};
int main(int argc,char** argv) {
    bool baseline=argc>1 && std::string(argv[1])=="outside-only";
    if(baseline) {
        LoginRESTService service("192.168.10.10","203.0.113.10");
        auto const& selected=service.GetAddressForClient(boost::asio::ip::address::from_string("192.168.11.20"));
        assert(&selected==&service._externalAddress);
        return 0;
    }
    Case cases[]={
        {"192.168.10.10","127.0.0.1",true},
        {"192.168.10.10","127.255.1.2",true},
        {"192.168.10.10","::1",true},
        {"127.0.0.1","127.0.0.2",true},
        {"127.0.0.1","192.168.10.20",false},
        {"127.0.0.1","2001:db8::1",false},
        {"192.168.10.10","192.168.10.20",true},
        {"192.168.10.10","192.168.10.0",true},
        {"192.168.10.10","192.168.10.255",true},
        {"192.168.10.10","192.168.11.20",false},
        {"192.168.10.10","203.0.113.20",false},
        {"192.168.10.10","10.10.10.10",false},
        {"192.168.10.10","0.1.2.3",false},
        {"192.168.10.10","2001:db8::1",false},
        {"192.168.10.10","::ffff:192.168.10.20",false},
        {"10.1.2.3","10.255.1.2",true}, // Existing class A /8, not interface CIDR detection.
        {"10.1.2.3","11.1.2.3",false},
        {"172.16.1.2","172.16.254.10",true}, // Existing class B /16.
        {"172.16.1.2","172.17.1.2",false},
        {"172.16.1.2","192.168.1.2",false}
    };
    for (auto const& c:cases) {
        LoginRESTService service(c.local,"203.0.113.10");
        auto const& selected=service.GetAddressForClient(boost::asio::ip::address::from_string(c.client));
        assert(&selected==(c.useLocal?&service._localAddress:&service._externalAddress));
        assert(selected.port()==(c.useLocal?8081:9443));
    }
    std::cout << "PASS production REST selector: 20 endpoint/family/subnet cases; reference and port preserved\n";
}
'''


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source-root', type=Path, default=ROOT)
    cli.add_argument('--sanitizers', action='store_true')
    cli.add_argument('--native-boost', action='store_true')
    cli.add_argument('--boost-root', type=Path)
    cli.add_argument('--case', choices=['all', 'outside-only'], default='all')
    args = cli.parse_args()
    assert not (args.sanitizers and args.native_boost)
    source = (args.source_root / 'src/server/bnetserver/REST/LoginRESTService.cpp').read_text()
    signature = 'boost::asio::ip::tcp::endpoint const& LoginRESTService::GetAddressForClient('
    start = source.index(signature)
    brace = source.index('{', start)
    depth, end = 1, brace + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    with tempfile.TemporaryDirectory(prefix='felsoria-rest-address-') as name:
        tmp = Path(name)
        cpp = tmp / 'test.cpp'
        cpp.write_text(PREFIX + source[start:end] + TEST)
        if args.native_boost:
            assert args.boost_root and (args.boost_root / 'boost/asio/ip/address.hpp').is_file()
            binary = tmp / 'selector.exe'
            command = ['cl', '/nologo', '/std:c++14', '/EHsc', '/W3', '/DREST_NATIVE_BOOST=1',
                       '/D_WIN32_WINNT=0x0601', '/I' + str(args.boost_root), str(cpp),
                       '/Fe:' + str(binary), '/link', 'Ws2_32.lib', 'Mswsock.lib']
        else:
            binary = tmp / 'selector'
            command = ['g++', '-std=c++14', '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-DREST_NATIVE_BOOST=0']
            if args.sanitizers:
                command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
            command += [str(cpp), '-o', str(binary)]
        subprocess.run(command, cwd=tmp, check=True)
        env = os.environ.copy()
        env.setdefault('ASAN_OPTIONS', 'detect_leaks=1:halt_on_error=1')
        subprocess.run([str(binary), args.case], env=env, check=True, timeout=15)


if __name__ == '__main__':
    main()
