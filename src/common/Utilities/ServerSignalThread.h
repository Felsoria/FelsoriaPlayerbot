/* Project Felsoria. Licensed under GPL version 2 or later. */
#ifndef SERVER_SIGNAL_THREAD_H
#define SERVER_SIGNAL_THREAD_H

#include <thread>

// The signal service must outlive this owner. It runs only signal callbacks.
template<class Service>
class ServerSignalThread
{
public:
    explicit ServerSignalThread(Service& service) : _service(service), _thread([this] { _service.run(); }) { }
    ~ServerSignalThread() { Stop(); }

    void Stop()
    {
        _service.stop();
        if (_thread.joinable())
            _thread.join();
    }

    ServerSignalThread(ServerSignalThread const&) = delete;
    ServerSignalThread& operator=(ServerSignalThread const&) = delete;

private:
    Service& _service;
    std::thread _thread;
};

#endif
