"""Lunar Motion Engine. Local interruptible channels, driven by Qt's unified clock."""
from PyQt6.QtCore import QEvent, QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QAbstractButton, QWidget

from .design import ACCENT, EXPERIENCE

TIMES = EXPERIENCE["motion"]


def mode(widget):
    window = widget.window()
    if window.windowType() == Qt.WindowType.Popup and window.parentWidget():
        window = window.parentWidget().window()
    return getattr(window, "_lunar_motion", getattr(window.parentWidget(), "_lunar_motion", "full"))


class Channel(QVariantAnimation):
    """One scalar per visual property. The owner controls repaint scope."""

    def __init__(self, owner, repaint, initial=0.0):
        super().__init__(owner)
        self.value = self.target = float(initial)
        self.valueChanged.connect(self._step)
        self.valueChanged.connect(repaint)
        owner.installEventFilter(self)

    def _step(self, value):
        self.value = value

    def settle(self):
        self.stop()
        if self.value != self.target:
            self.valueChanged.emit(self.target)

    def eventFilter(self, source, event):
        if event.type() == QEvent.Type.Hide:
            self.stop()
            self.value = self.target
        return False

    def to(self, target, phase="focus", *, spring=False, restart=None):
        owner = self.parent()
        self.stop()
        self.target = float(target)
        current = self.value if restart is None else float(restart)
        policy = mode(owner)
        if policy == "off" or not owner.isVisible() or current == target:
            self.settle()
            return
        bounce = spring and policy == "full"
        curve = QEasingCurve(QEasingCurve.Type.OutBack if bounce else QEasingCurve.Type.OutCubic)
        if bounce:
            curve.setOvershoot(TIMES["spring"])
        self.blockSignals(True)
        self.setEasingCurve(curve)
        self.setDuration(TIMES[phase] if policy == "full" else 85)
        self.setStartValue(current)
        self.setEndValue(self.target)
        self.setCurrentTime(0)
        self.blockSignals(False)
        self.valueChanged.emit(current)
        self.start()


class Feedback(QWidget):
    """An input-transparent child clipped to a control's visual bounds."""

    def __init__(self, button):
        super().__init__(button)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.focus = Channel(self, self.repaint_frame)
        self.ring = Channel(self, self.repaint_frame, 1)
        self.origin = QPointF()
        self.setGeometry(button.rect())
        button.installEventFilter(self)
        self.show()

    def repaint_frame(self, _):
        self.update()

    def eventFilter(self, button, event):
        kind = event.type()
        if kind == QEvent.Type.Resize:
            self.setGeometry(button.rect())
        elif kind in (QEvent.Type.Leave, QEvent.Type.FocusOut, QEvent.Type.EnabledChange):
            self.focus.to(int(button.isEnabled() and (button.hasFocus() or button.underMouse())))
        elif kind in (QEvent.Type.FocusIn, QEvent.Type.Enter) and button.isEnabled():
            self.focus.to(1)
        elif kind == QEvent.Type.MouseButtonPress and button.isEnabled():
            from .visual_preferences import enabled
            if (event.button() == Qt.MouseButton.LeftButton and mode(self) == "full"
                    and enabled(self, "lunar_touch_effects")):
                self.origin = event.position()
                self.ring.to(1, "morph", restart=0)
        elif kind == QEvent.Type.Hide:
            self.focus.value = self.focus.target = 0
        return False

    def paintEvent(self, event):
        if not self.isEnabled() or (not self.focus.value and self.ring.value >= 1):
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        clip = QPainterPath()
        radius = min(r.height()/2, 18)
        clip.addRoundedRect(r, radius, radius)
        p.setClipPath(clip)
        p.setPen(Qt.PenStyle.NoPen)
        if self.focus.value:
            color = QColor(ACCENT)
            color.setAlpha(round(90 * self.focus.value))
            p.setPen(QPen(color, 2))
            p.drawPath(clip)
        if self.ring.value < 1:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 247, 214, int(53 * (1-self.ring.value))))
            size = max(r.width(), r.height()) * self.ring.value
            p.drawEllipse(self.origin, size, size)
        p.end()


def attach(button):
    if (isinstance(button, QAbstractButton) and button.objectName() in {
            "LunarPrimary", "LunarShortcut", "LunarLibraryAction", "LunarListeningAction",
            "SideButton", "LunarMixGenre", "LunarLink", "CategoryButton", "SettingsAction"}):
        if not hasattr(button, "_flow_feedback"):
            button._flow_feedback = Feedback(button)
        return True
    return False
