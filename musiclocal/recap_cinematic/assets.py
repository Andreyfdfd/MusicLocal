from functools import lru_cache

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap


class RecapAssets:

    def original_logo(self):
        from ..lunar_flow import MOON_PATH

        # Use the exact original Lunar Flow asset.
        return self.pixmap(str(MOON_PATH))

    @staticmethod
    @lru_cache(maxsize=48)
    def pixmap(path):
        if not path:
            return QPixmap()

        pixmap = QPixmap(path)

        if pixmap.isNull():
            return pixmap

        if max(
            pixmap.width(),
            pixmap.height()
        ) > 1024:
            pixmap = pixmap.scaled(
                1024, 1024,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )

        return pixmap

    def cover(self, item):
        return self.pixmap(
            str(item.get("cover_path") or "")
        )

    def clear(self):
        self.pixmap.cache_clear()
