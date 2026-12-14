#!/usr/bin/env python3
"""Stage iOS resources from the pinned Sonic 3 A.I.R. source tree."""

import argparse
import re
import shutil
import struct
from pathlib import Path


def write_package(output: Path, root: Path, files, build: int) -> None:
    """Write Oxygen FilePackage v3 (OPCK), using relative UTF-8 file names."""
    entries = sorted((file.relative_to(root).as_posix(), file) for file in files)
    if not entries:
        raise ValueError(f"No data for {output.name}")
    names = [(name.encode("utf-8"), file) for name, file in entries]
    header = struct.Struct("<4sIIII")
    entry = struct.Struct("<II")
    directory_size = sum(2 + len(name) + entry.size for name, _ in names)
    offset = header.size + directory_size
    with output.open("wb") as package:
        package.write(header.pack(b"OPCK", 3, build, directory_size, len(names)))
        for name, file in names:
            if len(name) > 1024:
                raise ValueError(f"File name too long for OPCK: {name!r}")
            size = file.stat().st_size
            package.write(struct.pack("<H", len(name)))
            package.write(name)
            package.write(entry.pack(offset, size))
            offset += size
        for _, file in names:
            with file.open("rb") as contents:
                shutil.copyfileobj(contents, package)


def files_in(directory: Path):
    return (file for file in directory.rglob("*") if file.is_file())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    oxygen = parser.parse_args().source / "Oxygen"
    game, engine = oxygen / "sonic3air", oxygen / "oxygenengine"
    data = game / "build/_xcode/data"
    version = (game / "source/sonic3air/version.inc").read_text()
    match = re.search(r"^#define BUILD_NUMBER\s+(0x[0-9a-fA-F]+)\s*$", version, re.MULTILINE)
    if not match:
        raise ValueError("Cannot read the upstream BUILD_NUMBER")
    build = int(match[1], 16)

    game_data = game / "data"
    write_package(data / "enginedata.bin", engine, files_in(engine / "data"), build)
    write_package(
        data / "gamedata.bin",
        game,
        (file for file in files_in(game_data)
         if file != game_data / "metadata.json" and not file.is_relative_to(game_data / "audio")),
        build,
    )
    write_package(data / "audiodata.bin", game, files_in(game_data / "audio/original"), build)
    shutil.copytree(game / "scripts", data / "scripts", dirs_exist_ok=True)
    if not (data / "scripts/main.lemon").is_file():
        raise ValueError("Cannot find the game script entry point")

    # Include staff replays separately from game data so players can override
    # them with recordings in their own app data folder.
    staff_ghosts = Path(__file__).resolve().parent.parent / "staff-ghosts"
    destination = data / "staff-ghosts"
    destination.mkdir(parents=True, exist_ok=True)
    for ghost in sorted(staff_ghosts.glob("*.s3rec")):
        shutil.copyfile(ghost, destination / ghost.name)


if __name__ == "__main__":
    main()
