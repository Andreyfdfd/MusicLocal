"""Lunar Settings reusable preferences page."""

from PyQt6.QtCore import (
    Qt, QRectF, QSize, pyqtSignal
)

from PyQt6.QtGui import (
    QPainter, QColor
)

from PyQt6.QtWidgets import (
    QWidget, QFrame, QLabel, QPushButton,
    QAbstractButton, QComboBox,
    QVBoxLayout, QHBoxLayout,
    QScrollArea, QButtonGroup
)

from .lunar_flow import LunarHero
from .preferences import Preferences
from .localization import Localization, LANGUAGES


STYLE = """
QWidget#LunarSettings {
    background: #111114;
    color: #eeeeef;
}

QFrame#PreferenceRow {
    background: #19191d;
    border: 1px solid #25252a;
    border-radius: 10px;
}

QFrame#PreferenceRow:hover {
    border-color: #49412a;
    background: #1d1d21;
}

QLabel {
    background: transparent;
    border: none;
    color: #eeeeef;
    font-size: 14px;
}

QLabel#SettingsTitle {
    font-size: 40px;
    font-weight: 700;
}

QLabel#CategoryTitle {
    font-size: 24px;
    font-weight: 600;
}

QLabel#SettingsHint {
    color: #acaab6;
    font-size: 13px;
}

QLabel#SettingsEyebrow {
    color: #d4b52c;
    font-size: 11px;
    font-weight: 600;
}

QPushButton#CategoryButton {
    background: transparent;
    color: #b8b8c0;
    border: 1px solid transparent;
    border-radius: 8px;
    text-align: left;
    padding: 12px 14px;
    font-size: 14px;
}

QPushButton#CategoryButton:hover {
    background: #25252a;
    color: #eeeeef;
}

QPushButton#CategoryButton:checked {
    background: #302b1b;
    color: #e7ca5e;
    border-color: #514728;
}

QPushButton#SettingsAction {
    background: #25252a;
    color: #eeeeef;
    border: 1px solid #39393e;
    border-radius: 8px;
    padding: 10px 16px;
}

QPushButton#SettingsAction:hover {
    background: #302b1b;
    color: #e7ca5e;
    border-color: #78662b;
}

QComboBox {
    background: #25252a;
    color: #eeeeef;
    border: 1px solid #39393e;
    border-radius: 7px;
    padding: 8px 12px;
    min-width: 130px;
}

QComboBox:hover {
    border-color: #9a843b;
}

/* LUNAR_INTERACTION_STANDARD_10 */
QPushButton#CategoryButton:pressed:enabled, QPushButton#SettingsAction:pressed:enabled {
    background: #40371e; border-color: #78662b; color: #ffdf00;
}
QPushButton#CategoryButton:checked:hover:enabled { background: #302b1b; color: #ffdf00; }
QPushButton#CategoryButton:focus, QPushButton#SettingsAction:focus, QComboBox:focus { border-color: #ffdf00; }
QPushButton#CategoryButton:disabled, QPushButton#SettingsAction:disabled, QComboBox:disabled {
    background: #202024; color: #686871; border-color: #303036;
}
QComboBox QAbstractItemView {
    background: #19191d;
    color: #eeeeef;
    selection-background-color: #39311e;
    selection-color: #e7ca5e;
    border: 1px solid #39393e;
    outline: none;
}

QScrollArea {
    background: transparent;
    border: none;
}

QScrollBar:vertical {
    background: transparent;
    width: 7px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background: #45454a;
    border-radius: 3px;
    min-height: 28px;
}

QScrollBar::handle:vertical:hover {
    background: #78662b;
}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {
    height: 0;
}

QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical {
    background: transparent;
}
"""


EXTRA = {
    "ru": {
        "appearance_hint":
            "Настрой атмосферу своего пространства.",
        "playback_hint":
            "Управляй поведением музыкального плеера.",
        "library_hint":
            "Папки, индексация и кэш медиатеки.",
        "updates_hint":
            "Новые стабильные версии Music Local.",
        "controls_hint":
            "Управление музыкой и навигацией.",
        "about_hint":
            "Часть музыкальной экосистемы Lunar.",
        "folders": "Музыкальные папки",
        "scan": "Переиндексация медиатеки",
        "cache": "Оперативный кеш обложек",
        "manage": "Управление",
        "clear": "Очистить",
        "scan_action": "Сканировать",
        "planned": "Подключим на следующем этапе",
        "project": "Исходный код проекта",
        "licenses": "Лицензии компонентов",
        "reset": "Восстановить настройки категории",
        "preview": "Режим предпросмотра",
        "preview_hint":
            "Изменения не затрагивают реальный профиль.",
        "space": "Пробел — воспроизведение / пауза",
        "fullscreen": "F11 — полноэкранный режим",
        "escape": "Escape — назад / выход из режима",
        "search": "Ctrl+F — поиск"
    },
    "en": {
        "appearance_hint":
            "Customize the atmosphere of your space.",
        "playback_hint":
            "Control your music player's behavior.",
        "library_hint":
            "Music folders, indexing and cache.",
        "updates_hint":
            "New stable Music Local releases.",
        "controls_hint":
            "Music controls and navigation.",
        "about_hint":
            "Part of the Lunar music ecosystem.",
        "folders": "Music folders",
        "scan": "Reindex library",
        "cache": "Artwork memory cache",
        "manage": "Manage",
        "clear": "Clear",
        "scan_action": "Scan",
        "planned": "Available in a later stage",
        "project": "Project source code",
        "licenses": "Component licenses",
        "reset": "Reset category preferences",
        "preview": "Preview mode",
        "preview_hint":
            "Changes do not affect your real profile.",
        "space": "Space — play / pause",
        "fullscreen": "F11 — fullscreen",
        "escape": "Escape — back / exit mode",
        "search": "Ctrl+F — search"
    }
}


CATEGORIES = (
    "general","appearance","playback",
    "library","updates","controls","about"
)


CATEGORY_KEYS = {
    "general": (
        "language","restore_page"
    ),
    "appearance": (
        "lunar_motion","lunar_waves",
        "lunar_stardust","lunar_touch_effects",
        "lunar_cat_animation","lunar_cat_interaction"
    ),
    "playback": (
        "restore_queue","restore_position",
        "autoplay_on_start","recap_auto_advance"
    ),
    "updates": (
        "check_updates_on_start",
    ),
    "controls": (
        "keyboard_shortcuts",
    )
}


class LunarToggle(QAbstractButton):

    def __init__(self,parent=None):
        super().__init__(parent)

        self.setCheckable(True)
        self.setFixedSize(48,27)

        self.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        self.setFocusPolicy(
            Qt.FocusPolicy.StrongFocus
        )

        from .motion import Channel
        self.position = Channel(self, self._redraw)
        self.toggled.connect(self._slide)

    def _slide(self, checked):
        self.position.to(float(checked), "focus", spring=True)

    def _redraw(self, _):
        self.update()

    def sizeHint(self):
        return QSize(48,27)

    def paintEvent(self,event):
        p = QPainter(self)

        try:
            p.setRenderHint(
                QPainter.RenderHint.Antialiasing
            )

            p.setPen(Qt.PenStyle.NoPen)

            if self.isChecked():
                color = "#d4b52c"
                knob = "#19191d"
            else:
                color = "#36363b"
                knob = "#929299"

            if not self.isEnabled():
                p.setOpacity(.4)

            p.setBrush(QColor(color))

            p.drawRoundedRect(
                QRectF(1,2,46,23),11.5,11.5
            )

            p.setBrush(QColor(knob))

            x = 5 + 20*self.position.value

            p.drawEllipse(
                QRectF(x,5,17,17)
            )

            if self.hasFocus():
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QColor("#e7ca5e"))

                p.drawRoundedRect(
                    QRectF(.5,.5,47,26),13,13
                )

        finally:
            p.end()


class SettingsPage(QWidget):

    preference_changed = pyqtSignal(str,object)
    action_requested = pyqtSignal(str)

    def __init__(self,preferences,parent=None):
        super().__init__(parent)

        if not isinstance(preferences,Preferences):
            raise TypeError("Expected Preferences")

        self.preferences = preferences
        self.locale = Localization(preferences)

        self.category = "general"
        self.category_buttons = {}
        self.fields = {}
        self._building = False

        self.setObjectName("LunarSettings")
        self.setStyleSheet(STYLE)

        root = QVBoxLayout(self)
        root.setContentsMargins(22,12,22,18)
        root.setSpacing(16)

        self.hero = LunarHero(
            moon=True,ink_strength=.48
        )

        self.hero.setFixedHeight(154)

        hero_layout = QVBoxLayout(self.hero)

        hero_layout.setContentsMargins(
            26,20,26,20
        )

        eyebrow = QLabel("LUNAR PREFERENCES")
        eyebrow.setObjectName("SettingsEyebrow")

        self.title = QLabel()
        self.title.setObjectName("SettingsTitle")

        self.subtitle = QLabel()
        self.subtitle.setObjectName("SettingsHint")

        hero_layout.addWidget(eyebrow)
        hero_layout.addWidget(self.title)
        hero_layout.addWidget(self.subtitle)
        hero_layout.addStretch()

        root.addWidget(self.hero)

        body = QHBoxLayout()
        body.setSpacing(24)

        root.addLayout(body,1)

        sidebar = QWidget()
        sidebar.setFixedWidth(205)

        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0,0,0,0)
        sidebar_layout.setSpacing(5)

        self.category_group = QButtonGroup(self)
        self.category_group.setExclusive(True)

        for name in CATEGORIES:
            button = QPushButton()
            button.setCheckable(True)

            button.setObjectName("CategoryButton")

            button.clicked.connect(
                lambda checked=False,key=name:
                    self.select_category(key)
            )

            self.category_group.addButton(button)

            self.category_buttons[name] = button
            sidebar_layout.addWidget(button)

        sidebar_layout.addStretch()
        body.addWidget(sidebar)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setMaximumWidth(1050)

        self.scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        body.addWidget(self.scroll,1)
        body.setAlignment(Qt.AlignmentFlag.AlignLeft)

        self.refresh()

    def tr(self,key):
        return self.locale.tr(key)

    def extra(self,key):
        return EXTRA[self.locale.language][key]

    def label(self,value,style=None):
        widget = QLabel(value)
        widget.setWordWrap(True)

        if style:
            widget.setObjectName(style)

        return widget

    def select_category(self,name):
        if name not in CATEGORIES:
            return

        self.category = name
        self.refresh()

    def refresh(self):
        self._building = True

        try:
            self.title.setText(
                self.tr("settings.title")
            )

            self.subtitle.setText(
                self.tr("settings.subtitle")
            )

            for key,button in self.category_buttons.items():
                button.setText(
                    self.tr("settings."+key)
                )

                button.setChecked(
                    key == self.category
                )

            self.hero.set_motion(
                self.preferences.get("lunar_motion")
                if self.preferences.get("lunar_waves")
                else "off"
            )

            old = self.scroll.takeWidget()

            if old is not None:
                old.deleteLater()

            self.fields = {}

            panel = QWidget()

            panel.setStyleSheet(
                "QWidget#SettingsPanel "
                "{background:transparent;}"
            )

            panel.setObjectName("SettingsPanel")

            self.panel_layout = QVBoxLayout(panel)

            self.panel_layout.setContentsMargins(
                0,0,8,12
            )

            self.panel_layout.setSpacing(8)

            self.panel_layout.addWidget(
                self.label(
                    self.tr("settings."+self.category),
                    "CategoryTitle"
                )
            )

            if self.category != "general":
                self.panel_layout.addWidget(
                    self.label(
                        self.extra(
                            self.category+"_hint"
                        ),
                        "SettingsHint"
                    )
                )

            getattr(
                self,"build_"+self.category
            )()

            if self.category in CATEGORY_KEYS:
                reset = QPushButton(
                    self.extra("reset")
                )

                reset.setObjectName(
                    "SettingsAction"
                )

                reset.clicked.connect(
                    self.reset_category
                )

                self.panel_layout.addWidget(
                    reset,0,
                    Qt.AlignmentFlag.AlignLeft
                )

            self.panel_layout.addStretch()

            self.scroll.setWidget(panel)

        finally:
            self._building = False

    def change(self,key,value):
        if self._building:
            return

        if not self.preferences.set(key,value):
            return

        self.preference_changed.emit(key,value)

        if key == "language":
            # Rebuild after the combo signal returns.
            from PyQt6.QtCore import QTimer

            QTimer.singleShot(0,self.refresh)

        elif key in ("lunar_motion","lunar_waves"):
            self.hero.set_motion(
                self.preferences.get("lunar_motion")
                if self.preferences.get("lunar_waves")
                else "off"
            )

    def row(self,title,control,hint=""):
        frame = QFrame()

        frame.setObjectName("PreferenceRow")
        frame.setMinimumHeight(72)

        layout = QHBoxLayout(frame)

        layout.setContentsMargins(
            16,12,16,12
        )

        copy = QVBoxLayout()
        copy.setSpacing(4)

        copy.addWidget(self.label(title))

        if hint:
            copy.addWidget(
                self.label(hint,"SettingsHint")
            )

        layout.addLayout(copy,1)
        layout.addWidget(control)

        self.panel_layout.addWidget(frame)

    def toggle(self,key,title):
        control = LunarToggle()

        control.setAccessibleName(
            self.tr(title)
        )

        control.setChecked(
            self.preferences.get(key)
        )

        control.toggled.connect(
            lambda value,k=key:
                self.change(k,value)
        )

        self.fields[key] = control

        self.row(self.tr(title),control)

    def combo(self,key,title,options,hint=""):
        control = QComboBox()

        control.setAccessibleName(
            self.tr(title)
        )

        for value,label in options:
            control.addItem(label,value)

        control.setCurrentIndex(
            control.findData(
                self.preferences.get(key)
            )
        )

        control.currentIndexChanged.connect(
            lambda _,k=key,c=control:
                self.change(k,c.currentData())
        )

        self.fields[key] = control

        self.row(
            self.tr(title),control,hint
        )

    def action(self,title,label,action):
        button = QPushButton(label)

        button.setObjectName("SettingsAction")

        button.clicked.connect(
            lambda checked=False,a=action:
                self.action_requested.emit(a)
        )

        self.row(
            title,button,self.extra("planned")
        )

    def build_general(self):
        self.combo(
            "language","settings.language",
            tuple(LANGUAGES.items()),
            self.tr("settings.language_hint")
        )

        self.toggle(
            "restore_page","settings.restore_page"
        )

    def build_appearance(self):
        self.combo(
            "lunar_motion","settings.motion",
            tuple(
                (
                    mode,
                    self.tr("settings.motion."+mode)
                )
                for mode in (
                    "full","reduced","off"
                )
            )
        )

        for key,label in (
            ("lunar_waves","waves"),
            ("lunar_stardust","stardust"),
            ("lunar_touch_effects","touch"),
            ("lunar_cat_animation","cat_animation"),
            ("lunar_cat_interaction","cat_interaction")
        ):
            self.toggle(
                key,"settings."+label
            )

    def build_playback(self):
        for key,label in (
            ("restore_queue","restore_queue"),
            ("restore_position","restore_position"),
            ("autoplay_on_start","autoplay"),
            ("recap_auto_advance","recap_auto")
        ):
            self.toggle(
                key,"settings."+label
            )

    def build_library(self):
        for title,label,action in (
            ("folders","manage","folders"),
            ("scan","scan_action","scan"),
            ("cache","clear","cache")
        ):
            self.action(
                self.extra(title),
                self.extra(label),action
            )

    def build_updates(self):
        self.toggle(
            "check_updates_on_start",
            "settings.check_updates"
        )

        self.action(
            self.tr("settings.stable_only"),
            self.tr("updates.check"),
            "check_updates"
        )

    def build_controls(self):
        self.toggle(
            "keyboard_shortcuts",
            "settings.shortcuts"
        )

        for key in (
            "space","fullscreen","escape","search"
        ):
            self.panel_layout.addWidget(
                self.label(
                    self.extra(key),"SettingsHint"
                )
            )

    def build_about(self):
        self.panel_layout.addWidget(
            self.label(
                "Music Local","CategoryTitle"
            )
        )

        self.panel_layout.addWidget(
            self.label(
                "Lunar Flow · Lunar Mix · Lunar Recap",
                "SettingsHint"
            )
        )

        self.action(
            self.extra("project"),
            "GitHub","github"
        )

        self.action(
            self.extra("licenses"),
            self.extra("manage"),"licenses"
        )

    def reset_category(self):
        from .preferences import SCHEMA

        for key in CATEGORY_KEYS.get(
            self.category,()
        ):
            value = SCHEMA[key].default

            if self.preferences.set(key,value):
                self.preference_changed.emit(
                    key,value
                )

        self.refresh()

    def set_motion(self,mode):
        self.hero.set_motion(mode)

# LUNAR_SETTINGS_UI_11

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QPixmap

from .settings_controls import (
    LunarToggle,LunarComboBox
)

from .lunar_interaction import StardustLayer


class SettingsHero(LunarHero):

    def set_motion(self,mode):
        # Settings intentionally use a static wave.
        super().set_motion("off")

    def paintEvent(self,event):
        p = QPainter(self)

        try:
            p.setRenderHint(
                QPainter.RenderHint.Antialiasing
            )

            p.setRenderHint(
                QPainter.RenderHint.SmoothPixmapTransform
            )

            w = self.width()
            h = self.height()

            p.fillRect(
                self.rect(),QColor("#111114")
            )

            page = self.parentWidget()

            preferences = getattr(
                page,"preferences",None
            )

            show_wave = (
                preferences is None
                or preferences.get("lunar_waves")
            )

            if show_wave:
                self.paint_ambient(p,w,h)

            if not self._moon.isNull():
                size = min(h*1.12,w*.27)

                p.save()

                p.setOpacity(.65)

                p.setCompositionMode(
                    QPainter.CompositionMode
                    .CompositionMode_Screen
                )

                p.drawPixmap(
                    QRectF(
                        w*.83-size/2,
                        (h-size)/2,
                        size,size
                    ),
                    self._moon,
                    QRectF(self._moon.rect())
                )

                p.restore()

        finally:
            p.end()


class SettingsPage(SettingsPage):

    def __init__(self,preferences,parent=None):
        super().__init__(preferences,parent)

        self.setStyleSheet(
            self.styleSheet()+"""
            QWidget#LunarSettings {
                background:#111114;
            }

            QFrame#PreferenceRow {
                background:#1b1b20;
                border:1px solid transparent;
                border-radius:14px;
            }

            QFrame#PreferenceRow:hover {
                background:rgba(30,30,34,235);
                border-color:#49412a;
            }

            QScrollArea,
            QScrollArea > QWidget,
            QScrollArea > QWidget > QWidget {
                background:transparent;
                border:none;
            }

            QWidget#SettingsPanel {
                background:transparent;
            }

            QWidget#LunarHero {
                background:transparent;
                border:none;
            }
            """
        )

        self.scroll.viewport().setStyleSheet(
            "background:transparent;"
        )

        self._lunar_motion = "full"

        self.dust = StardustLayer(self)

        self.dust.setStyleSheet(
            "background:transparent;"
            "border:none;"
        )

        self.dust.setAttribute(
            Qt.WidgetAttribute
            .WA_TransparentForMouseEvents,
            True
        )

        self.dust.setAttribute(
            Qt.WidgetAttribute.WA_NoSystemBackground,
            True
        )

        self._dust_refresh = QTimer(self)

        self._dust_refresh.setSingleShot(True)
        self._dust_refresh.setInterval(30)

        self._dust_refresh.timeout.connect(
            self.sync_stardust
        )

        self.hero.set_motion("off")

        self.sync_stardust()

    def refresh(self):
        super().refresh()

        self.hero.set_motion("off")

        if hasattr(self,"dust"):
            self.sync_stardust()

    def combo(self,key,title,options,hint=""):
        control = LunarComboBox()

        control.setAccessibleName(
            self.tr(title)
        )

        for value,label in options:
            control.addItem(label,value)

        control.setCurrentIndex(
            control.findData(
                self.preferences.get(key)
            )
        )

        control.currentIndexChanged.connect(
            lambda _,k=key,c=control:
                self.change(k,c.currentData())
        )

        self.fields[key] = control

        self.row(
            self.tr(title),control,hint
        )

    def change(self,key,value):
        super().change(key,value)

        self.hero.set_motion("off")

        if hasattr(self,"dust"):
            self.sync_stardust()

    def sync_stardust(self):
        if not hasattr(self,"dust"):
            return

        self._lunar_motion = (
            self.preferences.get("lunar_motion")
            if self.preferences.get("lunar_stardust")
            else "off"
        )

        if (
            not self.isVisible()
            or self.window().isMinimized()
            or self._lunar_motion == "off"
        ):
            self.dust.timer.stop()
            self.dust.hide()
            return

        self.dust.rebuild()

        if self._lunar_motion == "full":
            self.dust.timer.start()
        else:
            self.dust.timer.stop()

    def set_motion(self,mode):
        self.hero.set_motion("off")

        if hasattr(self,"dust"):
            self.sync_stardust()

    def resizeEvent(self,event):
        super().resizeEvent(event)

        if hasattr(self,"_dust_refresh"):
            self._dust_refresh.start()

    def showEvent(self,event):
        super().showEvent(event)

        if hasattr(self,"_dust_refresh"):
            self._dust_refresh.start()

    def hideEvent(self,event):
        if hasattr(self,"dust"):
            self._dust_refresh.stop()
            self.dust.timer.stop()
            self.dust.hide()

        super().hideEvent(event)


# Resolve the original page constructor's global
# LunarHero reference to our static settings hero.
LunarHero = SettingsHero

# LUNAR_ABOUT_10

def _lunar_build_about(page):
    from PyQt6.QtWidgets import QPushButton
    from PyQt6.QtCore import QUrl, Qt
    from PyQt6.QtGui import QDesktopServices
    from musiclocal.lunar_cat import LunarCat
    from musiclocal.update_core import CURRENT_VERSION, REPOSITORY
    en = page.locale.language == "en"
    def t(ru, english):
        return english if en else ru
    def link(title, caption, url, hint=""):
        button = QPushButton(caption)
        button.clicked.connect(lambda checked=False: QDesktopServices.openUrl(QUrl(url)))
        page.row(title, button, hint)
    base = "https://github.com/" + REPOSITORY
    page.panel_layout.addWidget(page.label("Music Local · " + CURRENT_VERSION, "CategoryTitle"))
    page.panel_layout.addWidget(page.label("Lunar Flow · Lunar Mix · Lunar Recap", "SettingsHint"))
    cat = LunarCat(title=t("Мяу! Добро пожаловать на Луну!", "Meow! Welcome to the Moon!"), message=t("Твоя музыка. Твоя вселенная.", "Your music. Your universe."), variant="playlist_detail")
    cat.setMinimumHeight(260)
    cat.set_motion(page.preferences.get("lunar_motion") if page.preferences.get("lunar_cat_animation") else "off")
    page.panel_layout.addWidget(cat)
    link(t("Официальный сайт", "Official website"), t("Открыть сайт", "Open website"), "https://lunar-web-lovat.vercel.app/", "lunar-web-lovat.vercel.app")
    link(t("Исходный код и разработка", "Source code and development"), "GitHub", base, REPOSITORY)
    link(t("История версий", "Release history"), t("Релизы", "Releases"), base + "/releases")
    link(t("Сообщить о проблеме", "Report an issue"), "Issues", base + "/issues")
    page.panel_layout.addWidget(page.label(t("Лицензия проекта", "Project license"), "CategoryTitle"))
    page.panel_layout.addWidget(page.label(t("Собственный код Music Local распространяется по лицензии MIT. Использование, изменение и распространение разрешены при сохранении текста лицензии и уведомления об авторских правах. Сборка со сторонними GPL-компонентами требует соблюдения GPL.", "Music Local original code is MIT-licensed. Use, modification and distribution are permitted subject to retaining the license and copyright notice. Builds containing GPL components must also comply with the GPL."), "SettingsHint"))
    link("MIT License", t("Открыть", "Open"), base + "/blob/main/LICENSE")
    page.panel_layout.addWidget(page.label(t("Сторонние компоненты", "Third-party components"), "CategoryTitle"))
    page.panel_layout.addWidget(page.label(t("Python, PyQt6 / Qt, libVLC, Mutagen и другие зависимости имеют собственные условия лицензирования.", "Python, PyQt6 / Qt, libVLC, Mutagen and other dependencies have their own licensing terms."), "SettingsHint"))
    link(t("Уведомления о лицензиях", "Third-party notices"), t("Открыть", "Open"), base + "/blob/main/docs/THIRD-PARTY-NOTICES.txt")
    link("README", t("Документация", "Documentation"), base + ("/blob/main/README.en.md" if en else "/blob/main/README.md"))

    # LUNAR_ECOSYSTEM_10
    page.panel_layout.addWidget(page.label(t("Вселенная Lunar", "Lunar Universe"), "CategoryTitle"))
    page.panel_layout.addWidget(page.label(t("Разные инструменты. Одна вселенная.", "Different tools. One universe."), "SettingsHint"))
    for name, repo, ru, english in (
        ("Music Local", "MusicLocal", "Музыкальная библиотека", "Music library"),
        ("Lunar Downloader", "LunarDownloader", "Загрузка музыки", "Music downloader"),
        ("Lunar Converter", "LunarConverter", "Преобразование файлов", "File conversion"),
        ("Lunar Shell", "LunarShell", "Рабочее окружение", "Working environment"),
        ("Lunar Books", "LunarBooks", "Библиотека книг", "Book library"),
        ("Lunar Web", "Lunar-Web", "Исходный код сайта Music Local", "Music Local website source"),
    ):
        link(name, "GitHub", "https://github.com/Andreyfdfd/" + repo, t(ru, english))
    page.panel_layout.addWidget(page.label(t("Собственный код Lunar — MIT. Сторонние компоненты имеют отдельные лицензии.", "Original Lunar code is MIT-licensed. Third-party components have separate licenses."), "SettingsHint"))

SettingsPage.build_about = _lunar_build_about
