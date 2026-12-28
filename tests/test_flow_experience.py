import unittest

from PyQt6.QtCore import QAbstractAnimation, Qt
from PyQt6.QtGui import QPixmap, QPainter
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QStyleOptionViewItem, QWidget

from musiclocal.collection_design import CoverShelf, Entry, EntryView, track_entry
from musiclocal.motion import Channel
from musiclocal.lunar_flow import LunarHero
from musiclocal.visuals import PlayerPlayButton


class ExperienceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def shown(self, widget):
        self.addCleanup(widget.deleteLater)
        self.addCleanup(widget.close)
        widget.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        widget.resize(600, 400)
        widget.show()
        QTest.qWait(20)
        return widget

    def test_motion_redirect_and_instant_completion(self):
        widget = self.shown(QWidget())
        frames = []
        track = Channel(widget, frames.append)
        track.to(1, "morph")
        track.setCurrentTime(120)
        mid = track.value
        self.assertTrue(0 < mid < 1)
        track.to(0, "focus")
        self.assertAlmostEqual(track.value, mid)
        widget.hide()
        self.assertEqual(track.state(), QAbstractAnimation.State.Stopped)
        self.assertEqual(track.value, 0)
        widget.show()
        widget._lunar_motion = "off"
        track.to(1)
        self.assertEqual(frames[-1], 1)
        self.assertEqual(track.state(), QAbstractAnimation.State.Stopped)

    def test_hidden_and_reduced_surfaces(self):
        hero = self.shown(LunarHero())
        hero.set_motion("reduced")
        self.assertFalse(hero._timer.isActive())
        hero.set_motion("full")
        self.assertTrue(hero._timer.isActive())
        hero.hide()
        self.assertIsNone(hero._frame)
        self.assertFalse(hero._timer.isActive())

    def test_play_state_is_immediate_during_reversal(self):
        button = self.shown(PlayerPlayButton())
        for i in range(25):
            button.set_playing(i % 2 == 0)
            self.assertEqual(button._playing, i % 2 == 0)
        button.blend.settle()
        self.assertEqual(button.blend.value, 1)
        self.assertEqual(len(button.findChildren(Channel)), 1)

    def test_genre_delegate_renders_real_card(self):
        shelf = CoverShelf(None, None)
        view = EntryView(shelf, cards=True)
        self.addCleanup(view.deleteLater)
        view.entries([Entry(1, "Другое", "5 треков", kind="genres")])
        image = QPixmap(300, 240)
        image.fill(Qt.GlobalColor.transparent)
        option = QStyleOptionViewItem()
        option.rect = image.rect()
        painter = QPainter(image)
        try:
            view.entry_delegate.paint(painter, option, view.entry_model.index(0))
        finally:
            painter.end()
        self.assertGreater(image.toImage().pixelColor(100, 100).alpha(), 0)

    def test_model_refresh_keeps_visible_track(self):
        shelf = CoverShelf(None, None)
        view = self.shown(EntryView(shelf))
        rows = [track_entry(dict(id=i, track_name=str(i)), i) for i in range(300)]
        view.entries(rows)
        QTest.qWait(100)
        bar = view.verticalScrollBar()
        bar.setValue(3200)
        top = view.viewport().rect().topLeft()
        key = view.indexAt(top).data(Qt.ItemDataRole.UserRole).key
        view.entries(rows[1:])
        QTest.qWait(100)
        self.assertEqual(view.indexAt(top).data(Qt.ItemDataRole.UserRole).key, key)
        self.assertEqual(len(view.findChildren(Channel)), 3)
