"""The research-input locator and the platform-independent composition hash."""

from __future__ import annotations

from pathlib import Path

import pytest

from atari_music import pokey_timbre_ab_experiment as e30
from atari_music import research_paths

pytestmark = pytest.mark.experimental


def test_the_archaeology_dir_follows_the_environment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv(research_paths.ARCHAEOLOGY_DIR_ENV, str(tmp_path))
    assert research_paths.default_archaeology_dir() == tmp_path


def test_the_archaeology_dir_keeps_the_legacy_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(research_paths.ARCHAEOLOGY_DIR_ENV, raising=False)
    assert "pokey-sound-architecture" in str(research_paths.default_archaeology_dir())


def test_a_corpus_needs_at_least_one_trace(tmp_path: Path) -> None:
    assert not research_paths.archaeology_corpus_present(tmp_path)
    traces = tmp_path / "output" / "traces"
    traces.mkdir(parents=True)
    assert not research_paths.archaeology_corpus_present(tmp_path)
    (traces / "song.frames.json").write_text("{}", encoding="utf-8")
    assert research_paths.archaeology_corpus_present(tmp_path)


def test_the_composition_hash_ignores_line_endings(tmp_path: Path) -> None:
    lf = tmp_path / "lf.dsl"
    crlf = tmp_path / "crlf.dsl"
    lf.write_bytes(b"TITLE x\nTEMPO 120\n")
    crlf.write_bytes(b"TITLE x\r\nTEMPO 120\r\n")
    assert e30.composition_sha256(lf) == e30.composition_sha256(crlf)


def test_the_shared_example_matches_its_pin() -> None:
    assert e30.composition_sha256(e30.DEFAULT_COMPOSITION) == e30.COMPOSITION_SHA256
