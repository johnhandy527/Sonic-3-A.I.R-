// Exercises the app's lobby helpers and iOS networking without game assets.
#import <Foundation/Foundation.h>
#include "RetroLobby.h"
#include <arpa/inet.h>
#include <sys/socket.h>
#include <unistd.h>
#include <chrono>
#include <iostream>
#include <memory>
#include <thread>

static NSData* request(NSString* url, NSData* body = nil)
{
    NSMutableURLRequest* req = [NSMutableURLRequest requestWithURL:[NSURL URLWithString:url]];
    if (body) {
        req.HTTPMethod = @"POST";
        req.HTTPBody = body;
        [req setValue:@"application/x-www-form-urlencoded" forHTTPHeaderField:@"Content-Type"];
    }
    __block NSData* result = nil;
    dispatch_semaphore_t done = dispatch_semaphore_create(0);
    NSURLSessionDataTask* task = [NSURLSession.sharedSession dataTaskWithRequest:req completionHandler:^(NSData* data, NSURLResponse* response, NSError* error) {
        if (!error && [(NSHTTPURLResponse*)response statusCode] == 200) result = data;
        else if (error) std::cerr << "Local fixture request failed: " << error.localizedDescription.UTF8String << '\n';
        dispatch_semaphore_signal(done);
    }];
    [task resume];
    if (dispatch_semaphore_wait(done, dispatch_time(DISPATCH_TIME_NOW, 5 * NSEC_PER_SEC)) != 0) [task cancel];
    return result;
}

static Json::Value list(NSString* base)
{
    NSData* data = request([base stringByAppendingString:@"/list/"]);
    Json::Value root;
    if (!data) return root;
    Json::CharReaderBuilder builder;
    std::unique_ptr<Json::CharReader> reader(builder.newCharReader());
    std::string errors;
    const char* start = static_cast<const char*>(data.bytes);
    if (!reader->parse(start, start + data.length, &root, &errors)) return Json::Value();
    return root;
}

static bool announce(NSString* base, const std::string& name, uint16_t port, const std::string& target, bool competition)
{
    const std::string body = retro_lobby::announceBody(name, port, target, competition);
    NSData* bytes = [NSData dataWithBytes:body.data() length:body.size()];
    NSData* result = request([base stringByAppendingString:@"/add"], bytes);
    if (!result) return false;
    return retro_lobby::acceptedResponse(200, "lobby.libretro.com", std::string(static_cast<const char*>(result.bytes), result.length));
}

static int openSocket(uint16_t& port)
{
    int fd = socket(AF_INET, SOCK_DGRAM, 0);
    if (fd < 0) return -1;
    sockaddr_in address{};
    address.sin_family = AF_INET;
    address.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (bind(fd, (sockaddr*)&address, sizeof(address)) != 0) { close(fd); return -1; }
    socklen_t size = sizeof(address);
    if (getsockname(fd, (sockaddr*)&address, &size) != 0) { close(fd); return -1; }
    port = ntohs(address.sin_port);
    timeval timeout{0, 200000};
    setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout));
    return fd;
}

static void sendProbe(int fd, uint16_t port)
{
    const uint8_t packet[] = {'S','3','Q',1,6};
    sockaddr_in address{};
    address.sin_family = AF_INET;
    address.sin_addr.s_addr = htonl(INADDR_LOOPBACK); // The fixture maps its synthetic public IP to loopback.
    address.sin_port = htons(port);
    sendto(fd, packet, sizeof(packet), 0, (sockaddr*)&address, sizeof(address));
}

int main(int argc, char** argv)
{
    @autoreleasepool {
        if (argc != 4) return 2;
        NSString* base = [NSString stringWithUTF8String:argv[1]];
        const bool competition = std::string(argv[2]) == "competition";
        const std::string name = argv[3];
        const std::string prefix = name.substr(0, name.rfind('-') + 1);
        uint16_t port = 0;
        int fd = openSocket(port);
        if (fd < 0 || !announce(base, name, port, {}, competition)) return 3;
        auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(90);
        bool guest = false;
        uint16_t peerPort = 0;
        bool received = false;
        while (std::chrono::steady_clock::now() < deadline) {
            const auto rooms = list(base);
            if (!rooms.isArray()) { close(fd); return 4; }
            if (!guest) {
                auto incoming = retro_lobby::findRooms(rooms, name, name, competition);
                if (!incoming.empty()) peerPort = incoming.front().port;
                else {
                    auto match = retro_lobby::selectMatch(rooms, name, prefix, competition);
                    if (match) {
                        close(fd);
                        fd = openSocket(port);
                        if (fd < 0 || !announce(base, name + "G", port, match->username, competition)) return 5;
                        peerPort = match->port;
                        guest = true;
                    }
                }
            }
            if (peerPort) {
                sendProbe(fd, peerPort);
                uint8_t buffer[32]; sockaddr_in sender{}; socklen_t length=sizeof(sender);
                const ssize_t size = recvfrom(fd, buffer, sizeof(buffer), 0, (sockaddr*)&sender, &length);
                if (size == 5 && memcmp(buffer, "S3Q\1\6", 5) == 0 && ntohs(sender.sin_port) == peerPort) {
                    received = true;
                    // Respond several times so each process observes a packet before exiting.
                    for (int i=0; i<5; ++i) { sendProbe(fd, peerPort); std::this_thread::sleep_for(std::chrono::milliseconds(30)); }
                    break;
                }
            }
            std::this_thread::sleep_for(std::chrono::milliseconds(100));
        }
        close(fd);
        if (!received) return 6;
        std::cout << (competition ? "competition" : "coop") << ' ' << (guest ? "guest" : "host") << " UDP round trip observed\n";
        return 0;
    }
}
