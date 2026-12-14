"""Catalog instruments by name in the Music DSL (``INSTRUMENT <id> catalog=<instrument_id>``).

The DSL fills ``AIInstrumentDef.catalog_id``; the composition compiler then builds the
instrument from the SSOT catalog (behaviors included) and the song picks format v2 when a
behavior needs it.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from click.testing import CliRunner

from atari_music.ai.composition import compile_composition_to_pokey_ir
from atari_music.ai.dsl import DSLSyntaxError, export_music_dsl, parse_music_dsl
from atari_music.ai.schema import MusicCompositionError
from atari_music.instruments import load_instrument_catalog
from atari_music.ir import song_requires_v2

pytestmark = pytest.mark.core

SONG = """TITLE "Catalog Chords"
BPM 120
INSTRUMENT lead catalog=lead_pure_vibrato
INSTRUMENT chord name="Major Chord" cat=chord_arp_major
INSTRUMENT kick catalog=RHYTMIZER_BASS_DRUM
[PATTERN A]
CH1 lead V12
C5/8 E5/8
CH2 chord V11
C4/8 F4/8
CH4 kick V14
C4/4 R/4 C4/4 R/4
"""


def test_catalog_parameter_sets_catalog_id() -> None:
    doc = parse_music_dsl(SONG)
    by_id = {i.id: i for i in doc.instruments}
    assert by_id["lead"].catalog_id == "lead_pure_vibrato"
    assert by_id["chord"].catalog_id == "chord_arp_major"
    assert by_id["chord"].name == "Major Chord"
    assert by_id["kick"].catalog_id == "rhytmizer_bass_drum"


def test_catalog_instruments_compile_with_their_behaviors() -> None:
    song = compile_composition_to_pokey_ir(parse_music_dsl(SONG))
    by_profile = {i.profile_id: i for i in song.instruments}
    assert by_profile["lead_pure_vibrato"].vibrato is not None
    assert by_profile["chord_arp_major"].arpeggio == [0, 4, 7]
    assert by_profile["rhytmizer_bass_drum"].macro
    reasons = song_requires_v2(song)
    assert any("arpeggio" in r for r in reasons) and any("vibrato" in r for r in reasons)


def test_export_round_trips_the_catalog_id() -> None:
    doc = parse_music_dsl(SONG)
    text = export_music_dsl(doc)
    assert "INSTRUMENT chord name=\"Major Chord\" catalog=chord_arp_major" in text
    again = parse_music_dsl(text)
    assert {i.id: i.catalog_id for i in again.instruments} == {i.id: i.catalog_id for i in doc.instruments}


def test_every_catalog_instrument_can_be_named() -> None:
    ids = [p.instrument_id for p in load_instrument_catalog().instruments]
    lines = [f"INSTRUMENT i{n} catalog={cid}" for n, cid in enumerate(ids)]
    doc = parse_music_dsl("\n".join(lines) + "\n[PATTERN A]\nCH1 i0 V10\nC4/4\n", validate=False)
    assert [i.catalog_id for i in doc.instruments] == ids


def test_unknown_or_empty_catalog_id_is_refused() -> None:
    with pytest.raises(MusicCompositionError, match="chord_arp_major"):
        parse_music_dsl("INSTRUMENT x catalog=chord_arp_majr\n[PATTERN A]\nCH1 x V10\nC4/4\n")
    with pytest.raises(DSLSyntaxError, match="catalog="):
        parse_music_dsl("INSTRUMENT x catalog=\n[PATTERN A]\nCH1 x V10\nC4/4\n")


def test_catalog_with_envelope_overrides_is_refused_not_ignored() -> None:
    with pytest.raises(DSLSyntaxError, match="catalog="):
        parse_music_dsl("INSTRUMENT x catalog=chord_arp_major sus=4\n[PATTERN A]\nCH1 x V10\nC4/4\n")


def test_import_dsl_cli_exports_v2_asm_with_catalog_instruments(tmp_path: Path) -> None:
    from atari_music.cli import cli

    src = tmp_path / "song.dsl"
    src.write_text(SONG, encoding="utf-8")
    out = tmp_path / "song.asm"
    result = CliRunner().invoke(cli, ["import-dsl", str(src), "--output-asm", str(out)])
    assert result.exit_code == 0, result.output
    asm = out.read_text(encoding="utf-8")
    assert "ARPA +4" in asm and "ARPB +7" in asm
    assert "inst_vib_cfg" in asm


def test_export_of_a_json_catalog_instrument_with_envelope_fields_reparses() -> None:
    doc = parse_music_dsl(SONG)
    doc.instruments[1] = doc.instruments[1].model_copy(update={"sustain_vol": 4, "distortion": 0xA0})
    again = parse_music_dsl(export_music_dsl(doc))
    assert {i.id: i.catalog_id for i in again.instruments}["chord"] == "chord_arp_major"
