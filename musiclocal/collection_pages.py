"""Lunar Flow collection pages with asynchronous queries and virtual views."""
from . import ui_language as _ui

from contextlib import closing
from .formatting import format_ms

from PyQt6 import sip
from PyQt6.QtCore import QObject, QThreadPool, QTimer, pyqtSignal
from PyQt6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QLineEdit, QStackedWidget, QVBoxLayout, QWidget

from . import playlists
from .lunar_cat import (
    LunarCat, install_cat, show_collection_cat
)
from .collection_design import Entry, EntryView, SectionHeader, action, motif, section_layout, track_entry
from .lunar_flow import track_count
from .startup import ResultTask


class PageQuery(QObject):
    def __init__(self, parent):
        super().__init__(parent)
        self.active = None

    def load(self, read, receive):
        task = ResultTask(read)
        self.active = task

        def finish(data, error):
            if not sip.isdeleted(self) and self.active is task:
                self.active = None
                receive(data, error)

        task.signals.finished.connect(finish)
        QThreadPool.globalInstance().start(task, 1)


class TrackView(EntryView):
    track_clicked = pyqtSignal(int)
    favorite_changed = pyqtSignal(int, bool)
    album_clicked = pyqtSignal(int, str)
    playlist_requested = pyqtSignal(dict)

    def __init__(self, shelf, make_menu):
        super().__init__(shelf)
        self.tracks = []
        self.opened.connect(lambda entry: self.track_clicked.emit(entry.key))
        self.favorite.connect(self.toggle_favorite)
        self.menu.connect(lambda entry, pos: make_menu(entry, pos, self))

    def set_tracks(self, tracks, query=""):
        self.tracks = tracks
        self.entries((track_entry(track, index) for index, track in enumerate(tracks)), query)

    def set_playing_path(self, path):
        self.entry_model.set_playing(path)

    def toggle_favorite(self, entry):
        track = entry.track or {}
        if track.get("id"):
            self.favorite_changed.emit(track["id"], not track.get("favorite", False))


class TracksPage(QWidget):
    track_clicked = pyqtSignal(int)
    play_all = pyqtSignal()
    shuffle_all = pyqtSignal()
    back = pyqtSignal()
    artist_clicked = pyqtSignal(str)
    play_from = pyqtSignal(int)

    def __init__(self, shelf, menu, title, *, kind="tracks", back=False, sort=False, cover=None):
        super().__init__()
        self.kind = kind
        self.results = []
        self.tracks = self.results
        self.album_id = None
        self.reader = None
        self.request = PageQuery(self)
        self.track_list = TrackView(shelf, menu)
        self.track_list.lunar_tracks = kind == "tracks"
        self.track_list.track_clicked.connect(self.track_clicked)
        self.track_list.track_clicked.connect(self.play_from)
        root = section_layout(self)
        self.header = SectionHeader(title, kind=kind)
        self.title = self.header.title
        self.cover = cover
        if cover is not None:
            cover.hide()
            self.header.row.insertWidget(0, cover)
        root.addWidget(self.header)
        if back:
            self.header.actions.addWidget(action("Назад", "previous", self.back.emit))
        self.shuffle_button = action("Перемешать", "shuffle", self.shuffle_all.emit)
        self.play_button = action("Слушать", "play", self.play_all.emit, primary=True)
        self.header.actions.addWidget(self.shuffle_button)
        self.header.actions.addWidget(self.play_button)
        controls = QHBoxLayout()
        controls.setSpacing(8)
        self.local_search = _ui.field(QLineEdit(placeholderText="Найти в композициях", objectName="LunarLibraryFilter"), "Найти в композициях")
        self.local_search.setClearButtonEnabled(True)
        self.sort = QComboBox(objectName="LunarLibrarySelect")
        self.sort.addItems(("Название", "Исполнитель", "Альбом", "Жанр", "Год", "Длительность",
                            "Время прослушивания", "Размер файла", "Изменение файла"))
        _ui.set_text(self.sort, 'setAccessibleName', "Сортировка")

        if kind == "favorites":
            _ui.set_text(self.local_search, 'setPlaceholderText', "Поиск в избранном")

            self.sort.clear()
            self.sort.addItems((
                "Название", "Исполнитель", "Альбом",
                "Жанр", "Год", "Длительность"
            ))

            for button in (
                self.play_button,
                self.shuffle_button
            ):
                button.setMinimumHeight(38)
                button.setMinimumWidth(130)

            self.play_button.setStyleSheet(
                "QPushButton {"
                "background: #ffdf00; color: #111114;"
                "border: none; border-radius: 19px;"
                "font-size: 14px; font-weight: 600;"
                "padding: 8px 18px;"
                "}"
                "QPushButton:hover {background: #ffe84a;}"
                "QPushButton:pressed {background: #e6c900;}"
                "QPushButton:disabled {"
                "background: #35332a; color: #777777;}"
            )

            self.shuffle_button.setStyleSheet(
                "QPushButton {"
                "background: #25252a; color: #ffffff;"
                "border: 1px solid #404044;"
                "border-radius: 19px;"
                "font-size: 14px; padding: 8px 18px;"
                "}"
                "QPushButton:hover {border-color: #ffdf00;}"
                "QPushButton:pressed {background: #35352a;}"
                "QPushButton:disabled {color: #777777;}"
            )

        if kind == "tracks":
            _ui.set_text(self.local_search, 'setPlaceholderText', "Найти композицию…")

            self.play_button.setMinimumHeight(36)
            self.shuffle_button.setMinimumHeight(36)

            self.play_button.setStyleSheet(
                "QPushButton {"
                "background:#ffdf00;"
                "color:#111114;"
                "border-radius:18px;"
                "padding:8px 18px;"
                "font-weight:600;"
                "}"
                "QPushButton:hover {"
                "background:#ffe84a;"
                "}"
                "QPushButton:disabled {"
                "background:#35332a;"
                "color:#777777;"
                "}"
            )

            self.shuffle_button.setStyleSheet(
                "QPushButton {"
                "background:#25252a;"
                "color:#ffffff;"
                "border:1px solid #404044;"
                "border-radius:18px;"
                "padding:8px 18px;"
                "}"
                "QPushButton:hover {"
                "border-color:#ffdf00;"
                "}"
                "QPushButton:disabled {"
                "color:#777777;"
                "}"
            )

        self.reverse = False
        _ui.combo(self.sort)
        self.direction = action("По возрастанию", "next", self._change_direction)
        self.genre_combo = QComboBox(objectName="LunarLibrarySelect")
        _ui.set_text(self.genre_combo, 'setAccessibleName', "Поджанр")

        if kind == "tracks":
            _ui.set_text(self.genre_combo, 'setAccessibleName', "Музыкальное направление")

            combo_style = """
                QComboBox {
                    background-color: #19191d;
                    color: #e8e8ec;
                    border: 1px solid #303036;
                    border-radius: 9px;
                    padding: 0px 30px 0px 12px;
                    min-height: 34px;
                    font-size: 13px;
                }

                QComboBox:hover {
                    background-color: #25252a;
                    border: 1px solid #51472a;
                }

                QComboBox:focus {
                    border: 1px solid #c6a52e;
                }

                QComboBox::drop-down {
                    subcontrol-origin: padding;
                    subcontrol-position: center right;
                    width: 26px;
                    border: none;
                    background: transparent;
                }

                QComboBox::down-arrow {
                    image: url("__LUNAR_ARROW__");
                    width: 12px;
                    height: 8px;
                }

                QComboBox QAbstractItemView {
                    background-color: #19191d;
                    color: #e8e8ec;
                    border: 1px solid #404044;
                    padding: 4px;
                    outline: 0;
                    selection-background-color: #353024;
                    selection-color: #ffdf00;
                }

                QComboBox QAbstractItemView::item {
                    min-height: 30px;
                    padding: 4px 10px;
                }
            """

            from pathlib import Path

            arrow_path = (
                Path(__file__).resolve().parent.parent
                / "assets"
                / "lunar_combo_arrow.svg"
            )

            combo_style = combo_style.replace(
                "__LUNAR_ARROW__",
                arrow_path.as_posix()
            )

            # LUNAR_COMBO_HOVER_REFINEMENT
            from PyQt6.QtWidgets import QListView, QStyledItemDelegate
            from PyQt6.QtCore import Qt
            from PyQt6.QtGui import QColor, QBrush

            class LunarComboDelegate(QStyledItemDelegate):
                def __init__(self, combo):
                    super().__init__(combo)
                    self.combo = combo

                def paint(self, painter, option, index):
                    from PyQt6.QtWidgets import (
                        QStyle, QStyleOptionViewItem
                    )
                    from PyQt6.QtGui import QPalette

                    opt = QStyleOptionViewItem(option)
                    self.initStyleOption(opt, index)

                    hovered = (
                        index.row() ==
                        getattr(self.combo, "_hover_row", -1)
                    )
                    chosen = (
                        index.row() == self.combo.currentIndex()
                    )
                    selected = bool(
                        opt.state & QStyle.StateFlag.State_Selected
                    )

                    painter.save()

                    if hovered:
                        background = "#403824"
                        foreground = "#ffdf00"
                    elif chosen or selected:
                        background = "#302b1c"
                        foreground = "#ffdf00"
                    else:
                        background = "#19191d"
                        foreground = "#e8e8ec"

                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QColor(background))
                    painter.drawRoundedRect(
                        opt.rect.adjusted(2, 1, -2, -1),
                        6, 6
                    )

                    painter.setPen(QColor(foreground))
                    painter.setFont(opt.font)

                    text_rect = opt.rect.adjusted(
                        12, 0, -26, 0
                    )

                    text = opt.fontMetrics.elidedText(
                        index.data() or "",
                        Qt.TextElideMode.ElideRight,
                        text_rect.width()
                    )

                    painter.drawText(
                        text_rect,
                        Qt.AlignmentFlag.AlignVCenter |
                        Qt.AlignmentFlag.AlignLeft,
                        text
                    )

                    if chosen:
                        painter.setPen(QColor("#ffdf00"))
                        painter.drawText(
                            opt.rect.adjusted(0, 0, -10, 0),
                            Qt.AlignmentFlag.AlignRight |
                            Qt.AlignmentFlag.AlignVCenter,
                            chr(10003)
                        )

                    painter.restore()

                def sizeHint(self, option, index):
                    size = super().sizeHint(option, index)
                    size.setHeight(max(34, size.height()))
                    return size

            class LunarComboView(QListView):
                def __init__(self, combo):
                    super().__init__(combo)
                    self.combo = combo
                    self.setMouseTracking(True)
                    self.viewport().setMouseTracking(True)
                    self.setUniformItemSizes(True)

                def mouseMoveEvent(self, event):
                    index = self.indexAt(
                        event.position().toPoint()
                    )
                    row = index.row()

                    if row != self.combo._hover_row:
                        self.combo._hover_row = row
                        self.viewport().update()

                    super().mouseMoveEvent(event)

                def leaveEvent(self, event):
                    self.combo._hover_row = -1
                    self.viewport().update()
                    super().leaveEvent(event)

                def showEvent(self, event):
                    self.combo._hover_row = -1
                    super().showEvent(event)
                    self.viewport().update()

            for combo in (self.genre_combo, self.sort):
                combo._hover_row = -1

                view = LunarComboView(combo)
                combo.setView(view)
                combo.setItemDelegate(
                    LunarComboDelegate(combo)
                )

                combo.setStyleSheet(combo_style)
                combo.setMinimumHeight(36)

                combo.currentIndexChanged.connect(
                    lambda _, c=combo:
                    c.view().viewport().update()
                )

            self.genre_combo.setMinimumWidth(170)
            self.sort.setMinimumWidth(160)
            self.direction.setMinimumHeight(36)

        controls.addWidget(self.local_search, 1)
        controls.addWidget(self.genre_combo)
        controls.addWidget(self.sort)
        controls.addWidget(self.direction)
        root.addLayout(controls)
        self.local_search.setVisible(sort)
        self.sort.setVisible(sort)
        self.direction.setVisible(sort)
        self.genre_combo.hide()
        self.delay = QTimer(self)
        self.delay.setSingleShot(True)
        self.delay.setInterval(180)
        self.delay.timeout.connect(self.refresh)
        self.local_search.textChanged.connect(lambda: self.delay.start())
        self.sort.currentIndexChanged.connect(lambda: self.refresh())
        self.genre_combo.currentIndexChanged.connect(lambda: self.refresh())

        self.empty = QLabel("Загрузка…", objectName="EmptyState")
        self.empty.setWordWrap(True)
        root.addWidget(self.empty)
        root.addWidget(self.track_list, 1)
        install_cat(self, root, kind)
        self._available(False)

    def _available(self, enabled):
        self.play_button.setEnabled(enabled)
        self.shuffle_button.setEnabled(enabled)

    def _change_direction(self):
        self.reverse = not self.reverse
        _ui.set_text(self.direction, 'setText', "По убыванию" if self.reverse else "По возрастанию")
        self.refresh()

    def configure(self, reader, *, title=None, caption="", art="", genres=(), tracks=None):
        self.reader = reader
        self.delay.stop()
        self._stale = False
        if title is not None:
            _ui.set_text(self.title, "setText", title) if self.kind == "tracks" else _ui.unbind_text(self.title, title)
            if self.kind in ("artists", "genres"):
                art = motif(self.kind, title, 108)
                self.header.set_art(art)
                self.header.illuminate(art)
        _ui.set_text(self.header.caption, "setText", caption) if self.kind == "tracks" else _ui.unbind_text(self.header.caption, caption)
        self.base_caption = caption
        self.local_search.blockSignals(True)
        self.local_search.clear()
        self.local_search.blockSignals(False)
        self.genre_combo.blockSignals(True)
        self.genre_combo.clear()
        if genres:
            self.genre_combo.addItem(
                "Все жанры" if self.kind == "tracks"
                else "Все поджанры",
                None
            )

            for name, tag, count in genres:
                self.genre_combo.addItem(
                    f"{name} · {count}",
                    tag
                )
        _ui.combo(self.genre_combo)
        self.genre_combo.setVisible(bool(genres))
        self.genre_combo.blockSignals(False)
        if self.cover is not None:
            self.cover.show()
            self.cover.load(art)
        if tracks is None:
            self.refresh(clear=True)
        else:
            self.request.active = None
            self._loaded(tracks, None, "")

    def refresh(self, *, clear=False):
        if self.reader is None:
            return
        show_collection_cat(
            self, False, self.track_list
        )
        reader = self.reader
        query = self.local_search.text().strip()
        sort = self.sort.currentData(257) or self.sort.currentText()
        reverse = self.reverse
        genre = self.genre_combo.currentData()
        if clear:
            self.track_list.set_tracks([])
            self.results = self.tracks = []
            self._available(False)
        self.empty.setVisible(not self.results)
        _ui.set_text(self.empty, 'setText', "Загружаем композиции…")
        self.request.load(lambda: reader(query, sort, reverse, genre), lambda result, error: self._loaded(result, error, query))

    def _loaded(self, result, error, query):
        self.results = self.tracks = result or []
        self.track_list.set_tracks(self.results, query)
        note = track_count(len(self.results))
        if self.kind == "artists" and self.results:
            note += f" · альбомов {len({(track['artist'], track['album']) for track in self.results})}"
        self.header.caption.setText(" · ".join(filter(None, (self.base_caption, note))))
        self._available(bool(self.results))
        self.empty.setVisible(not self.results)

        show_collection_cat(
            self,
            not error and not self.results and not query,
            self.track_list
        )

        if error:
            self.empty.setText(f"Не удалось загрузить композиции. {error}")
        elif query:
            _ui.set_text(self.empty, 'setText', "Совпадений нет. Измените запрос.")
        elif self.kind == "favorites":
            _ui.set_text(self.empty, 'setText', "Добавьте любимые композиции кнопкой с сердцем.")
        else:
            _ui.set_text(self.empty, 'setText', "Здесь пока нет композиций.")

    def invalidate_results(self):
        if self.isVisible():
            self.refresh()
        else:
            self._stale = True

    def showEvent(self, event):
        super().showEvent(event)
        if getattr(self, "_stale", False):
            self._stale = False
            self.refresh()

    def set_playing(self, path):
        self.track_list.set_playing_path(path)


class AlbumDetails(TracksPage):
    def __init__(self, shelf, menu, cover, info, tracks):
        super().__init__(shelf, menu, "Альбом", kind="albums", back=True, cover=cover)
        self.info = info
        self.album_tracks = tracks
        self.album_query = PageQuery(self)
        self.header.setMinimumHeight(212)
        self.cover.artwork_ready.connect(self._illuminate)

    def _illuminate(self):
        self.header.illuminate(self.cover.pixmap())

    def load(self, album_id):
        self.album_id = album_id
        self.cover.reset()
        self.cover.show()
        show_collection_cat(self, False, self.track_list)
        self._available(False)
        self.track_list.set_tracks([])
        self.results = self.tracks = []
        _ui.set_text(self.header.caption, 'setText', "Загружаем альбом…")
        self.album_query.load(lambda: (self.info(album_id), self.album_tracks(album_id)), self._album_loaded)

    def _album_loaded(self, result, error):
        self.base_caption = ""
        if error or not result or not result[0]:
            self._loaded([], error or "Альбом недоступен", "")
            return
        info, tracks = result
        album_id = self.album_id
        self.configure(lambda *_: self.album_tracks(album_id), title=info["album"],
                       caption=" · ".join(filter(None, (info["artist"], str(info["year"] or ""), format_ms(sum(t.get("duration_ms", 0) or 0 for t in tracks))))),
                       art=info["cover_path"], tracks=tracks)


class GridPage(QWidget):
    selected = pyqtSignal(object)
    menu = pyqtSignal(object, object)

    def __init__(self, shelf, title, placeholder, kind, *, tall=False):
        super().__init__()
        self.title = title
        self.kind = kind
        self.data = []
        self.request = PageQuery(self)
        self.header = SectionHeader(title, kind=kind)
        root = section_layout(self)
        root.addWidget(self.header)
        self.filter = QLineEdit(placeholderText=placeholder, objectName="LunarLibraryFilter")
        _ui.field(self.filter, placeholder)
        self.filter.setClearButtonEnabled(True)
        self.filter.textChanged.connect(self.render)
        self.filter_controls = QHBoxLayout()
        self.filter_controls.addWidget(self.filter, 1)
        root.addLayout(self.filter_controls)
        self.empty = QLabel("Загрузка…", objectName="EmptyState")
        root.addWidget(self.empty)
        self.items = EntryView(
            shelf, cards=True,
            tall=tall or kind == "artists",
            cell_width=220 if kind == "artists" else 190 if tall else 226
        )
        if kind == "albums":
            self.items.lunar_albums_grid = True
            self.header.album_banner = True
            self.header.row.addSpacing(180)
        if kind == "genres":
            self.items.lunar_genres_grid = True

        self.items.opened.connect(lambda entry: self.selected.emit(entry.key))
        self.items.menu.connect(self.menu)
        root.addWidget(self.items, 1)

        self.collection_ready = False
        self.collection_error = False

        if kind in ("artists", "albums", "genres"):
            install_cat(self, root, kind)

    def refresh(self, reader):
        self.reader = reader
        self.collection_ready = False
        show_collection_cat(self, False, self.items)
        if hasattr(self,"cat"):
            self.cat_ready = False
            self.cat.hide()
            self.items.show()
            self.empty.setText("Загрузка…")
            self.empty.show()

        self.request.load(reader,self.loaded)

    def loaded(self, data, error):
        self.collection_ready = True
        self.collection_error = bool(error)
        if hasattr(self,"cat"):
            self.cat_ready = True
            self.cat_error = bool(error)

        self.data = data or []
        self.render()
        if error:
            self.empty.setText(f"Не удалось загрузить раздел. {error}")

    def render(self):
        query = self.filter.text().strip().casefold()
        shown = [entry for entry in self.data if query in (entry.title + " " + entry.subtitle).casefold()]
        self.items.entries(shown)
        if hasattr(self, "random_album_button"):
            self.random_album_button.setEnabled(self.collection_ready and not self.collection_error and any(e.album_count for e in shown))
        self.header.caption.setText(f"Найдено {len(shown)} из {len(self.data)}" if query else f"В медиатеке · {len(self.data)}")
        if self.kind == "albums" and not query:
            self.header.caption.setText(f"В медиатеке · {len(self.data)}")
        _ui.set_text(self.empty, 'setText', "Ничего не найдено. Измените запрос." if query else "Раздел пока пуст.")
        self.empty.setVisible(not shown)

        show_collection_cat(
            self,
            self.collection_ready
            and not self.collection_error
            and not self.data
            and not query,
            self.items
        )

        if hasattr(self,"cat"):
            show_cat = (
                self.cat_ready
                and not self.cat_error
                and not self.data
                and not query
            )

            self.cat.setVisible(show_cat)
            self.items.setVisible(not show_cat)

            if show_cat:
                self.empty.hide()
                _ui.set_text(self.header.caption, 'setText', "Твоя музыка. Твои правила.")


class TimelinePage(QWidget):
    track_activated = pyqtSignal(str)
    artist_clicked = pyqtSignal(str)

    def __init__(self, shelf, reader):
        super().__init__()

        self.reader = reader
        self.request = PageQuery(self)
        self.period = "all"
        self.buttons = {}

        root = section_layout(self)

        self.header = SectionHeader(
            "История", "Твоя музыкальная хронология", "history"
        )
        self.header.actions.addWidget(
            action("Обновить", "history", self.refresh)
        )
        root.addWidget(self.header)

        controls = QHBoxLayout()
        controls.setSpacing(8)

        for key, label in (
            ("today", "Сегодня"),
            ("yesterday", "Вчера"),
            ("week", "Неделя"),
            ("month", "Месяц"),
            ("all", "Всё время"),
        ):
            button = action(
                label, "history",
                lambda selected=key: self.select_period(selected)
            )
            button.setCheckable(True)
            button.setChecked(key == self.period)
            self.buttons[key] = button
            controls.addWidget(button)

        controls.addStretch()
        root.addLayout(controls)

        self.empty = _ui.bind(QLabel(
            "За выбранный период нет прослушиваний",
            objectName="EmptyState"
        ), "За выбранный период нет прослушиваний")
        root.addWidget(self.empty)

        self.items = EntryView(shelf)
        self.items.opened.connect(
            lambda entry: self.track_activated.emit(entry.key)
        )
        root.addWidget(self.items, 1)
        install_cat(self, root, "history")

    def select_period(self, period):
        self.period = period

        for key, button in self.buttons.items():
            button.setChecked(key == period)

        self.refresh()

    def refresh(self):
        show_collection_cat(self, False, self.items)
        period = self.period
        self.request.load(
            lambda: self.reader(period),
            self._loaded
        )

    def _loaded(self, result, error):
        entries, caption = result or ([], "")

        self.items.entries(entries)
        self.header.caption.setText(
            caption or "Твоя музыкальная хронология"
        )

        self.empty.setText(
            f"Не удалось открыть историю. {error}"
            if error else
            "За выбранный период нет прослушиваний"
        )
        self.empty.setVisible(not entries)

        show_collection_cat(
            self,
            not error and not entries,
            self.items
        )


# LUNAR_SEARCH_REFINEMENT
class SearchPage(QWidget):
    opened = pyqtSignal(object)
    menu = pyqtSignal(object, object)
    favorite = pyqtSignal(object)
    query_requested = pyqtSignal(str)

    sections = {
        "tracks": "Композиции",
        "artists": "Исполнители",
        "albums": "Альбомы",
        "genres": "Жанры",
        "playlist": "Плейлисты",
    }

    def __init__(self, shelf, reader):
        super().__init__()

        from PyQt6.QtWidgets import QPushButton
        from PyQt6.QtCore import QSettings

        self.reader = reader
        self.request = PageQuery(self)
        self.query = ""
        self.groups = {}
        self.section = ""

        import os
        profile = os.environ.get("LOCALMUSIC_PROFILE_DIR")
        self.history_store = (QSettings(os.path.join(profile, "search.ini"), QSettings.Format.IniFormat)
                              if profile else QSettings("Lunar", "MusicLocalSearch"))

        saved = self.history_store.value(
            "recent_queries", []
        )

        self.recent = (
            [saved] if isinstance(saved, str)
            else list(saved or [])
        )[:10]

        root = section_layout(self)

        self.header = SectionHeader(
            "Поиск",
            "Открой свою музыкальную вселенную.",
            "search"
        )

        self.header.setMinimumHeight(138)
        self.header._ink_strength = 0.38

        self.header.title.setStyleSheet(
            "font-size:36px;"
            "font-weight:650;"
            "background:transparent;"
        )

        root.addWidget(self.header)

        self.buttons = {}
        controls = QHBoxLayout()
        controls.setSpacing(6)

        self.pill_style = """
            QPushButton {
                background:#19191d;
                color:#b8b8c0;
                border:1px solid #303036;
                border-radius:16px;
                padding:7px 12px;
                font-size:12px;
            }
            QPushButton:hover {
                background:#403824;
                color:#ffdf00;
                border-color:#c6a52e;
            }
            QPushButton:checked {
                background:#ffdf00;
                color:#111114;
                border-color:#ffdf00;
                font-weight:600;
            }
            QPushButton:pressed {
                background:#c6a52e;
                color:#111114;
            }
        """

        for key, name in {
            "": "Все", **self.sections
        }.items():
            button = _ui.bind(QPushButton(name), name)
            button.setCheckable(True)
            button.setStyleSheet(self.pill_style)

            button.clicked.connect(
                lambda checked=False, selected=key:
                self.select_section(selected)
            )

            self.buttons[key] = button
            controls.addWidget(button)

        controls.addStretch()
        root.addLayout(controls)

        self.best_panel = QWidget()
        best_layout = QVBoxLayout(self.best_panel)
        best_layout.setContentsMargins(0, 0, 0, 0)
        best_layout.setSpacing(5)

        self.best_label = _ui.bind(QLabel("Лучшее совпадение"), "Лучшее совпадение")
        self.best_label.setStyleSheet(
            "color:#c6a52e;font-size:12px;"
        )

        best_layout.addWidget(self.best_label)

        self.best_button = QPushButton()
        self.best_button.setMinimumHeight(68)

        self.best_button.setStyleSheet("""
            QPushButton {
                background:#201e19;
                border:1px solid #51472a;
                border-radius:12px;
                padding:12px 18px;
                text-align:left;
                color:#ffdf00;
                font-size:16px;
                font-weight:600;
            }
            QPushButton:hover {
                background:#302b20;
                border-color:#c6a52e;
            }
            QPushButton:pressed {
                background:#403824;
            }
        """)

        self.best_entry = None
        self.best_button.clicked.connect(self.open_best)
        best_layout.addWidget(self.best_button)
        from .visuals import ClickableElidedLabel
        self.best_artist = ClickableElidedLabel(compact=True)
        self.best_artist.clicked.connect(lambda: self.items.artist_clicked.emit(self.best_artist.full_text()))
        best_layout.addWidget(self.best_artist)
        root.addWidget(self.best_panel)
        self.best_panel.hide()

        self.empty = _ui.bind(QLabel(
            "Введите поисковый запрос",
            objectName="EmptyState"
        ), "Введите поисковый запрос")

        self.empty.setWordWrap(True)
        root.addWidget(self.empty)

        self.items = EntryView(shelf)
        self.items.opened.connect(self._open)
        self.items.menu.connect(self.menu)
        self.items.favorite.connect(self.favorite)
        root.addWidget(self.items, 1)

        self.collection_ready = False
        self.collection_error = False

        install_cat(self, root, "search")

        from .lunar_cat import collection_cat

        self.welcome_cat = collection_cat(
            "search_welcome"
        )

        root.addWidget(self.welcome_cat, 1)

        self.history_panel = QWidget()
        history_layout = QVBoxLayout(self.history_panel)
        history_layout.setContentsMargins(0, 0, 0, 0)

        history_header = QHBoxLayout()
        history_header.addWidget(
            _ui.bind(QLabel("Недавние запросы"), "Недавние запросы")
        )
        history_header.addStretch()

        clear = _ui.bind(QPushButton("Очистить"), "Очистить")
        clear.setStyleSheet(self.pill_style)
        clear.clicked.connect(self.clear_history)

        history_header.addWidget(clear)
        history_layout.addLayout(history_header)

        self.history_rows = QVBoxLayout()
        history_layout.addLayout(self.history_rows)

        root.addWidget(self.history_panel)

        self.history_timer = QTimer(self)
        self.history_timer.setSingleShot(True)
        self.history_timer.setInterval(1500)
        self.history_timer.timeout.connect(
            self.remember_query
        )

        self.refresh_history()
        self.select_section("")

    def refresh_history(self):
        from PyQt6.QtWidgets import QPushButton

        while self.history_rows.count():
            item = self.history_rows.takeAt(0)
            layout = item.layout()

            if layout:
                while layout.count():
                    child = layout.takeAt(0)
                    if child.widget():
                        child.widget().deleteLater()

                layout.deleteLater()

        for start in range(0, len(self.recent), 4):
            row = QHBoxLayout()

            for query in self.recent[start:start + 4]:
                button = QPushButton(
                    query if len(query) <= 24
                    else query[:21] + "..."
                )

                button.setToolTip(query)
                button.setStyleSheet(self.pill_style)

                button.clicked.connect(
                    lambda checked=False, q=query:
                    self.query_requested.emit(q)
                )

                row.addWidget(button)

            row.addStretch()
            self.history_rows.addLayout(row)

        self.history_panel.setVisible(
            not self.query and bool(self.recent)
        )

    def remember_query(self):
        if not self.query or self.collection_error:
            return

        if not any(self.groups.values()):
            return

        query = self.query.strip()[:200]

        if not query:
            return

        self.recent = [
            value for value in self.recent
            if value.casefold() != query.casefold()
        ]

        self.recent.insert(0, query)
        self.recent = self.recent[:10]

        self.history_store.setValue(
            "recent_queries", self.recent
        )

        self.refresh_history()

    def clear_history(self):
        self.history_timer.stop()
        self.recent = []
        self.history_store.remove("recent_queries")
        self.refresh_history()

    def select_section(self, section):
        self.section = section

        for key, button in self.buttons.items():
            button.setChecked(key == section)

        self.render()

    def search(self, query):
        query = str(query or "").strip()

        if self.query == query and self.groups:
            return

        self.history_timer.stop()
        self.collection_ready = False
        self.collection_error = False
        self.query = query
        self.groups = {}

        self.select_section("")

        if query:
            _ui.set_text(self.empty, 'setText', "Ищем в локальной медиатеке...")

            self.request.load(
                lambda: self.reader(query),
                self.loaded
            )
        else:
            self.request.active = None

    def loaded(self, groups, error):
        self.collection_ready = True
        self.collection_error = bool(error)
        self.groups = groups or {}
        self.render()

        if error:
            self.empty.setText(
                f"Не удалось выполнить поиск. {error}"
            )
        elif self.query and any(self.groups.values()):
            self.history_timer.start()

    def best_match(self):
        import unicodedata

        def normalize(value):
            return " ".join(
                unicodedata.normalize(
                    "NFKC", str(value or "")
                ).casefold().replace("ё", "е").split()
            )

        needle = normalize(self.query)
        candidates = []

        priority = {
            "artists": 0,
            "tracks": 1,
            "albums": 2,
            "playlist": 3,
            "genres": 4,
        }

        for key, entries in self.groups.items():
            for entry in entries[:5]:
                title = normalize(entry.title)

                if title == needle:
                    score = 0
                elif title.startswith(needle):
                    score = 1
                elif needle in title:
                    score = 2
                else:
                    continue

                candidates.append((
                    score,
                    priority.get(key, 9),
                    title,
                    entry
                ))

        if not candidates:
            return None

        return min(
            candidates,
            key=lambda row: row[:3]
        )[3]

    def open_best(self):
        if self.best_entry is not None:
            self.remember_query()
            self.opened.emit(self.best_entry)

    def render(self):
        results = []

        self.best_entry = (
            self.best_match()
            if self.query and not self.section
            else None
        )

        self.best_panel.setVisible(
            self.best_entry is not None
        )

        if self.best_entry is not None:
            entry = self.best_entry

            self.best_button.setText(
                entry.title if entry.track else entry.title + "\n" + entry.subtitle
            )
            self.best_artist.setVisible(bool(entry.track))
            self.best_artist.setText(entry.subtitle)

        for key, label in self.sections.items():
            entries = self.groups.get(key, [])

            self.buttons[key].setText(
                f"{label} · {len(entries)}"
                if entries else label
            )

            if not entries:
                continue

            if self.section and self.section != key:
                continue

            results.append(
                Entry(
                    key,
                    f"{label} · {len(entries)}",
                    heading=True
                )
            )

            preview = 3 if key == "tracks" else 2

            results.extend(
                entries if self.section
                else entries[:preview]
            )

            if not self.section and len(entries) > preview:
                results.append(
                    Entry(
                        ("expand", key),
                        f"Все результаты · {label}",
                        kind="more"
                    )
                )

        self.items.entries(results, self.query)

        _ui.set_text(self.empty, 'setText', "Ничего не найдено. Попробуйте сократить запрос."
            if self.query
            else "Введите поисковый запрос")

        self.empty.setVisible(not results)

        show_collection_cat(
            self,
            self.collection_ready
            and not self.collection_error
            and bool(self.query)
            and not results,
            self.items
        )

        welcome = not self.query

        self.welcome_cat.setVisible(welcome)

        self.history_panel.setVisible(
            welcome and bool(self.recent)
        )

        for button in self.buttons.values():
            button.setVisible(not welcome)

        if welcome:
            self.collection_cat.hide()
            self.empty.hide()
            self.items.hide()

    def _open(self, entry):
        if (
            isinstance(entry.key, tuple)
            and len(entry.key) == 2
            and entry.key[0] == "expand"
        ):
            self.select_section(entry.key[1])
        else:
            self.remember_query()
            self.opened.emit(entry)


class LibraryPlaylists(QWidget):
    create_requested = pyqtSignal()
    rename_requested = pyqtSignal()
    delete_requested = pyqtSignal()
    remove_requested = pyqtSignal()
    move_requested = pyqtSignal(int)
    play_requested = pyqtSignal(int)
    shuffle_requested = pyqtSignal()

    def __init__(self, shelf, connect):
        super().__init__()
        self._connect = connect
        self.playlist_id = ""
        self.name = ""
        self.tracks = []
        self.query = PageQuery(self)
        self.grid = GridPage(shelf, "Плейлисты", "Найти плейлист", "playlist")

        self.grid.items.lunar_playlists_grid = True
        self.grid.header.setMinimumHeight(170)

        self.grid.cat = LunarCat(
            button_text="+ Создать первый плейлист",
            callback=self.create_requested.emit
        )

        self.grid.layout().addWidget(self.grid.cat,1)
        self.grid.cat.hide()

        self.grid.cat_ready = False
        self.grid.cat_error = False

        self.grid.header.actions.addWidget(action("Новый плейлист", "playlist", self.create_requested.emit, primary=True))
        self.grid.selected.connect(lambda value: self.refresh(value))
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        root.addWidget(self.stack)
        self.stack.addWidget(self.grid)
        detail = QWidget()
        layout = section_layout(detail)
        self.header = SectionHeader("", kind="playlist")
        self.header.actions.addWidget(action("К плейлистам", "previous", self.browse))
        self.shuffle_button = action("Перемешать", "shuffle", self.shuffle_requested.emit)
        self.play_button = action("Слушать", "play", lambda: self.play_requested.emit(-1), primary=True)
        self.header.actions.addWidget(self.shuffle_button)
        self.header.actions.addWidget(self.play_button)
        layout.addWidget(self.header)
        controls = QHBoxLayout()
        controls.addWidget(action("Переименовать", "playlist", self.rename_requested.emit))
        controls.addWidget(action("Удалить плейлист", "playlist", self.delete_requested.emit))
        controls.addStretch()
        self.up = action("Выше", "previous", lambda: self.move_requested.emit(-1))
        self.down = action("Ниже", "next", lambda: self.move_requested.emit(1))
        self.remove = action("Убрать трек", "tracks", self.remove_requested.emit)
        for button in (self.up, self.down, self.remove):
            controls.addWidget(button)
        layout.addLayout(controls)
        self.items = EntryView(shelf)
        self.items.opened.connect(lambda entry: self.play_requested.emit(entry.key))
        self.items.selectionModel().currentChanged.connect(self._selection)
        self.empty = _ui.bind(QLabel("Добавляйте композиции через меню трека", objectName="EmptyState"), "Добавляйте композиции через меню трека")
        layout.addWidget(self.empty)
        layout.addWidget(self.items, 1)
        install_cat(
            self, layout, "playlist_detail"
        )
        self.stack.addWidget(detail)
        self.detail = detail
        self.play_button.setEnabled(False)
        self.shuffle_button.setEnabled(False)
        self._selection()

    def selected_playlist(self):
        return self.playlist_id, self.name

    def selected_media(self):
        row = self.items.currentIndex().row()
        return self.tracks[row][0] if 0 <= row < len(self.tracks) else ""

    def _list(self):
        with closing(self._connect()) as db:
            return [Entry(key, name, track_count(count), kind="playlist") for key, name, count in playlists.list_playlists(db)]

    def browse(self):
        self.playlist_id = self.name = ""
        self.query.active = None
        self.stack.setCurrentWidget(self.grid)
        self.grid.refresh(self._list)

    def refresh(self, playlist_id="", media_id=""):
        show_collection_cat(self, False, self.items)
        key = playlist_id or self.playlist_id
        if not key:
            self.browse()
            return
        if key != self.playlist_id:
            self.name = ""
            self.tracks = []
            self.items.entries([])
            _ui.set_text(self.header.title, 'setText', "Плейлист")
            _ui.set_text(self.header.caption, 'setText', "Загружаем композиции…")
            self.play_button.setEnabled(False)
            self.shuffle_button.setEnabled(False)
        self.playlist_id = key
        self.stack.setCurrentWidget(self.detail)

        def read():
            with closing(self._connect()) as db:
                name = next((name for value, name, _ in playlists.list_playlists(db) if value == key), None)
                return name, playlists.playlist_tracks(db, key) if name is not None else []

        self.query.load(read, lambda data, error: self._loaded(data, error, media_id))

    def _loaded(self, data, error, selected):
        if error:
            self.empty.setText(f"Не удалось открыть плейлист. {error}")
            self.empty.show()
            return
        self.name, self.tracks = data
        if self.name is None:
            self.browse()
            return
        _ui.unbind_text(self.header.title, self.name)
        self.header.set_art(motif("playlist", self.playlist_id, 72))
        available = sum(track is not None for _, _, _, track in self.tracks)
        self.play_button.setEnabled(bool(available))
        self.shuffle_button.setEnabled(bool(available))
        self.header.caption.setText(f"{track_count(len(self.tracks))} · доступно {available}")
        self.items.entries([
            track_entry(track, i, detail=f"{i + 1:02} · {track['album']}") if track else
            Entry(i, title, f"{i + 1:02} · {artist} · Файл недоступен", kind="playlist")
            for i, (_, title, artist, track) in enumerate(self.tracks)
        ])
        _ui.set_text(self.empty, 'setText', "Добавляйте композиции через меню трека")
        self.empty.setVisible(not self.tracks)

        show_collection_cat(
            self, not self.tracks, self.items
        )
        for i, (reference, _, _, _) in enumerate(self.tracks):
            if reference == selected:
                self.items.setCurrentIndex(self.items.entry_model.index(i))
                break
        self._selection()

    def _selection(self, *_):
        row = self.items.currentIndex().row()
        self.remove.setEnabled(row >= 0)
        self.up.setEnabled(row > 0)
        self.down.setEnabled(0 <= row < len(self.tracks) - 1)
