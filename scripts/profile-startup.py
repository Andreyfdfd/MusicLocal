"""Measure Windows startup and the first playback with a synthetic local index."""
import argparse
import os
import shutil
import sys
import time
import wave
from contextlib import closing
from functools import wraps
from pathlib import Path
from threading import current_thread


def seed(main, root):
    music = root / "audio" / "library" / "synthetic" / "collection"
    music.mkdir(parents=True, exist_ok=True)
    sample = music / "00000.wav"
    if not sample.exists():
        with wave.open(str(sample), "wb") as file:
            file.setparams((1, 1, 8000, 0, "NONE", "not compressed"))
            file.writeframes(bytes([128]) * 8000 * 65)
    stat = sample.stat()
    main.ensure_database_schema()
    genres = ("Indie Rock", "Hard Rock", "House", "Power Metal", "Ambient", "Jazz", "OST", "Folk", "Pop")
    with closing(main.db_connect()) as db, db:
        db.executemany("INSERT OR IGNORE INTO albums(id, artist, album_name, cover_path) VALUES(?,?,?,?)", [
            (i + 1, f"Исполнитель {i % 127:03}", f"Альбом {i:03}", str(main.lunar_flow.MOON_PATH))
            for i in range(507)
        ])
        rows = []
        for i in range(7608):
            name = f"{i:05}.wav"
            path = music / name
            if not path.exists():
                if i % 1000 == 0:
                    shutil.copy2(sample, path)
                else:
                    source = music / f"{i // 1000 * 1000:05}.wav"
                    if not source.exists():
                        shutil.copy2(sample, source)
                    if path != source:
                        os.link(source, path)
            rows.append((i + 1, i % 507 + 1, f"Композиция {i:05}", genres[i % len(genres)],
                         str(path), name, stat.st_size, stat.st_mtime,
                         f"Исполнитель {i % 127:03}", f"sha256-sample-v1:{i:064x}"))
        db.executemany(
            """INSERT OR REPLACE INTO tracks
            (id,album_id,track_name,genre,file_path,relative_path,file_size,mtime,track_artist,media_id,duration_ms)
            VALUES(?,?,?,?,?,?,?,?,?,?,65000)""", rows)
    tracks = main.fetch_all_tracks(music)
    main.playback_queue.save_queue(main.QUEUE_PATH, music, tracks)
    main.save_settings(dict(music_folder=str(music), last_track_rel="00000.wav", last_position_ms=7000,
                            volume=0, lunar_motion="off", maximized=False))


def benchmark(main, app, control, large_view):
    from PyQt6.QtCore import QEvent, QObject, QTimer, Qt
    from PyQt6.QtTest import QTest

    start = time.perf_counter()
    marks = {}
    gaps = []
    last_tick = start
    reads = {"tags": [], "covers": []}

    def mark(name):
        marks.setdefault(name, time.perf_counter() - start)
        print(f"{name}: {marks[name] * 1000:.0f} ms from window construction", flush=True)

    def wrap(owner, attr):
        orig = getattr(owner, attr)

        @wraps(orig)
        def inner(*args, **kwargs):
            before = time.perf_counter()
            try:
                return orig(*args, **kwargs)
            finally:
                elapsed = (time.perf_counter() - before) * 1000
                print(f"{current_thread().name} {attr}: {elapsed:.1f} ms", flush=True)

        setattr(owner, attr, inner)

    for owner, attr in (
        (main.database, "ensure_database_schema"), (main, "fetch_all_tracks"),
        (main.playback_queue, "restore_state"), (main.PlayerBar, "set_queue"),
        (main.ScanTask, "run"), (main.lunar_flow.MixCatalogTask, "run"),
        (main.lunar_mix, "catalog"), (main.CoverRepairTask, "run"),
        (main.MainWindow, "_post_start"), (main.MainWindow, "_select_first_track"),
        (main.VLCInitTask, "run"), (main.VlcAudioEngine, "__init__"),
        (main.MainWindow, "_start_current_after_vlc_ready"),
    ):
        wrap(owner, attr)

    def measure_reads(original, stages):
        @wraps(original)
        def inner(*args, **kwargs):
            before = time.perf_counter()
            try:
                return original(*args, **kwargs)
            finally:
                reads[stages].append((time.perf_counter() - before) * 1000)
        return inner

    main.ScanTask.parse_media = staticmethod(measure_reads(main.ScanTask.parse_media, "tags"))
    main.load_qimage_from_cover = measure_reads(main.load_qimage_from_cover, "covers")

    def heartbeat():
        nonlocal last_tick
        now = time.perf_counter()
        gaps.append((now - last_tick) * 1000)
        last_tick = now

    timer = QTimer()
    timer.setInterval(20)
    timer.timeout.connect(heartbeat)
    window = main.MainWindow()
    window.resize(1360, 850)
    last_tick = time.perf_counter()
    timer.start()

    class Observations(QObject):
        def eventFilter(self, source, event):
            if event.type() == QEvent.Type.Paint and "first_paint" not in marks:
                mark("first_paint")
            return False

    observations = Observations()
    window.installEventFilter(observations)
    window.show()
    button = window.overview.mix_play if control == "mix" else window.player_bar.play_btn

    def click(name):
        mark(name)
        print(f"{name} enabled={button.isEnabled()} queue={len(window.queue)}", flush=True)
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)

    QTimer.singleShot(100, lambda: click("early_click"))
    end = time.monotonic() + 38
    retried = False
    while time.monotonic() < end:
        QTest.qWait(20)
        if window.current_track and "track_selected" not in marks:
            mark("track_selected")
        if window.player and "engine_ready" not in marks:
            mark("engine_ready")
        if window._mix_groups and "mix_ready" not in marks:
            mark("mix_ready")
        if window.player and window.player.state() == main.PlaybackState.PLAYING and "playing" not in marks:
            mark("playing")
        if "mix_ready" in marks and "playing" not in marks and not retried:
            if time.perf_counter() - start > marks["mix_ready"] + 0.6:
                retried = True
                click("retry_click")
        if ("playing" in marks and "mix_ready" in marks and not window.scan_running
                and time.perf_counter() - start > marks["mix_ready"] + 0.15):
            break
    print(f"max event-loop gap after show: {max(gaps, default=0):.0f} ms", flush=True)
    if large_view:
        before = time.perf_counter()
        window.show_library()
        while len(window.library.results) != 7608 and time.perf_counter() - before < 8:
            QTest.qWait(20)
        assert len(window.library.results) == 7608, "large library did not load"
        visible = window.library.track_list
        last_index = visible.entry_model.index(7607)
        while time.perf_counter() - before < 8:
            visible.scrollTo(last_index, visible.ScrollHint.PositionAtBottom)
            if visible.viewport().rect().intersects(visible.visualRect(last_index)):
                break
            QTest.qWait(20)
        assert visible.viewport().rect().intersects(visible.visualRect(last_index)), "last row is not reachable"
        from PyQt6.QtWidgets import QWidget
        print(f"large view: 7608 rows, {len(visible.viewport().findChildren(QWidget))} viewport child widgets, "
              f"{(time.perf_counter() - before) * 1000:.1f} ms query, layout and navigation to last row", flush=True)
    window.close()
    main.QThreadPool.globalInstance().waitForDone()
    window._startup_pool.waitForDone()
    QTest.qWait(20)
    for stage, timings in reads.items():
        print(f"{stage}: {len(timings)} calls; {sum(timings):.1f} ms accumulated in workers", flush=True)
    if "playing" not in marks:
        raise RuntimeError("Playback did not start")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--seed", action="store_true")
    parser.add_argument("--control", choices=("mix", "player"), default="mix")
    parser.add_argument("--large-view", action="store_true")
    args = parser.parse_args()
    root = args.workspace.resolve()
    os.environ["LOCALMUSIC_PROFILE_DIR"] = str(root / "test-profile")
    os.environ["LOCALMUSIC_LUNAR_FLOW"] = "1"
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    entry = time.perf_counter()
    import main as player
    from PyQt6.QtWidgets import QApplication

    print(f"module import: {(time.perf_counter() - entry) * 1000:.0f} ms", flush=True)
    app = QApplication([])
    app.setStyle("Fusion")
    if args.seed:
        seed(player, root)
    else:
        if not player.QUEUE_PATH.is_file():
            parser.error("Use --seed to create a synthetic test profile first")
        benchmark(player, app, args.control, args.large_view)


if __name__ == "__main__":
    main()
