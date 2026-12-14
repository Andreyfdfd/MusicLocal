import tempfile
import unittest
from pathlib import Path

from musiclocal.playback_queue import next_index, restore_queue, save_queue


class PlaybackQueueTests(unittest.TestCase):
    def test_restores_order_and_resolves_moved_files_by_media_id(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "queue.json"
            first = {"media_id": "first", "relative_path": "one.wav"}
            second = {"media_id": "second", "relative_path": "two.wav"}
            unresolved = {"relative_path": "legacy.wav"}
            save_queue(path, "C:/Music", [second, first, unresolved, first])

            changed = {"media_id": "different", "relative_path": "two.wav"}
            self.assertEqual(
                restore_queue(path, "C:/Music", [first, changed, unresolved]), [first, unresolved, first]
            )
            renamed = {"media_id": "first", "relative_path": "renamed.wav"}
            self.assertEqual(
                restore_queue(path, "D:/Music", [renamed, second, unresolved]), [second, renamed, renamed]
            )

    def test_skips_unavailable_tracks_and_reports_exhausted_repeat(self):
        self.assertEqual(next_index(5, 1, shuffle=False, wrap=True, unavailable={2, 3}), 4)
        self.assertEqual(next_index(5, 4, shuffle=False, wrap=True, unavailable={0, 1}), 2)
        self.assertEqual(next_index(5, 2, shuffle=True, wrap=False, unavailable={0, 1, 3}), 4)
        self.assertIsNone(next_index(3, 1, shuffle=True, wrap=True, unavailable={0, 1, 2}))
