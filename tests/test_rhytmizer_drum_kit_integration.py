"""Integration tests for the Rhytmizer drum kit (v2 transient-macro catalog instruments).

The eight sounds below are 50 Hz single-channel adaptations of the register traces in
``docs/reverse_engineering/instruments/rhytmizer_*.json``. ``rhytmizer_closed_hihat`` has its own
test module (``test_rhytmizer_closed_hihat_integration.py``).
"""

from __future__ import annotations

import json
import wave
from pathlib import Path

import numpy as np
import pytest

from atari_music import frame_simulator
from atari_music.api import MusicGenerationResult, arrange_song, generate_music
from atari_music.constants import AUDCTL_15KHZ
from atari_music.instruments import (
    ChannelAssignmentRequest,
    POKEYRuntime,
    TARGET_V1_XEX,
    TARGET_V2_ITER1_XEX,
    load_instrument_catalog,
)
from atari_music.ir import IRInstrument, IRNote, IRPattern, IRSong
from atari_music.mads_exporter import FormatVersionError, export_mads_asm
from atari_music.studio import (
    ExportService,
    InstrumentService,
    RenderService,
    XexExportOptions,
    load_studio_composition,
)
from conftest import require_local_artifact
from test_xex_e2e_py65 import MADS_EXE, PLAYER_ASM, run_xex_in_py65

pytestmark = [pytest.mark.core]

REPO_ROOT = Path(__file__).resolve().parents[1]
TRACE_DIR = REPO_ROOT / "docs" / "reverse_engineering" / "instruments"

# instrument_id -> (source trace stem, validation status, [(AUDF, AUDC) per active frame])
KIT: dict[str, tuple[str, str, list[tuple[int, int]]]] = {
    "rhytmizer_bass_drum": ("bass_drum", "PLAYABLE_WITH_LIMITATION", [(0x98, 0xAD), (0xFE, 0xA9)]),
    "rhytmizer_snare": ("snare", "PLAYABLE_WITH_LIMITATION", [(0x04, 0x89), (0x07, 0x86), (0x07, 0x83)]),
    "rhytmizer_claps": ("claps", "PLAYABLE", [(0x12, 0x88), (0x12, 0x85), (0x12, 0x82)]),
    "rhytmizer_accent_hihat": ("hh_accent", "PLAYABLE", [(0x00, 0x88), (0x00, 0x85), (0x00, 0x82)]),
    "rhytmizer_tom_high": ("tom_1", "PLAYABLE", [(0x92, 0xAB), (0xC2, 0xA8)]),
    "rhytmizer_tom_mid": ("tom_2", "PLAYABLE_WITH_LIMITATION", [(0xCF, 0xAB), (0xFE, 0xA8)]),
    "rhytmizer_tom_low": ("tom_3", "PLAYABLE_WITH_LIMITATION", [(0xF7, 0xAB), (0xFE, 0xA8), (0xFE, 0xA5)]),
    "rhytmizer_wood_block": ("wood_block", "PLAYABLE", [(0x07, 0x85)]),
}
KIT_IDS = sorted(KIT)

PAL_CLOCK_HZ = 1_773_447
CLOCK_64K = PAL_CLOCK_HZ / 28
CLOCK_15K = PAL_CLOCK_HZ / 114


def _single_hit_song(instrument_id: str, *, channel: int = 4, hit: int = 5, rest: int = 3) -> IRSong:
    cat = load_instrument_catalog()
    prof, beh = cat.resolve_profile_behavior(instrument_id)
    inst = IRInstrument.from_catalog_profile(0, prof, beh)
    total = hit + rest
    tracks = {
        ch: (
            [
                IRNote(duration=hit, volume=15, instrument_id=0, channel_role="percussion"),
                IRNote(is_rest=True, duration=rest, volume=0, instrument_id=0, channel_role="percussion"),
            ]
            if ch == channel
            else [IRNote(is_rest=True, duration=total, volume=0, instrument_id=0, channel_role="melody")]
        )
        for ch in (1, 2, 3, 4)
    }
    return IRSong(
        title=f"{instrument_id} CH{channel}",
        frames_per_tick=1,
        instruments=[inst],
        patterns=[IRPattern(id=0, name="Hit", rows=total, tracks=tracks)],
        sequence=[0],
        uses_16bit_bass=False,
        initial_channel_instruments={1: 0, 2: 0, 3: 0, 4: 0},
    )


def _kit_song() -> IRSong:
    """All eight drums back to back on CH4, switching with PROGRAM_CHANGE between hits."""
    cat = load_instrument_catalog()
    insts = []
    for idx, iid in enumerate(KIT_IDS):
        prof, beh = cat.resolve_profile_behavior(iid)
        insts.append(IRInstrument.from_catalog_profile(idx, prof, beh))
    notes = []
    for idx, _ in enumerate(KIT_IDS):
        notes.append(
            IRNote(
                duration=4,
                volume=15,
                instrument_id=idx,
                channel_role="percussion",
                pending_program_changes=() if idx == 0 else (idx,),
            )
        )
    rows = 4 * len(KIT_IDS)
    return IRSong(
        title="Rhytmizer kit",
        frames_per_tick=1,
        instruments=insts,
        patterns=[IRPattern(id=0, name="Kit", rows=rows, tracks={4: notes})],
        sequence=[0],
        uses_16bit_bass=False,
        initial_channel_instruments={1: 0, 2: 0, 3: 0, 4: 0},
    )


def _export_xex_v2(song: IRSong, tmp_path: Path, stem: str) -> Path:
    require_local_artifact(MADS_EXE)
    ir_path = tmp_path / f"{stem}.json"
    song.to_json_file(ir_path)
    state = load_studio_composition(ir_path)
    exporter = ExportService(InstrumentService())
    cfg = state.baseline_config.model_copy(update={"target_backend": "xex_v2", "player_version": "v2"})
    res = exporter.export_xex(
        state,
        cfg,
        XexExportOptions(
            output_path=tmp_path / f"{stem}.xex",
            player_address="$6000",
            music_address="$8000",
            keep_asm=True,
            mads_bin=MADS_EXE,
            player_asm=PLAYER_ASM,
        ),
    )
    assert res.format_version == 2
    return res.xex_path


@pytest.mark.parametrize("instrument_id", KIT_IDS)
def test_catalog_entry_matches_adaptation(instrument_id: str) -> None:
    trace_stem, status, frames = KIT[instrument_id]
    prof, beh = load_instrument_catalog().resolve_profile_behavior(instrument_id)

    assert prof.family == "percussion"
    assert prof.intended_roles == ("percussion", "rhythm")
    assert prof.hardware_constraints.forbidden_audctl_bits == AUDCTL_15KHZ
    assert prof.hardware_constraints.channels_allowed == (1, 2, 3, 4)
    assert prof.envelope.peak_vol == max(audc & 0x0F for _, audc in frames)
    assert prof.provenance.source_kind == "curated_preset"
    assert prof.provenance.validation_status == status
    notes = prof.provenance.notes or ""
    assert "Rhytmizer" in notes and "MUNSIE" in notes
    assert f"rhytmizer_{trace_stem}.json" in notes
    assert (TRACE_DIR / f"rhytmizer_{trace_stem}.json").is_file()

    assert beh is not None
    assert beh.behavior_id == f"beh_{instrument_id}_v2"
    assert beh.required_runtime_tier == "core_v2_iter1"
    assert beh.transient_macro is not None and beh.transient_macro.loop is False
    steps = beh.transient_macro.steps
    assert [(s.fixed_audf, s.distortion_nibble | s.volume) for s in steps[:-1]] == frames
    assert all(s.duration_frames == 1 for s in steps)
    assert steps[-1].volume == 0


@pytest.mark.parametrize("instrument_id", KIT_IDS)
def test_macro_stays_within_the_source_envelope(instrument_id: str) -> None:
    """The 50 Hz macro never outlasts the original by more than one frame and never gets louder."""
    trace_stem, _, frames = KIT[instrument_id]
    trace = json.loads((TRACE_DIR / f"rhytmizer_{trace_stem}.json").read_text(encoding="utf-8"))
    audc_events = [e for e in trace["events"] if e["register"] in ("AUDC1", "AUDC2")]
    # Ignore the sub-millisecond DAC pop ($1x volume-only writes) some sounds start with.
    sounding = [e for e in audc_events if e["value_int"] & 0x0F and not e["value_int"] & 0x10]
    last_sounding_ms = max(e["time_ms_pal"] for e in sounding)
    step_ms = trace["timing_model"]["total_duration_ms_pal_at_tempo_07"] / 9
    active_ms = last_sounding_ms + step_ms
    loudest = max(e["value_int"] & 0x0F for e in sounding)

    assert len(frames) * 20.0 <= active_ms + 20.0 + 6.0  # bass drum: 14 ms original -> 2 frames
    assert max(audc & 0x0F for _, audc in frames) <= loudest + 1


def test_tom_pitches_follow_the_original_15khz_sweep() -> None:
    """Toms are retuned from the 15 kHz to the 64 kHz clock, clamped at the $FE pure-tone floor."""
    for iid, src_start in (("rhytmizer_tom_high", 0x23), ("rhytmizer_tom_mid", 0x32), ("rhytmizer_tom_low", 0x3C)):
        (audf, _audc) = KIT[iid][2][0]
        want_hz = CLOCK_15K / (2 * (src_start + 1))
        got_hz = CLOCK_64K / (2 * (audf + 1))
        assert abs(got_hz - want_hz) / want_hz < 0.01
    starts = [KIT[iid][2][0][0] for iid in ("rhytmizer_tom_high", "rhytmizer_tom_mid", "rhytmizer_tom_low")]
    assert starts == sorted(starts) and len(set(starts)) == 3
    for iid in ("rhytmizer_tom_high", "rhytmizer_tom_mid", "rhytmizer_tom_low"):
        audfs = [a for a, _ in KIT[iid][2]]
        assert audfs == sorted(audfs) and max(audfs) <= 0xFE


@pytest.mark.parametrize("instrument_id", KIT_IDS)
def test_runtime_accepts_v2_on_any_channel_and_rejects_v1(instrument_id: str) -> None:
    cat = load_instrument_catalog()
    for ch in (1, 2, 3, 4):
        req = [ChannelAssignmentRequest(channel=ch, instrument_ids=(instrument_id,))]
        rep_v2 = POKEYRuntime.resolve(req, cat, TARGET_V2_ITER1_XEX)
        assert rep_v2.is_compatible is True
        assert rep_v2.effective_audctl == 0x00
        rep_v1 = POKEYRuntime.resolve(req, cat, TARGET_V1_XEX)
        assert rep_v1.is_compatible is False
    with pytest.raises(FormatVersionError):
        export_mads_asm(_single_hit_song(instrument_id), format_version=1)


@pytest.mark.parametrize("instrument_id", KIT_IDS)
def test_frame_model_plays_the_macro_then_silence(instrument_id: str) -> None:
    frames = KIT[instrument_id][2]
    song = _single_hit_song(instrument_id, hit=5, rest=3)
    sim = frame_simulator.simulate_ir_song_frames(song, format_version=2, num_frames=8)
    for f, (audf, audc) in enumerate(frames):
        assert (int(sim[f, 6]), int(sim[f, 7])) == (audf, audc)
    for f in range(len(frames), 8):
        assert int(sim[f, 7]) & 0x0F == 0
    assert np.all(sim[:, [1, 3, 5]] == 0)


def test_kit_program_changes_do_not_leak_macro_state() -> None:
    song = _kit_song()
    sim = frame_simulator.simulate_ir_song_frames(song, format_version=2, num_frames=4 * len(KIT_IDS))
    for idx, iid in enumerate(KIT_IDS):
        frames = KIT[iid][2]
        base = 4 * idx
        for f, (audf, audc) in enumerate(frames):
            assert (int(sim[base + f, 6]), int(sim[base + f, 7])) == (audf, audc), (iid, f)
        for f in range(len(frames), 4):
            assert int(sim[base + f, 7]) & 0x0F == 0, (iid, f)


@pytest.mark.parametrize("instrument_id", KIT_IDS)
def test_xex_v2_py65_matches_frame_model(tmp_path: Path, instrument_id: str) -> None:
    song = _single_hit_song(instrument_id, hit=5, rest=3)
    xex = _export_xex_v2(song, tmp_path, instrument_id)
    run = run_xex_in_py65(xex, num_frames=8, player_address=0x6000, music_address=0x8000)
    expected = frame_simulator.simulate_ir_song_frames(song, format_version=2, num_frames=8)
    assert not run.illegal_writes
    assert np.array_equal(run.pokey_frames, expected)


def test_xex_v2_py65_full_kit_with_program_changes(tmp_path: Path) -> None:
    song = _kit_song()
    n = 4 * len(KIT_IDS)
    xex = _export_xex_v2(song, tmp_path, "rhytmizer_kit")
    run = run_xex_in_py65(xex, num_frames=n, player_address=0x6000, music_address=0x8000)
    expected = frame_simulator.simulate_ir_song_frames(song, format_version=2, num_frames=n)
    assert not run.illegal_writes
    assert np.array_equal(run.pokey_frames, expected)


def test_wav_preview_renders_every_drum(tmp_path: Path) -> None:
    base = generate_music(profile="action", seed=3, uses_16bit_bass=False)
    res = MusicGenerationResult(
        music_ir=base.music_ir,
        pokey_ir=_kit_song(),
        metadata=base.metadata.model_copy(update={"format_version": 2}),
        quality_report=base.quality_report,
    )
    wav_path = res.render_wav(tmp_path / "rhytmizer_kit.wav")
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float64) / 32768.0
    frame = sr // 50
    for idx, iid in enumerate(KIT_IDS):
        start = 4 * idx * frame
        hit_rms = float(np.sqrt(np.mean(pcm[start : start + frame] ** 2)))
        assert hit_rms > 0.01, iid


def test_arrange_song_accepts_kit_instruments() -> None:
    base = generate_music(profile="action", seed=9, uses_16bit_bass=False)
    arranged = arrange_song(
        base.pokey_ir,
        channel_instruments={4: "rhytmizer_snare"},
        player_version="auto",
        target=TARGET_V2_ITER1_XEX,
    )
    assert arranged.metadata.format_version == 2
    assert any(inst.profile_id == "rhytmizer_snare" for inst in arranged.pokey_ir.instruments)


def test_studio_offers_every_kit_drum_and_renders_it(tmp_path: Path) -> None:
    """Studio's instrument picker is fed from the catalog: every drum must be offered and render."""
    base = generate_music(profile="action", seed=7, uses_16bit_bass=False)
    ir_path = tmp_path / "studio_comp.json"
    base.save_json(ir_path)
    state = load_studio_composition(ir_path)
    svc = InstrumentService()
    renderer = RenderService(svc)
    try:
        for iid in KIT_IDS:
            cfg_v2 = state.baseline_config.model_copy(
                update={"channel_instruments": {4: iid}, "target_backend": "xex_v2", "player_version": "auto"}
            )
            ev = svc.evaluate_arrangement(state, cfg_v2, include_catalog_options=True)
            assert ev.is_valid is True, iid
            assert ev.effective_format_version == 2
            for ch in (1, 2, 3, 4):
                opt = {o.instrument_id: o for o in ev.channels[ch].options}[iid]
                assert opt.compatible is True and opt.family == "percussion"

            cfg_v1 = cfg_v2.model_copy(update={"target_backend": "xex_v1", "player_version": "v1"})
            opt_v1 = {o.instrument_id: o for o in svc.evaluate_arrangement(
                state, cfg_v1, include_catalog_options=True
            ).channels[4].options}[iid]
            assert opt_v1.compatible is False and "core_v2_iter1" in (opt_v1.reason or "")

            entry = renderer.render_preview(state, cfg_v2)
            assert entry.format_version == 2 and entry.wav_path.is_file()
    finally:
        renderer.cleanup()


def test_studio_picker_lists_kit_under_percussion(tmp_path: Path) -> None:
    pytest.importorskip("PySide6")
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    from atari_music.studio.ui.instrument_picker import InstrumentCatalogInspector

    app = QApplication.instance() or QApplication([])
    base = generate_music(profile="action", seed=11, uses_16bit_bass=False)
    ir_path = tmp_path / "picker_comp.json"
    base.save_json(ir_path)
    state = load_studio_composition(ir_path)
    svc = InstrumentService()
    inspector = InstrumentCatalogInspector(svc.catalog)
    ev = svc.evaluate_arrangement(
        state,
        state.baseline_config.model_copy(update={"target_backend": "xex_v2", "player_version": "auto"}),
        include_catalog_options=True,
    )
    inspector.set_slot_evaluation(ev.channels[4])
    inspector._family_filter.setCurrentIndex(inspector._family_filter.findData("percussion"))
    app.processEvents()
    rows = {inspector._list.item(i).data(Qt.ItemDataRole.UserRole): i for i in range(inspector._list.count())}
    for iid in KIT_IDS:
        assert iid in rows
        inspector._list.setCurrentRow(rows[iid])
        app.processEvents()
        assert inspector._apply_btn.isEnabled() is True
