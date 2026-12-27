"""Menu action that mirrors an existing push button."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QPushButton


class ButtonAction(QAction):
    """Clicks *button* when triggered and is enabled exactly when the button is.

    The button stays the single owner of availability rules, so a menu entry (and its
    keyboard shortcut) can never offer something the toolbar currently blocks.
    """

    def __init__(self, text: str, button: QPushButton, parent: QObject) -> None:
        super().__init__(text, parent)
        self._button = button
        self.setEnabled(button.isEnabled())
        self.triggered.connect(self._click_button)
        button.installEventFilter(self)

    def _click_button(self) -> None:
        self._button.click()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.EnabledChange:
            self.setEnabled(self._button.isEnabled())
        return False
