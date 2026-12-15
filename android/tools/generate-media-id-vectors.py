"""Reproduce the shared deterministic fixtures using the Windows identity function."""

import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))

from musiclocal.identity import file_media_id


def fixture(size):
    return bytes(((index * 73) ^ (index >> 4) ^ (index >> 13)) & 255 for index in range(size))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        audio = Path(directory) / "fixture.bin"
        for size in (0, 1, 32767, 32768, 98303, 98304, 98305, 98306, 500003):
            audio.write_bytes(fixture(size))
            print(f"{size}\t{file_media_id(audio, size)}")
