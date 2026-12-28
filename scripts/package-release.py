"""Assemble the clean application payload for the embedded Windows installer."""

import argparse
import hashlib
import importlib.metadata
import shutil
import sys
import zipfile
from pathlib import Path

VLC_VERSION = "3.0.24"
VLC_ARCHIVE_SHA256 = "fcf30850371ad10c9373cc4f0f4501e7dee49e3e9ae9f20c72fb2661a1ca6323"
APP_DEPENDENCIES = ("PyQt6", "PyQt6-Qt6", "PyQt6-sip", "python-vlc", "mutagen", "Pillow", "PyInstaller")
FORBIDDEN_SUFFIXES = {".db", ".sqlite", ".sqlite3", ".log", ".wav", ".mp3", ".flac", ".m4a"}
FORBIDDEN_NAMES = {"settings.json", "playback-queue.json", "music_profile.json", ".env"}


def append_vlc(vlc_archive, app):
    with vlc_archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != VLC_ARCHIVE_SHA256:
            raise RuntimeError("The VideoLAN archive does not match the pinned SHA-256.")
    wanted = {"libvlc.dll", "libvlccore.dll", "COPYING.txt", "AUTHORS.txt", "THANKS.txt"}
    vlc = app / "vlc"
    with zipfile.ZipFile(vlc_archive) as source:
        for member in source.infolist():
            path = Path(member.filename)
            if member.is_dir() or len(path.parts) < 2:
                continue
            relative = Path(*path.parts[1:])
            if str(relative) not in wanted and relative.parts[0] != "plugins":
                continue
            target = vlc / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            with source.open(member) as original, target.open("wb") as copy:
                shutil.copyfileobj(original, copy)
    if not (vlc / "libvlc.dll").is_file() or not (vlc / "plugins" / "access").is_dir():
        raise RuntimeError("The embedded VideoLAN runtime is incomplete.")


def append_notices(app, dotnet):
    repo = Path(__file__).resolve().parents[1]
    shutil.copyfile(repo / "docs" / "THIRD-PARTY-NOTICES.txt", app / "THIRD-PARTY-NOTICES.txt")
    licenses = app / "licenses"
    licenses.mkdir()
    shutil.copyfile(repo / "LICENSE", licenses / "MusicLocal-MIT.txt")
    versions = []
    for package in APP_DEPENDENCIES:
        distribution = importlib.metadata.distribution(package)
        versions.append(f"{package} {distribution.version}")
        files = [source for source in distribution.files or ()
                 if any(part.endswith(".dist-info") for part in source.parts)
                 and source.name.casefold().startswith(("license", "copying", "notice"))]
        if not files:
            raise RuntimeError(f"No notice text found for {package}")
        dest = licenses / package
        dest.mkdir()
        for index, source in enumerate(files):
            shutil.copyfile(distribution.locate_file(source), dest / f"{index + 1}-{source.name}")
    shutil.copyfile(Path(sys.base_prefix) / "LICENSE.txt", licenses / "Python-LICENSE.txt")
    for name in ("LICENSE.txt", "ThirdPartyNotices.txt"):
        shutil.copyfile(dotnet / name, licenses / f"dotnet-{name}")
    (app / "BUILD_INFO.txt").write_text(
        "Music Local 2.4.0\nPlatform: Windows x64\nApplication: YandexMusicLocal.exe\n"
        f"Python: {sys.version.split()[0]}\nVideoLAN: {VLC_VERSION}\n" + "\n".join(versions) + "\n",
        encoding="utf-8",
    )


def write_package(app, destination):
    files = sorted(path for path in app.rglob("*") if path.is_file())
    for file in files:
        if file.suffix.casefold() in FORBIDDEN_SUFFIXES or file.name.casefold() in FORBIDDEN_NAMES:
            raise RuntimeError(f"Unexpected data in the application payload: {file.relative_to(app)}")
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for file in files:
            archive.write(file, file.relative_to(app).as_posix())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("app", "vlc", "dotnet", "output"):
        parser.add_argument(f"--{option}", type=Path, required=True)
    args = parser.parse_args()
    append_vlc(args.vlc, args.app)
    append_notices(args.app, args.dotnet)
    write_package(args.app, args.output)


if __name__ == "__main__":
    main()
