"""Locations of local research inputs that are not part of the repository.

The research stages (9c-25) read a corpus of historical POKEY traces that lives outside this
repository. Its location used to be hard-coded in each stage module as one developer's Windows
path. It is now read from the ``ATARI_MUSIC_ARCHAEOLOGY_DIR`` environment variable, with that
same path kept as the fallback, so existing local runs behave exactly as before.
"""

from __future__ import annotations

import os
from pathlib import Path

#: Environment variable that points at the ``pokey-sound-architecture`` checkout.
ARCHAEOLOGY_DIR_ENV = "ATARI_MUSIC_ARCHAEOLOGY_DIR"

_LEGACY_ARCHAEOLOGY_DIR = r"C:\Users\grzes\Documents\Projects\pokey-sound-architecture"


def default_archaeology_dir() -> Path:
    """The archaeology corpus root: ``$ATARI_MUSIC_ARCHAEOLOGY_DIR`` or the legacy default."""
    return Path(os.environ.get(ARCHAEOLOGY_DIR_ENV) or _LEGACY_ARCHAEOLOGY_DIR)


def archaeology_corpus_present(arch_root: Path) -> bool:
    """True when ``arch_root`` holds at least one ``output/traces/*.frames.json`` trace."""
    traces = Path(arch_root) / "output" / "traces"
    return traces.is_dir() and any(traces.glob("*.frames.json"))
