"""Consistent Lunar settings controls."""

from PyQt6.QtCore import (
    Qt,QRectF,QSize,QPointF,
    QVariantAnimation,QEasingCurve
)

from PyQt6.QtGui import (
    QPainter,QColor,QPen,QPainterPath
)

from PyQt6.QtWidgets import (
    QAbstractButton,QComboBox,
    QListView,QStyledItemDelegate,QStyle
)


class LunarToggle(QAbstractButton):

    def __init__(self,parent=None):
        super().__init__(parent)

        self.setCheckable(True)
        self.setFixedSize(52,30)

        self.setStyleSheet(
            "background:transparent;"
            "border:none;outline:none;"
        )

        self.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        self.setFocusPolicy(
            Qt.FocusPolicy.StrongFocus
        )

        self.position = 0.0

        self.animation = QVariantAnimation(self)
        self.animation.setDuration(145)

        self.animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )

        self.animation.valueChanged.connect(
            self._animate
        )

        self.toggled.connect(self._changed)

    def sizeHint(self):
        return QSize(52,30)

    def _animate(self,value):
        self.position = float(value)
        self.update()

    def _changed(self,checked):
        target = float(checked)

        self.animation.stop()

        mode = getattr(
            self.window(),"_lunar_motion","full"
        )

        if not self.isVisible() or mode != "full":
            self.position = target
            self.update()
            return

        self.animation.setStartValue(
            self.position
        )

        self.animation.setEndValue(target)
        self.animation.start()

    def enterEvent(self,event):
        self.update()
        super().enterEvent(event)

    def leaveEvent(self,event):
        self.update()
        super().leaveEvent(event)

    def hideEvent(self,event):
        self.animation.stop()
        self.position = float(self.isChecked())
        super().hideEvent(event)

    def paintEvent(self,event):
        p = QPainter(self)

        try:
            p.setRenderHint(
                QPainter.RenderHint.Antialiasing
            )

            p.setPen(Qt.PenStyle.NoPen)

            if not self.isEnabled():
                p.setOpacity(.40)

            t = max(0.0,min(1.0,self.position))

            off = QColor("#514728" if self.isDown() else "#45454d" if self.underMouse() else "#35353b")
            on = QColor("#b79c36" if self.isDown() else "#e2c34c" if self.underMouse() else "#d4b52c")

            fill = QColor(
                round(off.red()+(on.red()-off.red())*t),
                round(off.green()+(on.green()-off.green())*t),
                round(off.blue()+(on.blue()-off.blue())*t)
            )

            p.setBrush(fill)

            p.drawRoundedRect(
                QRectF(2,3,48,24),12,12
            )

            knob_off = QColor("#a4a4ab")
            knob_on = QColor("#19191d")

            knob = QColor(
                round(knob_off.red()+
                    (knob_on.red()-knob_off.red())*t),
                round(knob_off.green()+
                    (knob_on.green()-knob_off.green())*t),
                round(knob_off.blue()+
                    (knob_on.blue()-knob_off.blue())*t)
            )

            p.setBrush(knob)

            p.drawEllipse(
                QRectF(5+24*t,6,18,18)
            )

            # Keyboard focus is indicated by a small
            # underline, never a double outer border.
            if (
                self.hasFocus()
                and self.focusPolicy()
                    != Qt.FocusPolicy.NoFocus
            ):
                p.setPen(QPen(QColor("#b79c36"),1.2))

                p.drawLine(
                    QPointF(20,29),
                    QPointF(32,29)
                )

        finally:
            p.end()


class LunarComboView(QListView):

    def __init__(self,combo):
        super().__init__(combo)

        self.combo = combo

        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self.setUniformItemSizes(True)

        self.setStyleSheet("""
            QListView {
                background:#19191d;
                border:1px solid #49412a;
                border-radius:7px;
                padding:4px;
                outline:none;
            }
        """)

    def mouseMoveEvent(self,event):
        index = self.indexAt(
            event.position().toPoint()
        )

        self.combo.hover_row = index.row()

        self.viewport().update()

        super().mouseMoveEvent(event)

    def leaveEvent(self,event):
        self.combo.hover_row = -1
        self.viewport().update()

        super().leaveEvent(event)

    def showEvent(self,event):
        self.combo.hover_row = -1

        super().showEvent(event)

        self.viewport().update()


class LunarComboDelegate(QStyledItemDelegate):

    def __init__(self,combo):
        super().__init__(combo)
        self.combo = combo

    def sizeHint(self,option,index):
        size = super().sizeHint(option,index)

        return QSize(
            max(150,size.width()+38),
            max(36,size.height()+14)
        )

    def paint(self,p,option,index):
        chosen = (
            index.row() == self.combo.currentIndex()
        )

        hovered = (
            index.row() == self.combo.hover_row
        )

        selected = bool(
            option.state &
            QStyle.StateFlag.State_Selected
        )

        p.save()

        try:
            p.setRenderHint(
                QPainter.RenderHint.Antialiasing
            )

            p.setPen(Qt.PenStyle.NoPen)

            background = (
                "#403824" if hovered
                else "#302b1c" if chosen or selected
                else "#19191d"
            )

            p.setBrush(QColor(background))

            p.drawRoundedRect(
                QRectF(
                    option.rect.adjusted(2,1,-2,-1)
                ),6,6
            )

            p.setFont(option.font)

            p.setPen(QColor(
                "#e7ca5e"
                if hovered or chosen or selected
                else "#eeeeef"
            ))

            bounds = option.rect.adjusted(
                12,0,-28,0
            )

            value = option.fontMetrics.elidedText(
                str(index.data() or ""),
                Qt.TextElideMode.ElideRight,
                max(0,bounds.width())
            )

            p.drawText(
                bounds,
                Qt.AlignmentFlag.AlignLeft |
                Qt.AlignmentFlag.AlignVCenter,
                value
            )

            if chosen:
                x = option.rect.right()-17
                y = option.rect.center().y()

                p.setPen(QPen(
                    QColor("#d4b52c"),1.7
                ))

                p.drawLine(
                    QPointF(x-5,y),
                    QPointF(x-1,y+4)
                )

                p.drawLine(
                    QPointF(x-1,y+4),
                    QPointF(x+6,y-4)
                )

        finally:
            p.restore()


class LunarComboBox(QComboBox):

    def __init__(self,parent=None):
        super().__init__(parent)

        self.hover_row = -1

        self.setMinimumSize(166,40)

        self.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        self.setStyleSheet("""
            QComboBox {
                background:transparent;
                border:none;
                padding:0;
                outline:none;
            }
            QComboBox::drop-down {
                border:none;
                width:0px;
            }
            QComboBox::down-arrow {
                image:none;
                width:0px;
                height:0px;
            }
        """)

        self.setView(LunarComboView(self))

        self.setItemDelegate(
            LunarComboDelegate(self)
        )

        self.currentIndexChanged.connect(
            lambda _:self.update()
        )

    def enterEvent(self,event):
        self.update()
        super().enterEvent(event)

    def leaveEvent(self,event):
        self.update()
        super().leaveEvent(event)

    def paintEvent(self,event):
        p = QPainter(self)

        try:
            p.setRenderHint(
                QPainter.RenderHint.Antialiasing
            )

            if not self.isEnabled():
                p.setOpacity(.40)
            active = (
                self.underMouse()
                or self.hasFocus()
                or self.view().isVisible()
            )

            p.setBrush(QColor(
                "#2c2922" if active
                else "#222226"
            ))

            p.setPen(QPen(QColor(
                "#79672e" if active
                else "#34343a"
            ),1))

            p.drawRoundedRect(
                QRectF(self.rect()).adjusted(
                    .5,.5,-.5,-.5
                ),8,8
            )

            p.setFont(self.font())
            p.setPen(QColor("#eeeeef"))

            bounds = self.rect().adjusted(
                13,0,-35,0
            )

            value = self.fontMetrics().elidedText(
                self.currentText(),
                Qt.TextElideMode.ElideRight,
                max(0,bounds.width())
            )

            p.drawText(
                bounds,
                Qt.AlignmentFlag.AlignLeft |
                Qt.AlignmentFlag.AlignVCenter,
                value
            )

            x = self.width()-18
            y = self.height()/2

            path = QPainterPath()

            if self.view().isVisible():
                path.moveTo(x-5,y+2)
                path.lineTo(x,y-3)
                path.lineTo(x+5,y+2)
            else:
                path.moveTo(x-5,y-2)
                path.lineTo(x,y+3)
                path.lineTo(x+5,y-2)

            pen = QPen(QColor("#d4b52c"),1.7)

            pen.setCapStyle(
                Qt.PenCapStyle.RoundCap
            )

            pen.setJoinStyle(
                Qt.PenJoinStyle.RoundJoin
            )

            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)

            p.drawPath(path)

        finally:
            p.end()

    def showPopup(self):
        self.hover_row = -1
        super().showPopup()
        self.update()

    def hidePopup(self):
        super().hidePopup()
        self.hover_row = -1
        self.update()
