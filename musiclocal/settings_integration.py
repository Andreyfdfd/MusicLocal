"""Integration of Lunar Settings with MainWindow."""

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtCore import QUrl
from PyQt6.QtWidgets import (
    QLabel,QWidget,QApplication
)

from .preferences import Preferences
from .localization import Localization
from .settings_page import SettingsPage
from .navigation import navigable


NAVIGATION = {
    "btn_home":"nav.home",
    "btn_tracks":"nav.tracks",
    "btn_collection":"nav.albums",
    "btn_artists":"nav.artists",
    "btn_genres":"nav.genres",
    "btn_favorites":"nav.favorites",
    "btn_playlists":"nav.playlists",
    "btn_history":"nav.history",
    "btn_search":"nav.search",
    "btn_yearly":"nav.recap",
    "btn_settings":"nav.settings"
}


class IntegratedSettingsPage(SettingsPage):

    def sync_stardust(self):
        # MainWindow already owns the original
        # Stardust layer. Never duplicate it.
        if hasattr(self,"dust"):
            self.dust.timer.stop()
            self.dust.hide()


def install_sidebar(sidebar):
    if hasattr(sidebar,"btn_settings"):
        return

    button = sidebar._make_button(
        "folder","Настройки"
    )

    button.setObjectName("LunarSettingsButton")

    # Use a neutral settings glyph until the
    # shared icon library receives its gear icon.
    from PyQt6.QtGui import (
        QIcon,QPixmap,QPainter,QColor,QPen
    )
    from PyQt6.QtCore import QPointF
    import math

    def gear(checked=False):
        pixmap = QPixmap(40,40)
        pixmap.fill(Qt.GlobalColor.transparent)

        p = QPainter(pixmap)

        try:
            p.setRenderHint(
                QPainter.RenderHint.Antialiasing
            )

            color = QColor(
                "#d4b52c" if checked
                else "#a8a8b0"
            )

            pen = QPen(color,2.5)
            pen.setCapStyle(
                Qt.PenCapStyle.RoundCap
            )

            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)

            p.drawEllipse(
                QPointF(20,20),10,10
            )

            p.drawEllipse(
                QPointF(20,20),4,4
            )

            for i in range(8):
                angle = i*math.pi/4

                p.drawLine(
                    QPointF(
                        20+11*math.cos(angle),
                        20+11*math.sin(angle)
                    ),
                    QPointF(
                        20+15*math.cos(angle),
                        20+15*math.sin(angle)
                    )
                )

        finally:
            p.end()

        return QIcon(pixmap)

    button.setIcon(gear())

    button.toggled.connect(
        lambda checked:button.setIcon(
            gear(checked)
        )
    )

    sidebar.btn_settings = button

    layout = sidebar.layout()

    position = layout.indexOf(
        sidebar.btn_yearly
    )

    if position < 0:
        layout.addWidget(button)
    else:
        layout.insertWidget(
            position+1,button
        )

    original = sidebar.set_active

    def set_active(active):
        button.blockSignals(True)

        try:
            button.setAutoExclusive(False)

            button.setChecked(
                active is button
            )

            button.setAutoExclusive(True)

        finally:
            button.blockSignals(False)

        original(active)

        button.setIcon(
            gear(active is button)
        )

    sidebar.set_active = set_active


def install(window):
    if hasattr(window,"settings_page"):
        return

    window.lunar_preferences = Preferences(
        window.settings
    )

    window.lunar_locale = Localization(
        window.lunar_preferences
    )

    install_sidebar(window.sidebar)

    page = IntegratedSettingsPage(
        window.lunar_preferences
    )

    window.settings_page = page

    window.stack.addWidget(page)

    window.sidebar.btn_settings.clicked.connect(
        window.show_settings
    )

    page.preference_changed.connect(
        lambda key,value:
            preference_changed(window,key,value)
    )

    page.action_requested.connect(
        lambda action:
            perform_action(window,action)
    )

    apply_navigation_language(window)
    shortcut = getattr(window, "_lunar_search_shortcut", None)
    if shortcut is not None:
        shortcut.setEnabled(window.settings.get("keyboard_shortcuts", True))


@navigable
def show_settings(self):
    self.settings_page.refresh()

    self.stack.setCurrentWidget(
        self.settings_page
    )

    self.sidebar.set_active(
        self.sidebar.btn_settings
    )


def apply_navigation_language(window):
    locale = window.lunar_locale
    from .ui_language import set_language
    set_language(locale.language)

    for name,key in NAVIGATION.items():
        button = getattr(
            window.sidebar,name,None
        )

        if button is None:
            continue

        value = locale.tr(key)

        button.setText(value)
        button.setToolTip(value)
        button.setAccessibleName(value)

    captions = {
        "МЕДИАТЕКА":("МЕДИАТЕКА","LIBRARY"),
        "LIBRARY":("МЕДИАТЕКА","LIBRARY"),
        "ПРОСЛУШИВАНИЕ":(
            "ПРОСЛУШИВАНИЕ","LISTENING"
        ),
        "LISTENING":(
            "ПРОСЛУШИВАНИЕ","LISTENING"
        ),
        "НАСТРОЙКИ":("НАСТРОЙКИ","SETTINGS"),
        "SETTINGS":("НАСТРОЙКИ","SETTINGS")
    }

    language = locale.language

    for label in window.sidebar.findChildren(QLabel):
        if label.objectName() != "SidebarCaption":
            continue

        pair = captions.get(label.text())

        if pair:
            label.setText(
                pair[1 if language == "en" else 0]
            )


def preference_changed(window,key,value):
    # Preferences shares MainWindow's actual
    # profile dictionary. No second JSON store.
    window.settings[key] = value

    window._settings_timer.start()

    if key == "language":
        apply_navigation_language(window)

    elif key == "keyboard_shortcuts":
        shortcut = getattr(window, "_lunar_search_shortcut", None)
        if shortcut is not None:
            shortcut.setEnabled(value)

    elif key == "lunar_motion":
        window._set_lunar_motion(value)

    elif key in ("lunar_waves", "lunar_stardust", "lunar_touch_effects", "lunar_cat_animation", "lunar_cat_interaction"):
        from .visual_preferences import apply_visual_preferences
        apply_visual_preferences(window)


def perform_action(window,action):
    if action == "github":
        QDesktopServices.openUrl(
            QUrl(
                "https://github.com/"
                "Andreyfdfd/MusicLocal"
            )
        )
        return

    if action == "cache":
        window.clear_lunar_memory_cache()
        return

    if action == "folders":
        window.choose_music_folder()
        return

    if action == "scan":
        window.start_scan()
        return

    # No destructive operations or downloads
    # before the corresponding implementation.
    window.statusBar().showMessage(
        window.settings_page.extra("planned"),
        4000
    )

# LUNAR_UPDATE_INTERFACE_524
from .update_interface import UpdateController, build_updates
_previous_update_install = install
def install(window):
    _previous_update_install(window)
    if not hasattr(window, 'lunar_update'):
        window.lunar_update = UpdateController(window)
IntegratedSettingsPage.build_updates = build_updates
