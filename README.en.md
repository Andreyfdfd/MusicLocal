<img src="assets/local_music_moon.png" width="72" alt="Music Local moon">

# Music Local 2.4.0

A Windows player for local music, with the Lunar Flow interface. [Русский](README.md)

![Music Local home screen with the moon and interactive wave](docs/lunar-flow/listening/player-wide.png)

- Browse, filter, sort and search your collection by track, artist, album and genre.
- Keep favorites and playlists, manage the playback queue, and review listening history and yearly recaps.
- Open the listening view for large artwork, audio details and local lyrics from embedded tags, LRC or TXT. Select a timed line to seek. [Listening view](docs/lunar-flow/listening/listening-synced.png)
- Scan changes in the background and cache artwork. Online cover lookup is optional and uses artist and album names.
- Restore the queue, selected track and playback position. Playback resumes only when you start it.

## Install

Windows 2.4.0 — Lunar Flow Experience has been accepted by the owner. Explore the new home scene, library and listening view. Reduce or disable motion in Settings. Recent tracks support favorites and artist navigation. Confirm Delete file to move one audio file to the Windows Recycle Bin. Rescan after restoring it.

Windows 11 x64 is recommended. The offline installer includes Python, Qt, libVLC and the .NET Desktop Runtime. It installs per user, creates a Start menu shortcut by default and offers an optional desktop shortcut. Choose your existing music folder on your first launch.

Close the old app before upgrading. Setup preserves a profile backup and keeps the previous application directory when replacing it. The uninstaller removes listed program files and keeps the profile and music library. The default profile is `%LOCALAPPDATA%\LocalMusic`. Export and import of favorites, playlists and history are available from the profile menu. [Windows release guide](docs/WINDOWS_RELEASE.md)

## Develop

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe .\scripts\preview-lunar-flow.py
```

Playback from source requires VLC x64. Installer builds use Python 3.14 x64, PowerShell 7 and the .NET 10 SDK. [Architecture](docs/ARCHITECTURE.md) · [Changelog](CHANGELOG.md) · [Roadmap](docs/ROADMAP.md)

Original Music Local code is licensed under [MIT](LICENSE). Distribution of binaries must comply with dependency licenses. The bundled components have their own licensing terms. [Third-party notices](docs/THIRD-PARTY-NOTICES.txt)


[Official website](https://lunar-web-lovat.vercel.app/)

## Contributors and mascot

<img src="assets/lunar-cat.svg" width="112" alt="Happy Lunar Cat">

**Lunar Cat** — official mascot of the Lunar ecosystem (honorary, non-code contributor).
