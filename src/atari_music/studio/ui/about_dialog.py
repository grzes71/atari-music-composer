"""About dialog with the application version and project link."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QVBoxLayout, QWidget

from atari_music import __version__

PROJECT_URL = "https://github.com/grzes71/atari-music-composer"


class AboutDialog(QDialog):
    """Shows the Studio version and a clickable link to the GitHub project."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("About Atari Music Composer Studio")

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 14)
        root.setSpacing(8)

        title = QLabel("Atari Music Composer Studio")
        title.setStyleSheet("font-size: 18px; font-weight: bold;")
        root.addWidget(title)

        version = QLabel(f"Version {__version__}")
        version.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        root.addWidget(version)

        root.addWidget(QLabel("Music composition and arrangement for Atari 8-bit (POKEY)."))

        link = QLabel(f'GitHub: <a href="{PROJECT_URL}">{PROJECT_URL}</a>')
        link.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        link.setOpenExternalLinks(True)
        root.addWidget(link)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)
