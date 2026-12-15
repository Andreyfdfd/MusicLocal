"""Lunar Flow collection pages with asynchronous queries and virtual views."""

from contextlib import closing

from PyQt6.QtCore import QObject, QThreadPool, QTimer, pyqtSignal
from PyQt6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QLineEdit, QStackedWidget, QVBoxLayout, QWidget

from . import playlists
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
            if self.active is task:
                self.active = None
                receive(data, error)

        task.signals.finished.connect(finish)
        QThreadPool.globalInstance().start(task, 1)


class TrackView(EntryView):
    track_clicked = pyqtSignal(int)
    favorite_changed = pyqtSignal(int, bool)
    artist_clicked = pyqtSignal(str)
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
        self.local_search = QLineEdit(placeholderText="Найти в композициях", objectName="LunarLibraryFilter")
        self.local_search.setClearButtonEnabled(True)
        self.sort = QComboBox(objectName="LunarLibrarySelect")
        self.sort.addItems(("Название", "Исполнитель", "Альбом", "Жанр", "Год", "Длительность",
                            "Время прослушивания", "Размер файла", "Изменение файла"))
        self.sort.setAccessibleName("Сортировка")
        self.reverse = False
        self.direction = action("По возрастанию", "next", self._change_direction)
        self.genre_combo = QComboBox(objectName="LunarLibrarySelect")
        self.genre_combo.setAccessibleName("Поджанр")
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
        self._available(False)

    def _available(self, enabled):
        self.play_button.setEnabled(enabled)
        self.shuffle_button.setEnabled(enabled)

    def _change_direction(self):
        self.reverse = not self.reverse
        self.direction.setText("По убыванию" if self.reverse else "По возрастанию")
        self.refresh()

    def configure(self, reader, *, title=None, caption="", art="", genres=(), tracks=None):
        self.reader = reader
        self.delay.stop()
        self._stale = False
        if title is not None:
            self.title.setText(title)
            if self.kind in ("artists", "genres"):
                self.header.set_art(motif(self.kind, title, 76))
        self.header.caption.setText(caption)
        self.base_caption = caption
        self.local_search.blockSignals(True)
        self.local_search.clear()
        self.local_search.blockSignals(False)
        self.genre_combo.blockSignals(True)
        self.genre_combo.clear()
        if genres:
            self.genre_combo.addItem("Все поджанры", None)
            for name, tag, count in genres:
                self.genre_combo.addItem(f"{name} · {count}", tag)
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
        reader = self.reader
        query = self.local_search.text().strip()
        sort = self.sort.currentText()
        reverse = self.reverse
        genre = self.genre_combo.currentData()
        if clear:
            self.track_list.set_tracks([])
            self.results = self.tracks = []
            self._available(False)
        self.empty.setVisible(not self.results)
        self.empty.setText("Загружаем композиции…")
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
        if error:
            self.empty.setText(f"Не удалось загрузить композиции. {error}")
        elif query:
            self.empty.setText("Совпадений нет. Измените запрос.")
        elif self.kind == "favorites":
            self.empty.setText("Добавьте любимые композиции кнопкой с сердцем.")
        else:
            self.empty.setText("Здесь пока нет композиций.")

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

    def load(self, album_id):
        self.album_id = album_id
        self._available(False)
        self.track_list.set_tracks([])
        self.results = self.tracks = []
        self.header.caption.setText("Загружаем альбом…")
        self.album_query.load(lambda: (self.info(album_id), self.album_tracks(album_id)), self._album_loaded)

    def _album_loaded(self, result, error):
        self.base_caption = ""
        if error or not result or not result[0]:
            self._loaded([], error or "Альбом недоступен", "")
            return
        info, tracks = result
        album_id = self.album_id
        self.configure(lambda *_: self.album_tracks(album_id), title=info["album"],
                       caption=" · ".join(filter(None, (info["artist"], str(info["year"] or "")))),
                       art=info["cover_path"], tracks=tracks)


class GridPage(QWidget):
    selected = pyqtSignal(object)
    menu = pyqtSignal(object, object)

    def __init__(self, shelf, title, placeholder, kind, *, tall=False):
        super().__init__()
        self.title = title
        self.data = []
        self.request = PageQuery(self)
        self.header = SectionHeader(title, kind=kind)
        root = section_layout(self)
        root.addWidget(self.header)
        self.filter = QLineEdit(placeholderText=placeholder, objectName="LunarLibraryFilter")
        self.filter.setClearButtonEnabled(True)
        self.filter.textChanged.connect(self.render)
        root.addWidget(self.filter)
        self.empty = QLabel("Загрузка…", objectName="EmptyState")
        root.addWidget(self.empty)
        self.items = EntryView(shelf, cards=True, tall=tall, cell_width=190 if tall else 226)
        self.items.opened.connect(lambda entry: self.selected.emit(entry.key))
        self.items.menu.connect(self.menu)
        root.addWidget(self.items, 1)

    def refresh(self, reader):
        self.request.load(reader, self.loaded)

    def loaded(self, data, error):
        self.data = data or []
        self.render()
        if error:
            self.empty.setText(f"Не удалось загрузить раздел. {error}")

    def render(self):
        query = self.filter.text().strip().casefold()
        shown = [entry for entry in self.data if query in (entry.title + " " + entry.subtitle).casefold()]
        self.items.entries(shown)
        self.header.caption.setText(f"Найдено {len(shown)} из {len(self.data)}" if query else f"В медиатеке · {len(self.data)}")
        self.empty.setText("Ничего не найдено. Измените запрос." if query else "Раздел пока пуст.")
        self.empty.setVisible(not shown)


class TimelinePage(QWidget):
    track_activated = pyqtSignal(str)
    artist_clicked = pyqtSignal(str)

    def __init__(self, shelf, reader):
        super().__init__()
        self.reader = reader
        self.request = PageQuery(self)
        root = section_layout(self)
        self.header = SectionHeader("История", "Прослушивания по дням", "history")
        self.header.actions.addWidget(action("Обновить", "history", self.refresh))
        root.addWidget(self.header)
        self.empty = QLabel("История появится после начала прослушивания", objectName="EmptyState")
        root.addWidget(self.empty)
        self.items = EntryView(shelf)
        self.items.opened.connect(lambda entry: self.track_activated.emit(entry.key))
        root.addWidget(self.items, 1)

    def refresh(self):
        self.request.load(self.reader, self._loaded)

    def _loaded(self, result, error):
        entries, caption = result or ([], "")
        self.items.entries(entries)
        if caption:
            self.header.caption.setText(caption)
        self.empty.setVisible(not entries)
        if error:
            self.empty.setText(f"Не удалось открыть историю. {error}")


class SearchPage(QWidget):
    opened = pyqtSignal(object)
    menu = pyqtSignal(object, object)
    favorite = pyqtSignal(object)

    sections = {
        "tracks": "Композиции", "artists": "Исполнители", "albums": "Альбомы", "genres": "Жанры",
    }

    def __init__(self, shelf, reader):
        super().__init__()
        self.reader = reader
        self.request = PageQuery(self)
        self.query = ""
        self.groups = {}
        self.section = ""
        root = section_layout(self)
        self.header = SectionHeader("Поиск", "Композиции, исполнители, альбомы и жанры", "search")
        root.addWidget(self.header)
        self.buttons = {}
        controls = QHBoxLayout()
        for key, name in {"": "Всё", **self.sections}.items():
            button = action(name, key or "search", lambda selected=key: self.select_section(selected))
            button.setCheckable(True)
            self.buttons[key] = button
            controls.addWidget(button)
        controls.addStretch()
        root.addLayout(controls)
        self.empty = QLabel("Введите название, исполнителя, альбом или жанр", objectName="EmptyState")
        self.empty.setWordWrap(True)
        root.addWidget(self.empty)
        self.items = EntryView(shelf)
        self.items.opened.connect(self._open)
        self.items.menu.connect(self.menu)
        self.items.favorite.connect(self.favorite)
        root.addWidget(self.items, 1)
        self.select_section("")

    def select_section(self, section):
        self.section = section
        for key, button in self.buttons.items():
            button.setChecked(key == section)
        self.render()

    def search(self, query):
        if self.query == query and self.groups:
            return
        self.query = query
        self.groups = {}
        self.select_section("")
        if query:
            self.empty.setText("Ищем в локальной медиатеке…")
            self.request.load(lambda: self.reader(query), self.loaded)
        else:
            self.request.active = None

    def loaded(self, groups, error):
        self.groups = groups or {}
        self.render()
        if error:
            self.empty.setText(f"Не удалось выполнить поиск. {error}")

    def render(self):
        results = []
        for key, label in self.sections.items():
            entries = self.groups.get(key, [])
            self.buttons[key].setText(f"{label} · {len(entries)}" if entries else label)
            if not entries or (self.section and self.section != key):
                continue
            results.append(Entry(key, f"{label} · {len(entries)}", heading=True))
            preview = 3 if key == "tracks" else 2
            results.extend(entries if self.section else entries[:preview])
            if not self.section and len(entries) > preview:
                results.append(Entry(("expand", key), f"Все результаты · {label}", kind="more"))
        self.items.entries(results, self.query)
        self.empty.setText("Ничего не найдено. Попробуйте сократить запрос." if self.query else
                           "Введите название, исполнителя, альбом или жанр")
        self.empty.setVisible(not results)

    def _open(self, entry):
        if isinstance(entry.key, tuple) and len(entry.key) == 2 and entry.key[0] == "expand":
            self.select_section(entry.key[1])
        else:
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
        self.empty = QLabel("Добавляйте композиции через меню трека", objectName="EmptyState")
        layout.addWidget(self.empty)
        layout.addWidget(self.items, 1)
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
        key = playlist_id or self.playlist_id
        if not key:
            self.browse()
            return
        if key != self.playlist_id:
            self.name = ""
            self.tracks = []
            self.items.entries([])
            self.header.title.setText("Плейлист")
            self.header.caption.setText("Загружаем композиции…")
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
        self.header.title.setText(self.name)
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
        self.empty.setText("Добавляйте композиции через меню трека")
        self.empty.setVisible(not self.tracks)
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
