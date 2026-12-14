"""Главная, навигация по медиатеке и редактор плейлистов."""

from contextlib import closing
from pathlib import Path

from PyQt6.QtCore import QObject, QRunnable, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton,
    QVBoxLayout, QWidget,
)

from . import playlists
from .design import MUTED
from .visuals import ElidedLabel

ITEM_DATA = Qt.ItemDataRole.UserRole


def _button(text, callback, *, prominent=False):
    button = QPushButton(text)
    button.setObjectName("AccentButton" if prominent else "GhostButton")
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.clicked.connect(lambda _checked=False: callback())
    return button


def _page(widget, title):
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(28, 8, 28, 22)
    layout.setSpacing(14)
    heading = QLabel(title)
    heading.setObjectName("PageTitle")
    layout.addWidget(heading)
    return layout


def _caption(text=""):
    label = QLabel(text)
    label.setObjectName("MutedText")
    label.setWordWrap(True)
    return label


def _list():
    widget = QListWidget()
    widget.setObjectName("CollectionList")
    widget.setUniformItemSizes(True)
    return widget


class OverviewPage(QWidget):
    continue_requested = pyqtSignal()
    library_requested = pyqtSignal()
    playlists_requested = pyqtSignal()
    recap_requested = pyqtSignal()
    track_requested = pyqtSignal(str)

    def __init__(self, cover):
        super().__init__()
        self.cover = cover
        root = _page(self, "Главная")
        hero = QFrame()
        hero.setObjectName("OverviewHero")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(16, 14, 18, 14)
        hero_layout.setSpacing(18)
        hero_layout.addWidget(self.cover)
        info = QVBoxLayout()
        info.setSpacing(5)
        info.addStretch()
        self.current = ElidedLabel()
        self.current.setObjectName("OverviewTrack")
        info.addWidget(self.current)
        self.artist = ElidedLabel(color=MUTED)
        info.addWidget(self.artist)
        info.addStretch()
        hero_layout.addLayout(info, 1)
        self.resume = _button("Продолжить", self.continue_requested.emit, prominent=True)
        hero_layout.addWidget(self.resume)
        root.addWidget(hero)

        actions = QHBoxLayout()
        actions.addWidget(_button("Все композиции", self.library_requested.emit))
        actions.addWidget(_button("Плейлисты", self.playlists_requested.emit))
        actions.addWidget(_button("Итоги года", self.recap_requested.emit))
        actions.addStretch()
        root.addLayout(actions)

        heading = QLabel("Недавно прослушано")
        heading.setObjectName("SectionTitle")
        root.addWidget(heading)
        self.recent = _list()
        self.recent.itemActivated.connect(lambda item: self.track_requested.emit(item.data(ITEM_DATA)))
        self.empty = _caption()
        root.addWidget(self.empty)
        root.addWidget(self.recent, 1)
        self.set_track(None)
        self.set_recent([])

    def set_track(self, track):
        self.resume.setEnabled(bool(track))
        if not track:
            self.current.setText("Моя медиатека")
            self.artist.setText("Выбери композицию, чтобы начать слушать.")
            self.cover.reset()
            return
        self.current.setText(track["track_name"])
        self.artist.setText(track.get("track_artist") or track.get("artist") or "")
        fallback = track.get("cover_path") or ""
        self.cover.load_track(track["file_path"], fallback)

    def set_playing(self, playing):
        text = "Пауза" if playing else "Продолжить"
        if self.resume.text() != text:
            self.resume.setText(text)

    def set_recent(self, rows, error=False):
        self.recent.clear()
        for row in rows:
            item = QListWidgetItem(f'{row["title"]}  ·  {row["artist"]}')
            item.setData(ITEM_DATA, row["file_path"])
            self.recent.addItem(item)
        self.empty.setText(
            "Не удалось загрузить историю." if error else "Здесь появятся треки после прослушивания."
        )
        self.empty.setVisible(not rows)
        self.recent.setVisible(bool(rows))


class BrowsePage(QWidget):
    selected = pyqtSignal(object)

    def __init__(self, title, placeholder):
        super().__init__()
        root = _page(self, title)
        self.search = QLineEdit()
        self.search.setObjectName("SearchField")
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText(placeholder)
        self.search.textChanged.connect(self._render)
        root.addWidget(self.search)
        self.empty = _caption()
        root.addWidget(self.empty)
        self.items = _list()
        self.items.itemActivated.connect(lambda item: self.selected.emit(item.data(ITEM_DATA)))
        root.addWidget(self.items, 1)
        self.entries = []
        self.error = False

    def load(self, entries, error=False):
        self.entries = entries
        self.error = error
        self._render(self.search.text())

    def _render(self, query):
        needle = query.strip().casefold()
        self.items.clear()
        for label, detail, value in self.entries:
            if needle not in label.casefold():
                continue
            item = QListWidgetItem(f"{label}  ·  {detail}" if detail else label)
            item.setData(ITEM_DATA, value)
            self.items.addItem(item)
        empty = self.items.count() == 0
        self.empty.setText(
            "Не удалось прочитать медиатеку." if self.error else
            "Совпадений нет." if needle else "После сканирования здесь появятся разделы медиатеки."
        )
        self.empty.setVisible(empty)
        self.items.setVisible(not empty)


class PlaylistsPage(QWidget):
    create_requested = pyqtSignal()
    rename_requested = pyqtSignal()
    delete_requested = pyqtSignal()
    remove_requested = pyqtSignal()
    move_requested = pyqtSignal(int)
    play_requested = pyqtSignal(int)

    def __init__(self, connect):
        super().__init__()
        self._connect = connect
        self.tracks = []
        root = _page(self, "Плейлисты")
        actions = QHBoxLayout()
        actions.addWidget(_button("Новый плейлист", self.create_requested.emit, prominent=True))
        self.rename = _button("Переименовать", self.rename_requested.emit)
        self.delete = _button("Удалить плейлист", self.delete_requested.emit)
        actions.addWidget(self.rename)
        actions.addWidget(self.delete)
        actions.addStretch()
        root.addLayout(actions)

        lists = QHBoxLayout()
        self.playlists = _list()
        self.playlists.currentItemChanged.connect(self._playlist_selected)
        lists.addWidget(self.playlists, 1)
        self.items = _list()
        self.items.currentItemChanged.connect(self._toggle_controls)
        self.items.itemActivated.connect(self._play_item)
        lists.addWidget(self.items, 3)
        root.addLayout(lists, 1)
        self.status = _caption()
        root.addWidget(self.status)

        track_actions = QHBoxLayout()
        self.play = _button("Слушать плейлист", lambda: self.play_requested.emit(-1), prominent=True)
        self.up = _button("Выше", lambda: self.move_requested.emit(-1))
        self.down = _button("Ниже", lambda: self.move_requested.emit(1))
        self.remove = _button("Убрать трек", self.remove_requested.emit)
        for button in (self.play, self.up, self.down, self.remove):
            track_actions.addWidget(button)
        track_actions.addStretch()
        root.addLayout(track_actions)
        self._toggle_controls()

    def selected_playlist(self):
        item = self.playlists.currentItem()
        return item.data(ITEM_DATA) if item else ("", "")

    def selected_media(self):
        item = self.items.currentItem()
        return item.data(ITEM_DATA) if item else ""

    def refresh(self, playlist_id="", media_id=""):
        playlist_id = playlist_id or self.selected_playlist()[0]
        self.playlists.blockSignals(True)
        self.playlists.clear()
        selected = 0
        try:
            with closing(self._connect()) as conn:
                lists = playlists.list_playlists(conn)
            for index, (item_id, name, count) in enumerate(lists):
                item = QListWidgetItem(f"{name}  ·  {count}")
                item.setData(ITEM_DATA, (item_id, name))
                self.playlists.addItem(item)
                if item_id == playlist_id:
                    selected = index
            self.playlists.setCurrentRow(selected)
        except Exception as exc:
            self.status.setText(f"Не удалось загрузить плейлисты: {exc}")
            return
        finally:
            self.playlists.blockSignals(False)
        self._playlist_selected(media_id=media_id)

    def _playlist_selected(self, *_args, media_id=""):
        self.tracks = []
        self.items.clear()
        playlist_id, _ = self.selected_playlist()
        try:
            if playlist_id:
                with closing(self._connect()) as conn:
                    self.tracks = playlists.playlist_tracks(conn, playlist_id)
            for index, (reference, title, artist, track) in enumerate(self.tracks):
                label = f"{title}  ·  {artist}"
                if track is None:
                    label += "  ·  Файл недоступен"
                item = QListWidgetItem(label)
                item.setData(ITEM_DATA, reference)
                self.items.addItem(item)
                if reference == media_id:
                    self.items.setCurrentRow(index)
            if not playlist_id:
                self.status.setText("Создай плейлист, затем добавляй треки через меню композиции.")
            elif not self.tracks:
                self.status.setText("Добавляй треки через меню композиции или нижней панели плеера.")
            else:
                available = sum(track is not None for _, _, _, track in self.tracks)
                self.status.setText(f"Доступно {available} из {len(self.tracks)}")
        except Exception as exc:
            self.status.setText(f"Не удалось загрузить треки: {exc}")
        self._toggle_controls()

    def _toggle_controls(self, *_args):
        exists = bool(self.selected_playlist()[0])
        row = self.items.currentRow()
        self.rename.setEnabled(exists)
        self.delete.setEnabled(exists)
        self.remove.setEnabled(row >= 0)
        self.up.setEnabled(row > 0)
        self.down.setEnabled(0 <= row < len(self.tracks) - 1)
        self.play.setEnabled(any(track is not None for _, _, _, track in self.tracks))

    def _play_item(self, item):
        self.play_requested.emit(self.items.row(item))


class ProfileSignals(QObject):
    finished = pyqtSignal(bool, object, str)


class ProfileTask(QRunnable):
    def __init__(self, connect, transfer, path: Path, importing: bool):
        super().__init__()
        self._connect = connect
        self._transfer = transfer
        self.path = path
        self.importing = importing
        self.signals = ProfileSignals()

    def run(self):
        try:
            with closing(self._connect()) as conn:
                result = self._transfer(conn, self.path)
        except Exception as exc:
            self.signals.finished.emit(self.importing, {}, str(exc))
        else:
            self.signals.finished.emit(self.importing, result, "")
