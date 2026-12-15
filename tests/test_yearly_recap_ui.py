import os
import unittest
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QSize
import main
from musiclocal.recap_cinematic.scenes import SCENES
from musiclocal.recap_cinematic.timeline import Phase

class YearlyRecapPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.page = main.YearlyRecapPage()
        self.page._lunar_motion = "off"
        self.addCleanup(self.page.close)
        self.addCleanup(self.page.cancel)
        self.data = {"year": 2025, "has_data": True,
                     "extended": {"has_data": True},
                     "summary": {"listened_ms": 7200000, "sessions": 18,
                                 "tracks": 9, "artists": 4, "albums": 3},
                     "top_tracks": [{"track_name": "Song A", "artist": "Artist A",
                                     "listened_ms": 1500000}]}

    def test_builds_recap_slides_and_requests_background_tracks(self):
        p = self.page
        requested = []
        p.playback_requested.connect(requested.append)
        p.set_data(self.data)
        self.assertEqual(p.state, "data")
        self.assertEqual(len(SCENES), 13)
        self.assertEqual(p.timeline.count, 13)
        self.assertTrue(p.timeline.ready)
        self.assertEqual(p.progress_label.text(), "01 / 13")
        self.assertEqual(requested, [])
        p.play_selection()
        self.assertEqual(requested, [self.data])
        for i in range(1, 13):
            p.next_slide()
            self.assertEqual(p.timeline.index, i)
            self.assertTrue(p.timeline.ready)
        p.next_slide()
        self.assertEqual(p.timeline.index, 0)
        p.next_slide()
        p.previous_slide()
        self.assertEqual(p.timeline.index, 0)

    def test_no_history_shows_explanatory_slide_and_does_not_start_music(self):
        p = self.page
        requested = []
        p.playback_requested.connect(requested.append)
        p.set_data({"year": 2024, "extended": {"has_data": False}})
        self.assertEqual(p.state, "empty")
        self.assertTrue(p.message.strip())
        self.assertTrue(p.detail.strip())
        self.assertTrue(p.controls.isHidden())
        self.assertTrue(p.year_combo.isEnabled())
        p.play_selection()
        self.assertEqual(requested, [])

    def test_cinematic_canvas_and_motion_off(self):
        p = self.page
        p.set_data(self.data)
        self.assertEqual(p.motion, "off")
        self.assertEqual(p.timeline.timing.intro, 0)
        frame = p.canvas.snapshot(0, size=QSize(640, 360))
        self.assertFalse(frame.isNull())
        self.assertEqual(frame.size(), QSize(640, 360))
        p.cancel()
        self.assertFalse(p.timer.isActive())
        self.assertEqual(p.timeline.phase, Phase.IDLE)

    def test_year_selector_emits_requested_year(self):
        selected = []
        self.page.year_selected.connect(selected.append)
        self.page.set_years([2025, 2024, 2023], 2025)
        self.page.year_combo.setCurrentText("2024")
        self.assertEqual(selected, [2024])

    def test_loading_and_error_states_are_visible(self):
        p = self.page
        p.set_loading()
        self.assertEqual(p.state, "loading")
        self.assertTrue(p.message.strip())
        self.assertTrue(p.controls.isHidden())
        self.assertFalse(p.year_combo.isEnabled())
        p.set_error("database unavailable")
        self.assertEqual(p.state, "error")
        self.assertTrue(p.message.strip())
        self.assertIn("database unavailable", p.detail)
        self.assertTrue(p.controls.isHidden())
        self.assertTrue(p.year_combo.isEnabled())

if __name__ == "__main__":
    unittest.main()
