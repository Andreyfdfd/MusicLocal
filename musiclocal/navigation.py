
"""Lunar route stack and fullscreen controller."""

from dataclasses import dataclass, field
from functools import wraps

from PyQt6.QtCore import QTimer, QSignalBlocker, Qt
from PyQt6.QtWidgets import QApplication


@dataclass
class Route:
    name: str
    args: tuple = ()
    kwargs: dict = field(default_factory=dict)
    state: dict = field(default_factory=dict)

    @property
    def key(self):
        return self.name, repr(self.args), repr(self.kwargs)


class RouteStack:

    def __init__(self):
        self.routes = [Route("show_home")]

    @property
    def current(self):
        return self.routes[-1]

    def visit(self, route):
        if route.name == "show_home":
            self.routes = [route]
            return

        # LUNAR_NAVIGATION_11
        # Sidebar sections are independent root destinations.
        root_sections = {
            "show_library",
            "show_artists",
            "show_genres",
            "show_albums",
            "show_favorites",
            "show_history",
            "show_playlists",
            "show_yearly_recap",
            "show_search",
            "show_settings",
            "search_now",
        }

        if route.name in root_sections:
            self.routes = [self.routes[0], route]
            return

        if route.key == self.current.key:
            return

        for index in range(len(self.routes)-1, -1, -1):
            if self.routes[index].key == route.key:
                self.routes = self.routes[:index+1]
                return

        self.routes.append(route)

    def back(self):
        if len(self.routes) > 1:
            self.routes.pop()
        return self.current


class LunarNavigation:

    def __init__(self, window):
        self.window = window
        self.stack = RouteStack()
        self.restoring = False
        self.depth = 0
        self.generation = 0
        self.normal_state = None

    def page(self):
        w = self.window
        page = w.stack.currentWidget()

        if page is getattr(w, "playlists_page", None):
            if page.stack.currentWidget() is page.grid:
                return page.grid

        return page

    def view(self, page):
        return (
            getattr(page, "track_list", None)
            or getattr(page, "items", None)
        )

    def capture(self):
        page = self.page()

        if page is None:
            return {}

        state = {}

        for name in ("local_search", "filter"):
            widget = getattr(page, name, None)
            if widget is not None:
                state[name] = widget.text()

        for name in ("sort", "genre_combo", "period_combo"):
            widget = getattr(page, name, None)
            if widget is not None and hasattr(widget, "currentIndex"):
                state[name] = widget.currentIndex()

        for name in ("reverse", "section"):
            if hasattr(page, name):
                state[name] = getattr(page, name)

        if page is getattr(self.window, "search_page", None):
            state["query"] = page.query

        if page is getattr(self.window, "album_grid", None):
            state["album_sort"] = self.window.album_sort.currentIndex()
            state["album_reverse"] = self.window.album_reverse

        view = self.view(page)

        if view is not None:
            state["scroll"] = view.verticalScrollBar().value()
            state["row"] = view.currentIndex().row()

        return state

    def restore(self, state):
        page = self.page()

        if page is None:
            return

        changed = False

        for name in ("local_search", "filter"):
            widget = getattr(page, name, None)
            if widget is not None and name in state:
                if widget.text() != state[name]:
                    with QSignalBlocker(widget):
                        widget.setText(state[name])
                    changed = True

        for name in ("sort", "genre_combo", "period_combo"):
            widget = getattr(page, name, None)

            if widget is not None and name in state:
                index = state[name]

                if 0 <= index < widget.count():
                    if widget.currentIndex() != index:
                        with QSignalBlocker(widget):
                            widget.setCurrentIndex(index)
                        changed = True

        if "reverse" in state and hasattr(page, "reverse"):
            if page.reverse != state["reverse"]:
                page.reverse = state["reverse"]
                changed = True

        if "section" in state and hasattr(page, "section"):
            page.section = state["section"]
            changed = True

        if changed:
            if hasattr(page, "local_search"):
                page.refresh()
            elif hasattr(page, "render"):
                page.render()

        view = self.view(page)

        if view is None:
            return

        token = self.generation

        def restore_position():
            if token != self.generation or self.page() is not page:
                return

            model = view.model()
            row = state.get("row", -1)

            if model is not None and 0 <= row < model.rowCount():
                view.setCurrentIndex(model.index(row, 0))

            view.verticalScrollBar().setValue(
                state.get("scroll", 0)
            )

        # Allow asynchronous model loading to complete.
        for delay in (0, 100, 350, 800):
            QTimer.singleShot(delay, restore_position)

    def visit(self, name, args, kwargs, callback):
        if self.restoring or self.depth:
            return callback()

        if not self.window._lunar:
            return callback()

        previous = self.stack.current
        previous.state = self.capture()

        route = Route(name, tuple(args), dict(kwargs))

        # Editing a search query updates the current search
        # route instead of adding a new history entry.
        if name == "search_now":
            if previous.name == "search_now":
                previous.args = route.args
                previous.kwargs = route.kwargs
                self.generation += 1
                return callback()

        self.depth += 1
        self.generation += 1

        try:
            result = callback()
        finally:
            self.depth -= 1

        if name == "show_search":
            route = Route(
                "search_now",
                (self.window.search_page.query,)
            )

        self.stack.visit(route)

        return result

    def back(self):
        if self.restoring or self.depth:
            return

        self.generation += 1
        route = self.stack.back()

        self.restoring = True

        try:
            if route.name == "search_now":
                query = route.state.get(
                    "query",
                    route.args[0] if route.args else ""
                )
                self.window.search_now(query)

            else:
                if route.name == "show_albums":
                    w = self.window
                    if "album_sort" in route.state:
                        with QSignalBlocker(w.album_sort):
                            w.album_sort.setCurrentIndex(
                                route.state["album_sort"]
                            )
                    if "album_reverse" in route.state:
                        w.album_reverse = route.state["album_reverse"]

                getattr(self.window, route.name)(
                    *route.args, **route.kwargs
                )

            self.restore(route.state)

        finally:
            self.restoring = False

    def toggle_fullscreen(self):
        w = self.window

        if w.isFullScreen():
            self.exit_fullscreen()
            return

        self.normal_state = w.windowState()
        w.showFullScreen()

    def exit_fullscreen(self):
        w = self.window

        if not w.isFullScreen():
            return False

        if (
            self.normal_state is not None
            and self.normal_state & Qt.WindowState.WindowMaximized
        ):
            w.showMaximized()
        else:
            w.showNormal()

        return True

    def escape(self):
        if self.exit_fullscreen():
            return

        self.back()


def navigable(method):
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        nav = getattr(self, "_lunar_navigation", None)

        if nav is None:
            return method(self, *args, **kwargs)

        return nav.visit(
            method.__name__,
            args,
            kwargs,
            lambda: method(self, *args, **kwargs)
        )

    return wrapped
