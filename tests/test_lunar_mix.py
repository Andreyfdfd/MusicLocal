import json
from pathlib import Path
import random
import tempfile
import unittest

from musiclocal import lunar_mix, playback_queue


class LunarMixTests(unittest.TestCase):
    def test_shared_classifier(self):
        fixture = Path(__file__).resolve().parents[1] / "shared/test-fixtures/lunar_mix_genres.json"
        for tag, expected in json.loads(fixture.read_text(encoding="utf-8")):
            with self.subTest(tag=tag):
                self.assertEqual(lunar_mix.classify(tag), expected)

    def test_unique_tracks_per_category_and_safe_cycle_boundary(self):
        files = [
            {"file_path": "one", "media_id": "id-1", "genre": "Power Metal"},
            {"file_path": "copy", "media_id": "id-1", "genre": "Metal"},
            {"file_path": "two", "media_id": "", "genre": "Metal"},
            {"file_path": "three", "media_id": "", "genre": "K-pop"},
        ]
        groups = lunar_mix.catalog(files)
        self.assertEqual(set(groups), {"all", "metal", "pop"})
        self.assertEqual(len(groups["all"]), 3)
        cycle = lunar_mix.shuffled_cycle(groups["metal"], rng=random.Random(12))
        following = lunar_mix.shuffled_cycle(
            groups["metal"], lunar_mix.track_key(cycle[-1]), random.Random(12)
        )
        self.assertEqual({track["file_path"] for track in cycle}, {"one", "two"})
        self.assertNotEqual(cycle[-1], following[0])
        self.assertEqual(lunar_mix.shuffled_cycle(groups["pop"], "three"), [files[-1]])

    def test_version_one_queue_keeps_mix_mode_and_filters_removed_items(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "queue.json"
            files = [{"file_path": "one", "relative_path": "1", "media_id": "a"},
                     {"file_path": "two", "relative_path": "2", "media_id": "b"}]
            playback_queue.save_queue(path, root, files, mix="rock")
            self.assertEqual(playback_queue.restore_state(path, root, files[1:]), (files[1:], "rock"))
            self.assertEqual(playback_queue.restore_state(path, root, []), ([], None))
            self.assertEqual(playback_queue.restore_queue(path, root, files), files)
            playback_queue.save_queue(path, root, files)
            self.assertEqual(playback_queue.restore_state(path, root, files), (files, None))
