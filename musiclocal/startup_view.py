"""Startup surface using the original Lunar Flow moon and wave."""

import math
import time

from PyQt6.QtCore import QEasingCurve, QEvent, QPropertyAnimation, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from . import lunar_flow as flow


class StartupCanvas(flow.LunarHero):
    def __init__(self, motion):
        super().__init__(moon=False, ink_strength=0.8)
        self._moon = QPixmap(str(flow.MOON_PATH))
        self._started = time.monotonic()
        self.set_motion(motion)

    def paintEvent(self, _event):
        width, height = self.width(), self.height()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(flow.BG_DEEP))
        self.paint_ambient(painter, width, height)
        phase = time.monotonic() - self._started
        vertical = math.sin(phase * 2.2) * 9 if self._motion == "full" else 0
        size = min(height * 0.9, width * 0.52)
        if not self._moon.isNull():
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
            painter.drawPixmap(QRectF(width * 0.74 - size / 2, height * 0.46 - size / 2 + vertical,
                                      size, size), self._moon, QRectF(self._moon.rect()))
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        painter.setPen(QPen(QColor(flow.BORDER), 1))
        painter.drawRect(0, 0, width - 1, height - 1)
        if not self.property("startupError"):
            left = flow.SPACE["hero_inset"]
            span = min(248, width - 2 * left)
            y = height - 39
            painter.fillRect(QRectF(left, y, span, 2), QColor(flow.BORDER))
            offset = (span - 48) * (0.5 - 0.5 * math.cos(phase * 2.9)) if self._motion == "full" else 0
            painter.fillRect(QRectF(left + offset, y, 48, 2), QColor(flow.ACCENT))
        painter.end()


class StartupWindow(QWidget):
    retry_requested = pyqtSignal()
    play_requested = pyqtSignal()
    dismissed = pyqtSignal()

    def __init__(self, motion):
        super().__init__(None, Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint)
        self._motion = motion
        self._completed = False
        self.setWindowTitle("Music Local")
        self.setFixedSize(720, 374)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.canvas = StartupCanvas(motion)
        layout.addWidget(self.canvas)
        content = QVBoxLayout(self.canvas)
        inset = flow.SPACE["hero_inset"]
        content.setContentsMargins(inset, flow.SPACE["large"], inset, 62)
        content.setSpacing(flow.SPACE["small"])
        content.addStretch(1)
        content.addWidget(QLabel("Music Local", objectName="LunarTitle"))
        content.addStretch(2)
        self.stage = QLabel(objectName="LunarCaption")
        self.stage.setWordWrap(True)
        self.stage.setMaximumWidth(375)
        content.addWidget(self.stage)
        actions = QHBoxLayout()
        self.retry = QPushButton("Повторить", objectName="LunarPrimary")
        self.retry.clicked.connect(self.retry_requested)
        actions.addWidget(self.retry)
        self.exit_button = QPushButton("Закрыть", objectName="LunarLink")
        self.exit_button.clicked.connect(self.close)
        actions.addWidget(self.exit_button)
        actions.addStretch()
        content.addLayout(actions)
        self.setStyleSheet(flow.stylesheet() + f"""
            QLabel#LunarTitle {{color: {flow.TEXT}; font-family: '{flow.TYPE["family"]}';
                font-size: 51px; font-weight: 650; background: transparent;}}
            QLabel#LunarCaption {{color: {flow.MUTED}; font-family: '{flow.TYPE["family"]}';
                font-size: 15px; background: transparent;}}
        """)
        self.set_stage("Подготавливаем интерфейс")
        screen = QApplication.primaryScreen()
        if screen is not None:
            self.move(screen.availableGeometry().center() - self.rect().center())

    def set_stage(self, message):
        self.canvas.setProperty("startupError", False)
        self.canvas.set_motion(self._motion)
        self.stage.setText(message)
        self.retry.hide()
        self.exit_button.hide()

    def show_error(self, message):
        self.canvas.setProperty("startupError", True)
        self.canvas.set_motion("off")
        self.stage.setText("Не удалось запустить Music Local\n" + message[:250])
        self.retry.show()
        self.exit_button.show()
        self.retry.setFocus()

    def open_main_window(self, window):
        self._completed = True
        self.canvas.set_motion("off")
        if window.settings.get("maximized", True):
            window.showMaximized()
        else:
            window.show()
        if self._motion != "full" or QApplication.platformName() in ("offscreen", "minimal"):
            self.close()
            return
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(flow.MOTION["control_ms"])
        self._fade.setStartValue(1.0)
        self._fade.setEndValue(0.0)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade.finished.connect(self.close)
        self._fade.start()

    def keyPressEvent(self, event):
        if (self.retry.isHidden() and event.key() in (
                Qt.Key.Key_Space, Qt.Key.Key_MediaPlay, Qt.Key.Key_MediaTogglePlayPause)):
            if not event.isAutoRepeat():
                self.play_requested.emit()
            return
        super().keyPressEvent(event)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            self.canvas.sync_timer()

    def closeEvent(self, event):
        self.canvas.set_motion("off")
        if not self._completed:
            self.dismissed.emit()
        super().closeEvent(event)
