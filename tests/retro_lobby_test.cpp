#include "RetroLobby.h"
#include <cassert>
#include <memory>
#include <iostream>
#include <iterator>

static Json::Value parse(const std::string& text)
{
    Json::Value root;
    Json::CharReaderBuilder builder;
    std::unique_ptr<Json::CharReader> reader(builder.newCharReader());
    std::string errors;
    assert(reader->parse(text.data(), text.data() + text.size(), &root, &errors));
    return root;
}

int main(int argc, char** argv)
{
    if (argc == 2 && std::string(argv[1]) == "--body")
    {
        std::cout << retro_lobby::announceBody("AIRiOS-12345678", 28840);
        return 0;
    }
    if (argc == 2 && std::string(argv[1]) == "--request-body")
    {
        std::cout << retro_lobby::announceBody("AIRiOS-87654321", 50000, "AIRiOS-12345678");
        return 0;
    }
    if (argc == 2 && std::string(argv[1]) == "--find-requests")
    {
        const std::string input((std::istreambuf_iterator<char>(std::cin)), std::istreambuf_iterator<char>());
        const auto found = retro_lobby::findRooms(parse(input), "AIRiOS-12345678", "AIRiOS-12345678");
        return found.size() == 1 && found[0].address == "203.0.113.9" && found[0].port == 50000 ? 0 : 1;
    }
    if (argc == 2 && std::string(argv[1]) == "--find")
    {
        const std::string input((std::istreambuf_iterator<char>(std::cin)), std::istreambuf_iterator<char>());
        const auto found = retro_lobby::findRooms(parse(input), "");
        return found.size() == 1 && found[0].address == "203.0.113.9" ? 0 : 1;
    }
    if (argc == 2 && std::string(argv[1]) == "--response")
    {
        const std::string input((std::istreambuf_iterator<char>(std::cin)), std::istreambuf_iterator<char>());
        return retro_lobby::acceptedResponse(200, "lobby.libretro.com", input) ? 0 : 1;
    }
    const std::string body = retro_lobby::announceBody("AIRiOS-12345678", 28840);
    assert(body.find("username=AIRiOS-12345678&") == 0);
    assert(body.find("port=28840&") != std::string::npos);
    assert(body.find("frontend=Sonic3AIR%20iOS%20only&") != std::string::npos);
    assert(body.find("player_count=1&") != std::string::npos);
    assert(retro_lobby::announceBody("bad&port=1", 28840).empty());
    assert(retro_lobby::acceptedResponse(200, "lobby.libretro.com", "status=OK\nid=123\n"));
    assert(!retro_lobby::acceptedResponse(200, "example.com", "status=OK\n"));
    assert(!retro_lobby::acceptedResponse(500, "lobby.libretro.com", "status=OK\n"));
    assert(!retro_lobby::acceptedResponse(200, "lobby.libretro.com", "status=ERROR\n"));
    assert(!retro_lobby::acceptedResponse(200, "lobby.libretro.com", std::string(65536, 'x')));
    const std::string valid = R"({"fields":{"username":"AIRiOS-12345678","core_name":"Sonic3AIR-iOS-UDP","core_version":"26.08.15.0-ios2","frontend":"Sonic3AIR iOS only","game_name":"Sonic3AIR-iOS-only","game_crc":"00000000","subsystem_name":"","host_method":0,"has_password":false,"port":28840,"ip":"203.0.113.9","player_count":1,"connectable":false}})";
    assert(retro_lobby::findRooms(parse("[" + valid + "]"), "").size() == 1);
    assert(retro_lobby::announceBody("AIRiOS-12345678", 0).empty());
    assert(retro_lobby::announceBody("AIRiOS-12345678", 50000, "bad&name").empty());
    const std::string requestBody = retro_lobby::announceBody("AIRiOS-87654321", 50000, "AIRiOS-12345678");
    assert(requestBody.find("game_name=Sonic3AIR-iOS-request") != std::string::npos);
    assert(requestBody.find("port=50000&") != std::string::npos);
    assert(requestBody.find("subsystem_name=AIRiOS-12345678") != std::string::npos);
    Json::Value requestRoot = parse("[" + valid + "]");
    requestRoot[0]["fields"]["username"] = "AIRiOS-87654321";
    requestRoot[0]["fields"]["game_name"] = "Sonic3AIR-iOS-request";
    requestRoot[0]["fields"]["subsystem_name"] = "AIRiOS-12345678";
    requestRoot[0]["fields"]["port"] = 50000;
    assert(retro_lobby::findRooms(requestRoot, "").empty());
    auto requests = retro_lobby::findRooms(requestRoot, "AIRiOS-12345678", "AIRiOS-12345678");
    assert(requests.size() == 1 && requests[0].port == 50000);
    assert(retro_lobby::findRooms(requestRoot, "", "AIRiOS-OTHER").empty());

    Json::Value roomsByMode = parse("[" + valid + "]");
    Json::Value competitionRoom = roomsByMode[0];
    competitionRoom["fields"]["game_name"] = "Sonic3AIR-iOS-competition";
    competitionRoom["fields"]["username"] = "Racer";
    roomsByMode.append(competitionRoom);
    const auto coopHosts = retro_lobby::findRooms(roomsByMode, "");
    const auto competitionHosts = retro_lobby::findRooms(roomsByMode, "", {}, true);
    assert(coopHosts.size() == 1 && coopHosts[0].username == "AIRiOS-12345678");
    assert(competitionHosts.size() == 1 && competitionHosts[0].username == "Racer");
    assert(retro_lobby::announceBody("Racer", 28840, {}, true).find("&game_name=Sonic3AIR-iOS-competition&") != std::string::npos);

    Json::Value competitionRequest = requestRoot[0];
    competitionRequest["fields"]["game_name"] = "Sonic3AIR-iOS-competition-request";
    competitionRequest["fields"]["username"] = "Challenger";
    requestRoot.append(competitionRequest);
    const auto coopRequests = retro_lobby::findRooms(requestRoot, "", "AIRiOS-12345678");
    const auto competitionRequests = retro_lobby::findRooms(requestRoot, "", "AIRiOS-12345678", true);
    assert(coopRequests.size() == 1 && coopRequests[0].username == "AIRiOS-87654321");
    assert(competitionRequests.size() == 1 && competitionRequests[0].username == "Challenger");
    assert(retro_lobby::findRooms(requestRoot, "", "Racer", true).empty());
    assert(retro_lobby::announceBody("Challenger", 50000, "AIRiOS-12345678", true)
        .find("&game_name=Sonic3AIR-iOS-competition-request&") != std::string::npos);

    // A waiting pair gets opposite roles regardless of the lobby's ordering.
    for (const bool competition : {false, true})
    {
        const std::string first = "AIRiOS-Q-11111111-11111111";
        const std::string second = "AIRiOS-Q-22222222-22222222";
        const std::string third = "AIRiOS-Q-33333333-33333333";
        const std::string fourth = "AIRiOS-Q-44444444-44444444";
        Json::Value waiting(Json::arrayValue);
        const auto add = [&](const std::string& name, const std::string& target = {}, bool otherMode = false) {
            Json::Value room = roomsByMode[0];
            auto& fields = room["fields"];
            fields["username"] = name;
            fields["subsystem_name"] = target;
            fields["game_name"] = retro_lobby::gameName(competition != otherMode, !target.empty());
            waiting.append(room);
        };
        assert(!retro_lobby::selectMatch(waiting, second, "AIRiOS-Q-22222222-", competition));
        add(third);
        add(second);
        add(fourth);
        add(first);
        add(first); // Duplicate list entries do not shift pair assignments.
        add("AIRiOS-Q-22222222-00000000"); // Stale self advertisement.
        // Drop the stale entry for clients from the other three devices.
        assert(retro_lobby::selectMatch(waiting, second, "AIRiOS-Q-22222222-", competition)->username == first);
        assert(waiting.removeIndex(5, nullptr));
        assert(!retro_lobby::selectMatch(waiting, first, "AIRiOS-Q-11111111-", competition));
        assert(!retro_lobby::selectMatch(waiting, third, "AIRiOS-Q-33333333-", competition));
        assert(retro_lobby::selectMatch(waiting, fourth, "AIRiOS-Q-44444444-", competition)->username == third);
        add("Other-mode-host", {}, true);
        assert(!retro_lobby::selectMatch(waiting, first, "AIRiOS-Q-11111111-", competition));
        add("Manual-host");
        assert(retro_lobby::selectMatch(waiting, first, "AIRiOS-Q-11111111-", competition)->username == "Manual-host");
        add("Incoming-player", first);
        assert(!retro_lobby::selectMatch(waiting, first, "AIRiOS-Q-11111111-", competition));
        add("Pending-manual-guest", "Manual-host");
        assert(!retro_lobby::selectMatch(waiting, second, "AIRiOS-Q-22222222-", competition));
    }

    assert(retro_lobby::findRooms(parse("[" + valid + "]"), "AIRiOS-12345678").empty());
    assert(retro_lobby::findRooms(parse("{}"), "").empty());
    assert(retro_lobby::findRooms(parse("[1,null,{}, {\"fields\":[]} ]"), "").empty());
    for (const auto& change : std::vector<std::pair<std::string, std::string>>{
        {"Sonic3AIR-iOS-UDP", "RetroArch"}, {"26.08.15.0-ios2", "26.08.15.0-ios1"},
        {"Sonic3AIR iOS only", "RetroArch"}, {"Sonic3AIR-iOS-only", "Other"}, {"00000000", "ffffffff"}, {"\"host_method\":0", "\"host_method\":3"}, {"\"has_password\":false", "\"has_password\":true"}, {"28840", "65536"},
        {"203.0.113.9", "127.0.0.1"}, {"203.0.113.9", "224.0.0.1"},
        {"203.0.113.9", "1.2.3.4.invalid"}, {"203.0.113.9", "10.1.2.3"}, {"203.0.113.9", "192.168.1.2"}, {"203.0.113.9", "172.16.0.1"}, {"203.0.113.9", "169.254.1.1"}, {"203.0.113.9", "100.64.0.1"}, {"AIRiOS-12345678", "bad\\nname"},
        {"\"player_count\":1", "\"player_count\":2"}})
    {
        std::string invalid = valid;
        invalid.replace(invalid.find(change.first), change.first.size(), change.second);
        assert(retro_lobby::findRooms(parse("[" + invalid + "]"), "").empty());
    }
    std::string many = "[";
    for (int i = 0; i < 30; ++i) { if (i) many += ','; many += valid; }
    many += ']';
    assert(retro_lobby::findRooms(parse(many), "").size() == 20);
}
