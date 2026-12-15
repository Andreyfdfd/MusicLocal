"""Isolated settings preview: never writes user data."""

import sys

from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QLabel
)

from .preferences import Preferences
from .settings_page import SettingsPage


def main():
    app = QApplication(sys.argv)

    window = QWidget()

    window.setWindowTitle(
        "Lunar Settings - Development Preview"
    )

    window.resize(1240,820)

    window.setStyleSheet(
        "QWidget {background:#111114;"
        "color:#eeeeef;}"
    )

    layout = QVBoxLayout(window)

    preferences = Preferences({})
    page = SettingsPage(preferences)

    layout.addWidget(page,1)

    note = QLabel(
        page.extra("preview_hint")
    )

    note.setStyleSheet(
        "color:#8c8c96;padding:8px;"
    )

    layout.addWidget(note)

    def changed(key,value):
        window._lunar_motion = preferences.get("lunar_motion")
        note.setText(
            page.extra("preview_hint")
        )

        print("[PREFERENCE]",key,value)

    def action(name):
        note.setText(
            page.extra("planned")+": "+name
        )

    page.preference_changed.connect(changed)
    page.action_requested.connect(action)

    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
