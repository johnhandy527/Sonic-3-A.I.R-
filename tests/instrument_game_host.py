# Test-only: apply to a disposable, already-patched upstream source tree.
import sys
from pathlib import Path
if len(sys.argv) != 2:
    raise SystemExit('usage: python3 tests/instrument_game_host.py <prepared-upstream-source>')
root=Path(sys.argv[1]) / 'Oxygen/sonic3air/source/sonic3air'
def change(path,old,new):
    data=path.read_bytes()
    old=old.replace('\n','\r\n').encode();new=new.replace('\n','\r\n').encode()
    assert data.count(old)==1, path
    path.write_bytes(data.replace(old,new))
change(root/'menu/MainMenu.cpp','#include "sonic3air/pch.h"','#include "sonic3air/pch.h"\n#include <cstdlib>\n#include <cstdio>\n#include "oxygen/network/netplay/NetplayManager.h"')
change(root/'menu/MainMenu.cpp','''	if (mState == State::SHOW)
	{
#ifdef PLATFORM_IOS''','''	if (mState == State::SHOW)
	{
#ifndef PLATFORM_IOS
		static bool started = false;
		if (!started && std::getenv("S3_INET_HOST"))
		{
			started = true;
			const bool opened = NetplayManager::instance().openRetroCoop(nullptr, 0, NetplayManager::DirectMode::COOP);
			std::fprintf(stderr, "TEST_HOST_OPEN %d\\n", opened);
		}
#endif
#ifdef PLATFORM_IOS''')
change(root/'EngineDelegate.cpp','#include <lemon/program/Program.h>','#include <cstdlib>\n#include <cstdio>\n#include <lemon/program/Program.h>')
change(root/'EngineDelegate.cpp','''	mGame.update(timeElapsed);
}''','''	mGame.update(timeElapsed);
	if (std::getenv("S3_INET_HOST"))
	{
		auto& netplay = NetplayManager::instance();
		const uint16 port = netplay.getRetroExternalPort();
		if (port)
		{
			if (FILE* output = std::fopen("/tmp/sonic-inet-game/host-port", "w"))
			{
				std::fprintf(output, "%u", static_cast<unsigned>(port));
				std::fclose(output);
			}
			if (FILE* peer = std::fopen("/tmp/sonic-inet-game/peer-endpoint", "r"))
			{
				char ip[64] = {};
				unsigned peerPort = 0;
				if (std::fscanf(peer, "%63s %u", ip, &peerPort) == 2 && peerPort > 0 && peerPort < 65536)
					netplay.punchRetroPeer(SocketAddress(ip, (uint16)peerPort));
				std::fclose(peer);
			}
		}
	}
}''')
change(root/'EngineDelegate.cpp','''	mGame.onPostUpdateFrame();
}''','''	mGame.onPostUpdateFrame();
	if (std::getenv("S3_INET_HOST") && NetplayManager::instance().isDirectCoop())
	{
		auto& sim = Application::instance().getSimulation();
		auto& emu = sim.getEmulatorInterface();
		std::fprintf(stderr, "TEST_FRAME %u %u %u %u %u\\n", sim.getFrameNumber(),
			emu.readMemory8(0xfffff600), emu.readMemory8(0xfffff606),
			emu.readMemory16(0xffffb05a), emu.readMemory16(0xffffb05e));
	}
}''')
change(root/'EngineDelegate.cpp','''void EngineDelegate::onStartNetplayGame(bool isHost)
{''','''void EngineDelegate::onStartNetplayGame(bool isHost)
{
	if (std::getenv("S3_INET_HOST"))
		std::fprintf(stderr, "TEST_GAME_STARTED\\n");''')
