"""Chord arpeggio in format v2 (OPCODE_ARP_A / OPCODE_ARP_B, tier core_v2_iter2).

The exporter turns a note's (or its instrument's) semitone offsets into up to two extra AUDF
values; the player then cycles the note's own divider and those values, one 50 Hz frame each.
The frame model in ``frame_simulator`` is the reference; the py65 cases check that
``player.asm`` writes exactly the same POKEY registers and stays inside the cycle budget.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from atari_music.constants import DISTORTION_PURE_TONE
from atari_music.instruments import (
    ChannelAssignmentRequest,
    POKEYRuntime,
    TARGET_V1_XEX,
    TARGET_V2_ITER1_XEX,
    load_instrument_catalog,
)
from atari_music.ir import (
    OPCODE_ARP_A,
    OPCODE_ARP_B,
    OPCODE_GLIDE,
    IRNote,
    IRVibrato,
    IRInstrument,
    calculate_ir_binary_size,
    midi_pitch_to_frequency,
    normalize_arpeggio,
    note_audf_8bit,
    plan_v2_pattern_streams,
    song_requires_v2,
)
from atari_music.mads_exporter import FormatVersionError, StreamValidationError, export_mads_asm
from test_stage_c_player_v2_parity import _assert_triple_parity
from test_vibrato_glide import _ch1_audf, _lead, _note, _song

pytestmark = [pytest.mark.core]


def _audf(midi: int) -> int:
    return note_audf_8bit(midi_pitch_to_frequency(midi), DISTORTION_PURE_TONE)


def _ch1_commands(song) -> list[tuple[int, int]]:
    _, streams = plan_v2_pattern_streams(song)
    return [(r[2], r[3]) for kind, r, _c in streams[0][1] if kind == "cmd"]


# --------------------------------------------------------------------------- normalisation


def test_normalize_arpeggio_drops_the_root_and_limits_to_two_notes() -> None:
    assert normalize_arpeggio([0, 4, 7]) == (4, 7)
    assert normalize_arpeggio([4, 7]) == (4, 7)
    assert normalize_arpeggio([0, 12]) == (12,)
    assert normalize_arpeggio([-12]) == (-12,)
    assert normalize_arpeggio([]) == ()
    for bad in ([0, 4, 7, 12], [4, 0], [0, 0], [25], [0, -25]):
        with pytest.raises(ValueError):
            normalize_arpeggio(bad)


# --------------------------------------------------------------------------- frame model


def test_three_note_arpeggio_cycles_root_third_fifth_each_frame() -> None:
    song = _song({1: [_note(60, 7, arpeggio_offsets=[0, 4, 7])]}, [_lead()], 7)
    root, third, fifth = _audf(60), _audf(64), _audf(67)
    assert _ch1_audf(song, 7) == [root, third, fifth, root, third, fifth, root]


def test_two_note_arpeggio_alternates() -> None:
    song = _song({1: [_note(62, 5, arpeggio_offsets=[12])]}, [_lead()], 5)
    assert _ch1_audf(song, 5) == [_audf(62), _audf(74), _audf(62), _audf(74), _audf(62)]


def test_arpeggio_applies_to_its_note_only_and_restarts_on_the_next() -> None:
    notes = [
        _note(60, 4, arpeggio_offsets=[0, 4, 7]),
        IRNote(is_rest=True, duration=2, volume=0),
        _note(60, 3),
        _note(57, 4, arpeggio_offsets=[3, 7]),
    ]
    audf = _ch1_audf(_song({1: notes}, [_lead()], 13), 13)
    assert audf[:4] == [_audf(60), _audf(64), _audf(67), _audf(60)]
    assert audf[4:6] == [0, 0]
    assert audf[6:9] == [_audf(60)] * 3
    assert audf[9:13] == [_audf(57), _audf(60), _audf(64), _audf(57)]


def test_instrument_arpeggio_plays_on_every_note_and_a_note_can_override_it() -> None:
    chord = IRInstrument(id=0, name="chord", distortion=DISTORTION_PURE_TONE, envelope=_lead().envelope, arpeggio=[0, 3, 7])
    notes = [_note(60, 3), _note(60, 2, arpeggio_offsets=[12])]
    song = _song({1: notes}, [chord], 5)
    assert any("arpeggio" in r for r in song_requires_v2(song))
    assert _ch1_audf(song, 5) == [_audf(60), _audf(63), _audf(67), _audf(60), _audf(72)]


def test_arpeggio_combines_with_glide_and_vibrato() -> None:
    vib = IRVibrato(delay_frames=0, depth=2, rate_frames=1)
    notes = [_note(55, 4), _note(60, 12, glide_rate=4, arpeggio_offsets=[0, 4, 7])]
    song = _song({1: notes}, [_lead(vib)], 16)
    assert _ch1_commands(song)[:3] == [(OPCODE_GLIDE, 4), (OPCODE_ARP_A, _audf(64)), (OPCODE_ARP_B, _audf(67))]
    audf = _ch1_audf(song, 16)
    assert len(set(audf[4:16])) > 3


# --------------------------------------------------------------------------- export & validation


def test_exporter_writes_arp_commands_before_the_note() -> None:
    song = _song({1: [_note(60, 4, arpeggio_offsets=[0, 4, 7]), _note(62, 4)]}, [_lead()], 8)
    assert _ch1_commands(song) == [(OPCODE_ARP_A, _audf(64)), (OPCODE_ARP_B, _audf(67))]
    asm = export_mads_asm(song, format_version=2)
    assert "ARPA +4" in asm and "ARPB +7" in asm
    plain = _song({1: [_note(60, 4), _note(62, 4)]}, [_lead()], 8)
    assert calculate_ir_binary_size(song, 2) == calculate_ir_binary_size(plain, 2) + 8


def test_rests_and_silent_notes_get_no_arp_commands() -> None:
    notes = [IRNote(is_rest=True, duration=2, volume=0, arpeggio_offsets=[4]), _note(60, 2, arpeggio_offsets=[4]).model_copy(update={"volume": 0})]
    assert _ch1_commands(_song({1: notes}, [_lead()], 4)) == []


def test_v1_export_refuses_arpeggio() -> None:
    song = _song({1: [_note(60, 4, arpeggio_offsets=[0, 4, 7])]}, [_lead()], 4)
    with pytest.raises(FormatVersionError):
        export_mads_asm(song, format_version=1)


def test_invalid_or_16bit_arpeggio_is_refused() -> None:
    with pytest.raises(StreamValidationError, match="at most 2"):
        export_mads_asm(_song({1: [_note(60, 4, arpeggio_offsets=[0, 3, 7, 10])]}, [_lead()], 4), format_version=2)
    pair = _song({1: [_note(40, 4, arpeggio_offsets=[7])]}, [_lead()], 4, uses_16bit_bass=True)
    with pytest.raises(StreamValidationError, match="16-bit"):
        export_mads_asm(pair, format_version=2)


# --------------------------------------------------------------------------- catalog


@pytest.mark.parametrize("instrument_id,third", [("chord_arp_major", 4), ("chord_arp_minor", 3)])
def test_catalog_chord_instruments_run_on_v2_only(instrument_id: str, third: int) -> None:
    cat = load_instrument_catalog()
    prof, beh = cat.resolve_profile_behavior(instrument_id)
    ir_inst = IRInstrument.from_catalog_profile(0, prof, beh)
    assert ir_inst.arpeggio == [0, third, 7]
    song = _song({1: [_note(60, 3)]}, [ir_inst], 3)
    assert _ch1_audf(song, 3) == [_audf(60), _audf(60 + third), _audf(67)]
    req = [ChannelAssignmentRequest(channel=2, instrument_ids=(instrument_id,))]
    assert POKEYRuntime.resolve(req, cat, TARGET_V2_ITER1_XEX).is_compatible is True
    assert POKEYRuntime.resolve(req, cat, TARGET_V1_XEX).is_compatible is False


def test_deferred_bell_arpeggio_stays_static() -> None:
    cat = load_instrument_catalog()
    prof, beh = cat.resolve_profile_behavior("ornament_bell_arp")
    assert beh is not None and beh.required_runtime_tier == "experimental_deferred"
    assert IRInstrument.from_catalog_profile(0, prof, beh).arpeggio == []


# --------------------------------------------------------------------------- 6502 parity (needs MADS)


def test_py65_arpeggio_parity_all_channels(tmp_path: Path) -> None:
    chord = IRInstrument(id=1, name="chord", distortion=DISTORTION_PURE_TONE, envelope=_lead().envelope, arpeggio=[0, 4, 7])
    tracks = {
        1: [_note(48, 6, arpeggio_offsets=[0, 3, 7]), _note(50, 6, arpeggio_offsets=[12])],
        2: [_note(60, 5, instrument_id=1), IRNote(is_rest=True, duration=3, volume=0), _note(64, 4, instrument_id=1)],
        3: [_note(72, 4), _note(67, 8, arpeggio_offsets=[-12, -5])],
        4: [_note(55, 12, arpeggio_offsets=[5, 9])],
    }
    song = _song(tracks, [_lead(), chord], 12, initial={1: 0, 2: 1, 3: 0, 4: 0})
    _assert_triple_parity(song, tmp_path, "arp_all", 18)


def test_py65_arpeggio_with_glide_vibrato_program_change_and_cycle_budget(tmp_path: Path) -> None:
    """Worst case: all four channels change instrument, glide, arpeggiate and start vibrato at once."""
    cat = load_instrument_catalog()
    prof, beh = cat.resolve_profile_behavior("lead_attack_bite")
    bite = IRInstrument.from_catalog_profile(1, prof, beh)
    vib = _lead(IRVibrato(delay_frames=0, depth=3, rate_frames=1), 0)
    vib_bite = bite.model_copy(update={"id": 2, "vibrato": IRVibrato(delay_frames=0, depth=2, rate_frames=1)})
    tracks = {
        ch: [
            _note(50 + 7 * ch, 3, instrument_id=0),
            _note(55 + 7 * ch, 5, instrument_id=2, glide_rate=2, pending_program_changes=(2,), arpeggio_offsets=[0, 4, 7]),
            _note(52 + 7 * ch, 4, instrument_id=0, glide_rate=1, pending_program_changes=(0,), arpeggio_offsets=[0, 3, 7]),
        ]
        for ch in (1, 2, 3, 4)
    }
    song = _song(tracks, [vib, bite, vib_bite], 12)
    cycles = _assert_triple_parity(song, tmp_path, "arp_glide_vib_pc", 16)
    # ~8720 cycles: about 25% of a PAL frame (35,568 cycles), on this one tick only.
    assert max(cycles) < 9000
    assert sorted(cycles)[len(cycles) // 2] < 2800  # a typical frame stays cheap
