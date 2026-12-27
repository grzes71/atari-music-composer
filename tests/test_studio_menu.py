"""Menu bar and About dialog tests for Atari Music Composer Studio."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

PySide6 = pytest.importorskip("PySide6")

from PySide6.QtGui import QAction  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

import atari_music  # noqa: E402
from atari_music.studio.ui import main_window as main_window_module  # noqa: E402
from atari_music.studio.ui.main_window import MainWindow  # noqa: E402

pytestmark = pytest.mark.core

REPO_ROOT = Path(__file__).resolve().parents[1]
SONG = REPO_ROOT / "examples" / "songs" / "wybierak-2.dsl"
PROJECT_URL = "https://github.com/grzes71/atari-music-composer"


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def window(qapp: QApplication, tmp_path: Path):
    win = MainWindow(presets_dir=tmp_path)
    yield win
    win.close()


def _menu_actions(win: MainWindow, title: str) -> dict[str, QAction]:
    for top in win.menuBar().actions():
        if top.text().replace("&", "") == title:
            return {
                a.text().replace("&", ""): a
                for a in top.menu().actions()
                if not a.isSeparator()
            }
    raise AssertionError(f"No '{title}' menu")


def test_menu_bar_lists_basic_options(window: MainWindow) -> None:
    titles = [a.text().replace("&", "") for a in window.menuBar().actions()]
    assert titles == ["File", "Playback", "Help"]
    assert list(_menu_actions(window, "File")) == [
        "Open Composition...",
        "Revert Original",
        "Export XEX...",
        "Exit",
    ]
    assert list(_menu_actions(window, "Playback")) == ["Render Preview", "Play", "Pause / Resume", "Stop"]
    assert list(_menu_actions(window, "Help")) == ["About"]


def test_menu_actions_follow_button_availability(window: MainWindow) -> None:
    file_menu = _menu_actions(window, "File")
    playback = _menu_actions(window, "Playback")
    assert file_menu["Open Composition..."].isEnabled()
    assert not file_menu["Revert Original"].isEnabled()
    assert not file_menu["Export XEX..."].isEnabled()
    assert not any(a.isEnabled() for a in playback.values())

    window.load_composition_file(SONG)

    assert file_menu["Revert Original"].isEnabled()
    assert file_menu["Export XEX..."].isEnabled()
    assert playback["Render Preview"].isEnabled()
    assert not playback["Play"].isEnabled()  # nothing rendered yet


def test_revert_menu_action_restores_original_arrangement(window: MainWindow) -> None:
    window.load_composition_file(SONG)
    original = window.working_config
    window.set_channel_instrument(3, "cmc_hihat_open")
    assert window.working_config != original

    _menu_actions(window, "File")["Revert Original"].trigger()

    assert window.working_config == original


def test_open_menu_action_loads_chosen_file(window: MainWindow, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        main_window_module.QFileDialog, "getOpenFileName", lambda *a, **k: (str(SONG), "")
    )
    _menu_actions(window, "File")["Open Composition..."].trigger()
    assert window.state is not None
    assert window.state.source_path == SONG


def test_exit_menu_action_closes_window(window: MainWindow) -> None:
    window.show()
    _menu_actions(window, "File")["Exit"].trigger()
    assert not window.isVisible()


def test_about_menu_action_shows_version_and_github_link(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    shown = []
    monkeypatch.setattr(main_window_module.AboutDialog, "exec", lambda self: shown.append(self) or 0)

    _menu_actions(window, "Help")["About"].trigger()

    assert len(shown) == 1
    labels = shown[0].findChildren(QLabel)
    assert any(atari_music.__version__ in label.text() for label in labels)
    links = [label for label in labels if f'href="{PROJECT_URL}"' in label.text()]
    assert len(links) == 1
    assert links[0].openExternalLinks()
