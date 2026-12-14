"""Vibrato (instrument behavior, tier core_v2_iter2) and glide (per-note OPCODE_GLIDE) in format v2.

The frame model in ``frame_simulator`` is the reference; the py65 cases check that ``player.asm``
writes exactly the same POKEY registers, frame by frame, and stays inside the cycle budget.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from atari_music import frame_simulator
from atari_music.constants import DISTORTION_PURE_TONE
from atari_music.instruments import (
    ChannelAssignmentRequest,
    POKEYRuntime,
    TARGET_V1_XEX,
    TARGET_V2_ITER1_XEX,
    load_instrument_catalog,
)
from atari_music.ir import (
    OPCODE_GLIDE,
    VIBRATO_DEPTH_SHIFTS,
    IREnvelope,
    IRInstrument,
    IRNote,
    IRPattern,
    IRSong,
    IRVibrato,
    calculate_ir_binary_size,
    plan_v2_pattern_streams,
    song_requires_v2,
)
from atari_music.mads_exporter import (
    ModulationNotExpressibleError,
    StreamValidationError,
    export_mads_asm,
)
from test_stage_c_player_v2_parity import _assert_triple_parity

pytestmark = [pytest.mark.core]

FLAT = IREnvelope(attack_frames=0, decay_frames=0, sustain_vol=12, release_frames=0)


def _lead(vib: IRVibrato | None = None, inst_id: int = 0) -> IRInstrument:
    return IRInstrument(id=inst_id, name=f"lead{inst_id}", distortion=DISTORTION_PURE_TONE, envelope=FLAT, vibrato=vib)


def _song(notes_by_ch: dict[int, list[IRNote]], instruments: list[IRInstrument], rows: int, **kw) -> IRSong:
    return IRSong(
        title="vib",
        frames_per_tick=1,
        instruments=instruments,
        patterns=[IRPattern(id=0, rows=rows, tracks=notes_by_ch)],
        sequence=[0],
        uses_16bit_bass=kw.pop("uses_16bit_bass", False),
        initial_channel_instruments=kw.pop("initial", {1: 0, 2: 0, 3: 0, 4: 0}),
        **kw,
    )


def _note(midi: int, dur: int, **kw) -> IRNote:
    return IRNote(pitch=f"m{midi}", midi_pitch=midi, duration=dur, volume=12, **kw)


def _ch1_audf(song: IRSong, n: int) -> list[int]:
    return [int(x) for x in frame_simulator.simulate_ir_song_frames(song, n, format_version=2)[:, 0]]


# --------------------------------------------------------------------------- vibrato


def test_vibrato_waits_then_follows_the_triangle() -> None:
    vib = IRVibrato(delay_frames=3, depth=3, rate_frames=1)
    song = _song({1: [_note(60, 20)]}, [_lead(vib)], 20)
    audf = _ch1_audf(song, 20)
    base = audf[0]
    amp = max(1, base >> VIBRATO_DEPTH_SHIFTS[3])
    shape = [0, amp >> 1, amp, amp >> 1, 0, -(amp >> 1), -amp, -(amp >> 1)]
    assert audf[:3] == [base] * 3
    assert audf[3:19] == [base + shape[i % 8] for i in range(16)]


def test_vibrato_rate_holds_each_step() -> None:
    vib = IRVibrato(delay_frames=0, depth=4, rate_frames=3)
    song = _song({1: [_note(64, 24)]}, [_lead(vib)], 24)
    audf = _ch1_audf(song, 24)
    base = audf[0]
    amp = max(1, base >> VIBRATO_DEPTH_SHIFTS[4])
    shape = [0, amp >> 1, amp, amp >> 1, 0, -(amp >> 1), -amp, -(amp >> 1)]
    assert audf == [base + shape[(i // 3) % 8] for i in range(24)]


@pytest.mark.parametrize("depth", [1, 2, 3, 4, 5])
def test_vibrato_swing_in_cents_is_similar_across_the_range(depth: int) -> None:
    """Depth is a shift of the divider, so low and high notes swing by a similar musical interval."""
    swings = []
    for midi in (48, 60, 72):
        song = _song({1: [_note(midi, 16)]}, [_lead(IRVibrato(depth=depth))], 16)
        audf = _ch1_audf(song, 16)
        lo, hi = min(audf), max(audf)
        swings.append(1200 * math.log2((hi + 1) / (lo + 1)))
    nominal = 2 * 1200 * math.log2(1 + 2.0 ** -VIBRATO_DEPTH_SHIFTS[depth])
    for cents in swings:
        assert 0 < cents < 2.5 * nominal + 40  # the 1-unit floor widens it on high notes


def test_vibrato_restarts_on_every_note_and_skips_rests() -> None:
    vib = IRVibrato(delay_frames=2, depth=3, rate_frames=1)
    notes = [_note(60, 6), IRNote(is_rest=True, duration=2, volume=0), _note(62, 6)]
    song = _song({1: notes}, [_lead(vib)], 14)
    frames = frame_simulator.simulate_ir_song_frames(song, 14, format_version=2)
    second = [int(x) for x in frames[8:14, 0]]
    assert second[0] == second[1]  # delay restarts
    assert all(int(frames[f, 1]) & 0x0F == 0 for f in (6, 7))


# --------------------------------------------------------------------------- glide


def test_glide_starts_on_the_previous_divider_and_reaches_the_target() -> None:
    notes = [_note(60, 4), _note(67, 24, glide_rate=3)]
    song = _song({1: notes}, [_lead()], 28)
    audf = _ch1_audf(song, 28)
    from_div, to_div = audf[0], audf[-1]
    assert from_div > to_div
    glide = audf[4:]
    assert glide[0] == from_div
    expected, delta = [], from_div - to_div
    for _ in range(24):
        expected.append(to_div + delta)
        delta = delta - 3 if delta > 3 else 0
    assert glide == expected


def test_glide_downward_and_clamped_to_127_units() -> None:
    notes = [_note(84, 2), _note(48, 80, glide_rate=10)]  # far below: delta clamps at -127
    song = _song({1: notes}, [_lead()], 82)
    audf = _ch1_audf(song, 82)
    target = audf[-1]
    assert audf[2] == target - 127
    assert audf[2:16] == [target - max(0, 127 - 10 * i) for i in range(14)]


def test_glide_command_only_affects_the_next_note_and_survives_a_rest() -> None:
    notes = [_note(60, 3), IRNote(is_rest=True, duration=2, volume=0), _note(64, 5, glide_rate=50), _note(67, 4)]
    song = _song({1: notes}, [_lead()], 14)
    audf = _ch1_audf(song, 14)
    assert audf[5] == audf[0]  # glide starts from the last sounding note, not the rest
    assert audf[10:14] == [audf[13]] * 4  # next note has no GLIDE: no slide


def test_glide_on_first_note_of_song_does_nothing() -> None:
    song = _song({1: [_note(60, 4, glide_rate=5)]}, [_lead()], 4)
    audf = _ch1_audf(song, 4)
    assert len(set(audf)) == 1


def test_glide_and_vibrato_combine() -> None:
    vib = IRVibrato(delay_frames=0, depth=2, rate_frames=1)
    notes = [_note(55, 4), _note(60, 16, glide_rate=4)]
    song = _song({1: notes}, [_lead(vib)], 20)
    audf = _ch1_audf(song, 20)
    assert audf[4] > audf[19]


# --------------------------------------------------------------------------- export & validation


def test_exporter_writes_vibrato_rows_and_glide_commands() -> None:
    vib = IRVibrato(delay_frames=9, depth=2, rate_frames=3)
    song = _song({1: [_note(60, 4), _note(64, 4, glide_rate=7)]}, [_lead(vib)], 8)
    assert any("vibrato" in r for r in song_requires_v2(song))
    assert any("glide" in r for r in song_requires_v2(song))
    asm = export_mads_asm(song, format_version=2)
    lines = asm.splitlines()
    i = lines.index("song_data_inst_vib_delay:")
    assert lines[i + 1].strip() == ".byte $09"
    assert lines[i + 3].strip() == f".byte ${(VIBRATO_DEPTH_SHIFTS[2] << 4) | 3:02x}"
    _, streams = plan_v2_pattern_streams(song)
    raw = [b for _k, r, _c in streams[0][1] for b in r]
    assert raw[3:7] == [0x00, 0x00, OPCODE_GLIDE, 7]
    assert calculate_ir_binary_size(song, 2) > 0


def test_v1_export_refuses_vibrato_and_glide() -> None:
    from atari_music.mads_exporter import FormatVersionError

    for song in (
        _song({1: [_note(60, 4)]}, [_lead(IRVibrato(depth=1))], 4),
        _song({1: [_note(60, 2), _note(62, 2, glide_rate=1)]}, [_lead()], 4),
    ):
        with pytest.raises(FormatVersionError):
            export_mads_asm(song, format_version=1)


def test_16bit_pair_refuses_vibrato_and_glide() -> None:
    vib_song = _song({1: [_note(40, 4)]}, [_lead(IRVibrato(depth=1))], 4, uses_16bit_bass=True)
    with pytest.raises((ModulationNotExpressibleError, StreamValidationError)):
        export_mads_asm(vib_song, format_version=2)
    glide_song = _song(
        {1: [_note(40, 2), _note(43, 2, glide_rate=2)]}, [_lead()], 4, uses_16bit_bass=True
    )
    with pytest.raises(StreamValidationError):
        export_mads_asm(glide_song, format_version=2)


def test_catalog_vibrato_lead_runs_on_v2_only() -> None:
    cat = load_instrument_catalog()
    prof, beh = cat.resolve_profile_behavior("lead_pure_vibrato")
    assert beh is not None and beh.vibrato is not None
    assert IRInstrument.from_catalog_profile(0, prof, beh).vibrato == IRVibrato(delay_frames=15, depth=2, rate_frames=1)
    req = [ChannelAssignmentRequest(channel=3, instrument_ids=("lead_pure_vibrato",))]
    assert POKEYRuntime.resolve(req, cat, TARGET_V2_ITER1_XEX).is_compatible is True
    assert POKEYRuntime.resolve(req, cat, TARGET_V1_XEX).is_compatible is False


# --------------------------------------------------------------------------- 6502 parity (needs MADS)


def test_py65_vibrato_parity_all_channels(tmp_path: Path) -> None:
    insts = [
        _lead(IRVibrato(delay_frames=2, depth=3, rate_frames=1), 0),
        _lead(IRVibrato(delay_frames=0, depth=5, rate_frames=2), 1),
        _lead(IRVibrato(delay_frames=5, depth=1, rate_frames=3), 2),
        _lead(IRVibrato(delay_frames=1, depth=4, rate_frames=1), 3),
    ]
    tracks = {
        1: [_note(48, 12), _note(50, 12)],
        2: [_note(60, 10), IRNote(is_rest=True, duration=4, volume=0), _note(64, 10)],
        3: [_note(72, 24)],
        4: [_note(84, 6), _note(79, 18)],
    }
    song = _song(tracks, insts, 24, initial={1: 0, 2: 1, 3: 2, 4: 3})
    _assert_triple_parity(song, tmp_path, "vib_all", 30)


def test_py65_glide_parity_up_down_clamped_and_across_rest(tmp_path: Path) -> None:
    tracks = {
        1: [_note(60, 4), _note(67, 8, glide_rate=3), _note(55, 8, glide_rate=1)],
        2: [_note(84, 2), _note(48, 18, glide_rate=10)],
        3: [_note(60, 3), IRNote(is_rest=True, duration=2, volume=0), _note(64, 7, glide_rate=50), _note(67, 8)],
        4: [_note(70, 20, glide_rate=4)],
    }
    song = _song(tracks, [_lead()], 20)
    _assert_triple_parity(song, tmp_path, "glide", 26)


def test_py65_glide_vibrato_program_change_and_cycle_budget(tmp_path: Path) -> None:
    """Worst case: all four channels change instrument, glide and start vibrato on the same tick."""
    cat = load_instrument_catalog()
    prof, beh = cat.resolve_profile_behavior("lead_attack_bite")
    bite = IRInstrument.from_catalog_profile(1, prof, beh)
    vib = _lead(IRVibrato(delay_frames=0, depth=3, rate_frames=1), 0)
    vib_bite = bite.model_copy(update={"id": 2, "vibrato": IRVibrato(delay_frames=0, depth=2, rate_frames=1)})
    tracks = {
        ch: [
            _note(50 + 7 * ch, 3, instrument_id=0),
            _note(55 + 7 * ch, 5, instrument_id=2, glide_rate=2, pending_program_changes=(2,)),
            _note(52 + 7 * ch, 4, instrument_id=0, glide_rate=1, pending_program_changes=(0,)),
        ]
        for ch in (1, 2, 3, 4)
    }
    song = _song(tracks, [vib, bite, vib_bite], 12)
    cycles = _assert_triple_parity(song, tmp_path, "glide_vib_pc", 16)
    # ~7150 cycles: about 20% of a PAL frame (35,568 cycles), on this one tick only.
    assert max(cycles) < 7500
    assert sorted(cycles)[len(cycles) // 2] < 2600  # a typical frame stays cheap
