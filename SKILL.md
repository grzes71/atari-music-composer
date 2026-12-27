---
name: atari-music-composer
description: >-
  Atari 8-bit POKEY music composition, Music DSL (incl. catalog= instruments),
  SSOT instrument catalog (31 profiles), decoupled arrangement (atari-music arrange /
  generate_arrangements.py), Studio GUI (atari-music-studio), WAV preview synthesis,
  and relocatable MADS 6502 assembly/XEX compilation (v1 & v2).
---

# Atari Music Composer — AI Agent Skill & Tooling Reference

## 1. Overview, Repository & Releases

`atari-music-composer` is an embedded audio tooling system and compositional pipeline designed for **Atari 8-bit computers (Atari 800 XL / 65 XE, PAL 50 Hz)** equipped with the **POKEY sound chip** and running on the **MOS 6502** microprocessor.

- **GitHub Repository:** https://github.com/grzes71/atari-music-composer
- **GitHub Releases (pre-built wheels & sdist):** https://github.com/grzes71/atari-music-composer/releases
- **Documentation Website:** https://grzes71.github.io/atari-music-composer/

### Releases & Installation

Every tagged release (managed automatically via `python-semantic-release` from Conventional Commits; current release **`v0.26.0`**) publishes ready-to-install Python wheel (`.whl`) and source distribution (`.tar.gz`) artifacts on the [GitHub Releases page](https://github.com/grzes71/atari-music-composer/releases).

The published wheel bundles both `src/atari_music/instruments/catalog.json` (loaded via `importlib.resources` fallback) and `src/atari_music/asm/player.asm`, so CLI commands (`atari-music`) and the desktop GUI (`atari-music-studio`) work without cloning the repository:

```bash
# Install a tagged release wheel with the PySide6 Studio GUI (replace 0.26.0 with desired tag):
pip install "atari_music[studio] @ https://github.com/grzes71/atari-music-composer/releases/download/v0.26.0/atari_music-0.26.0-py3-none-any.whl"

# CLI-only release wheel install (without PySide6):
pip install "atari_music @ https://github.com/grzes71/atari-music-composer/releases/download/v0.26.0/atari_music-0.26.0-py3-none-any.whl"

# Or install from a local source checkout (with dev + Studio extras):
git clone https://github.com/grzes71/atari-music-composer.git
cd atari-music-composer
pip install -e ".[dev,studio]"
```

> **Release Wheel Notes:** Example compositions in `examples/` are not inside the wheel (download from the repository if needed). Compiling `.xex` binaries requires the external **MADS** assembler, which is resolved automatically via `--mads PATH`, `ATARI_MUSIC_MADS`, `tools/mads/mads[.exe]`, or `mads` on `PATH`.

### Problems Solved
1. **POKEY Hardware Complexity:** Translates high-level musical ideas into accurate 64 kHz / 15 kHz frequency dividers (`AUDF1..4`, including Poly4 `$C0` 15-step tuning), polynomial distortion modes (`AUDC1..4`), ADSR envelopes, v2 transient macros / pitch envelopes / vibrato / glide / arpeggios, and paired 16-bit pure tone bass registers (`AUDCTL`).
2. **Strict Hardware Monophony & Resource Budgets:** POKEY features exactly 4 monophonic hardware audio channels and tight Atari XL/XE RAM boundaries (`$0400–$BFFF`). The engine enforces monophony, validates 4-voice allocations and `AUDCTL` conflicts, compiles compact Structure-of-Arrays (SoA) byte streams, and enforces the hard `< 2560 B` assembled player budget (`2129 B` currently).
3. **Bridging AI to 6502 Assembly:** AI models cannot reliably generate raw 6502 machine code or glitch-free hardware register writes directly. This toolkit establishes a declarative intermediate representation (`AICompositionDoc` v1) with a deterministic 3-tier validation engine and an automated Composition Repair Loop.
4. **Relocatable Game Engine Integration:** Provides a standalone, pure MOS 6502 player (`src/atari_music/asm/player.asm` / root `player.asm`) that assembles to `2129 B` (code + `147 B` BSS, strictly below `2560 B`), requires only `10` Zero Page bytes (`PLAYER_ZP_BASE + 0..9`), and relocates to any valid Atari address (`$0400–$BFFF`) without code changes.

---

## 2. Capabilities Matrix

| Capability | Status | CLI Command / Python API | AI Required | External Binary Required | Primary Output |
| :--- | :--- | :--- | :---: | :---: | :--- |
| **Procedural Composer v4** | Production | `atari-music compose` / `generate_music()` | No | None | `MusicGenerationResult` (IR, WAV, ASM, JSON) |
| **POKEY Software Synth** | Production | `--output-wav` / `render_pokey_to_wav()` | No | None | 44.1 kHz 16-bit mono PCM `.wav` |
| **MADS ASM Exporter** | Production | `atari-music export-mads` / `export_mads_asm()` | No | None | Relocatable MADS assembly `.asm` |
| **6502 Relocatable Player** | Production | `src/atari_music/asm/player.asm` (bundled in wheel; root `player.asm` identical) | No | MADS (for assembly) | 6502 object code / `.xex` (`v1` & `v2`, `2129 B < 2560 B`) |
| **Standalone XEX Builder** | Production | `atari-music build-xex` / `build_xex_from_composition()` | No | MADS (`--mads`, `ATARI_MUSIC_MADS`, `tools/mads/`, or `PATH`) | Standalone bootable Atari `.xex` |
| **AI Composition (OpenAI/DeepSeek)** | Production | `atari-music ai-compose` / `request_ai_composition()` | **Yes** | None (requires network / API key) | `AICompositionDoc` JSON or Music DSL |
| **Music DSL Parser & Serializer** | Production | `atari-music import-dsl` / `parse_music_dsl()`, `export_music_dsl()` | No | None | Validated `AICompositionDoc` / `.dsl` text (supports `catalog=`/`cat=`) |
| **Mock AI Composition** | Production | `atari-music ai-compose --provider mock` | No | None | Deterministic `AICompositionDoc` / DSL |
| **3-Tier Music Validator** | Production | `atari-music import-json`, `import-dsl` / `validate_composition()` | No | None | `ValidationReport` & validated doc |
| **Composition Repair Loop** | Production | `generate_composition_with_retry()` | If using AI | None | Self-corrected `AICompositionDoc` |
| **Musical Property Analysis** | Production | `atari-music analyze` / `analyze_composition()` | No | None | Rhythm/Melody/Harmony metrics + SHA-256 |
| **Macro-Structure & Form Analysis** | Production | `atari-music analyze --structure` / `analyze_composition_structure()` | No | None | `DetailedStructureMetrics` (repetition, form) |
| **Ground-Truth Duration Check** | Production | `calculate_composition_duration()` | No | None | Precise playback seconds @ 50 Hz PAL |
| **SSOT Instrument Catalog & Runtime** | Production | `atari-music list-instruments`, `inspect-instrument`, `validate-instruments` / `POKEYRuntime` | No | None | 31 curated profiles / 25 behaviors (bundled in wheel), `--json` |
| **Decoupled Song Arrangement (Stage E)** | Production | `atari-music arrange` / `arrange_song()` | No | MADS (for `.xex`) | Arranged POKEY IR JSON, `.wav`, `.asm`, `.xex` (`v1`/`v2`) |
| **Atari Music Composer Studio (GUI)** | Production | `atari-music-studio` / `python -m atari_music.studio.ui.app` (`[studio]` extra) | No | MADS (for `.xex` export) | Interactive instrument explorer, A/B compare, presets, WAV, `.xex` + `.asm` + `.arrangement.json` |
| **Smart Batch Arrangement Runner** | Production | `python generate_arrangements.py` | No | MADS (for `.xex`) | Ranked `01_...`..`06_...` (`v2`) + `vanilla` (`v1`) WAV/XEX & `arrangements.log` |
| **Instrument Test Suite Generator** | Production | `python scripts/generate_instrument_test_suite.py` | Optional (`--dry-run` no) | MADS (for `.xex`) | Multi-style 12-variant WAV/XEX regression suite + `manifest.json` |

> **Note on Local Binaries:** The Python synthesizer, POKEY IR compiler, MADS code exporter, validator, and structural analyzer are 100% self-contained in pure Python with zero external binary dependencies. Only assembling into `.xex` binaries requires MADS (`mads` / `mads.exe`, discovered automatically across Windows, Linux, and macOS via `player_budget.find_mads()`).

---

## 3. When to Use This Skill

Use this skill when:
- An Atari 8-bit game or demo needs background music, title themes, or jingles.
- A project requires generating POKEY-compatible music either **procedurally** (deterministic non-AI) or via an **LLM** (AI-directed).
- High-level musical descriptions (tempo, key, mood, patterns, form) need to be converted into **MOS 6502 / MADS assembly**.
- An existing Atari 6502 assembly project needs to integrate a **relocatable 4-channel audio driver**.
- AI-generated music needs to be **validated against physical POKEY constraints** (strict monophony per channel, 16-bit bass channel coupling, 4-bit volume limits).
- A composition needs to be evaluated for **macro-structural variety, repetition ratio, or thematic variation**.
- Music needs to be previewed as standard **WAV audio** on modern systems without booting an emulator.

---

## 4. Full Pipeline Architecture

```text
               USER INTENT / SPECIFICATION
                           │
         ┌─────────────────┴─────────────────────────────┐
         ▼                                               ▼
 [Procedural Path: Non-AI]                   [Generative Path: AI LLM]
  Composer v4 Engine (Python)                 OpenAI / DeepSeek Provider
  - 6 Canonical Profiles                      - JSON or Music DSL (--format)
  - Algorithmic Counterpoint                  - Form Planning & Variations
  - Bass & Percussion Engines                    │                     │
         │                                       │ JSON                │ Music DSL
         │                                       ▼                     ▼
         │                               ┌──────────────┐      ┌──────────────┐
         │                               │AIComposition │      │  DSL Parser  │
         │                               │     Doc      │◄─────┤  (lossless)  │
         │                               └───────┬──────┘      └──────────────┘
         │                                       │
         │                                       ▼
         │                               3-Tier Validation Engine
         │                               - Tier 1: Schema
         │                               - Tier 2: Musical Grammar
         │                               - Tier 3: Hardware Monophony
         │                                          │
         │                        [Failure] ────────┴──────── [Valid]
         │                            │                          │
         │                            ▼                          │
         │                   Composition Repair Loop             │
         │                   - Formatted Error Feedback          │
         │                   - Re-prompt Model (max 2-3 retries) │
         │                            │                          │
         │                            └───────────┬──────────────┘
         │                                        ▼
         └─────────────────┬──────────────────────┘
                           │
                           ▼
                  Symbolic Music IR (MusicSong)
                  - Monophonic tracks (Lead, Harmony, Bass, Perc)
                  - Named pitches (e.g. C4, D#2), step durations
                           │
                           ▼
                  POKEY IR (IRSong)
                  - AUDF frequency dividers (64 kHz / 15 kHz / 1.79 MHz; Poly4 $C0 15-step tuning)
                  - AUDC distortion bytes ($A0 pure, $C0 poly4, $80 noise, $40/$20/$00)
                  - v1 ADSR/octave_pulse or v2 macros, pitch env, vibrato, glide, arp, PROGRAM_CHANGE
                  - Speed divisor (frames_per_tick @ 50 Hz PAL)
                           │
         ┌─────────────────┴─────────────────┬──────────────────────────────┐
         ▼                                   ▼                              ▼
 [Software Synthesis]                 [MADS 6502 Exporter]       [Decoupled Re-Arrangement]
  pokey_synth.py / frame_simulator     mads_exporter.py           arrange_song() /
  - Emulated POKEY registers           - SoA tables (v1 / v2)     Studio GUI / generate_arrangements.py
  - 44.1 kHz 16-bit mono WAV           - Compact event streams    - Query bundled catalog (31 profiles)
  - Volume normalization               - --player-version v1|v2   - Auto-match 8/16-bit & MIDI
         │                                   │                    - Render WAV + XEX (+ .arrangement.json)
         ▼                                   ▼
   Audio Preview (.wav)               MADS Assembler (find_mads())
                                       - Links player.asm + music_data.asm
                                       - Configures Zero Page ($80..$F2; default $80)
                                       - Sets memory origin ($0400..$BFFF; default $6000/$8000)
                                             │
                                             ▼
                                     Atari XEX Executable (.xex)
                                     - Interactive ANTIC Mode 2 UI
                                     - Real-time MM:SS timer & VU meters
                                     - Key mute toggle ($02FC)
```

---

## 5. Non-AI Mode vs. AI Mode

### A. Non-AI Mode (Procedural / Deterministic)
In Non-AI mode, music is synthesized algorithmically via **Composer v4** without network access or LLM inference.
- **Profiles:**
  - `title`: Hymnic, melodic lead, structured 4-channel harmony.
  - `exploration`: Slower tempo, modal scales (Dorian/Mixolydian), breathing textures.
  - `action`: Fast tempo (130--170 BPM), syncopated driving bass, 16th-note percussion groove.
  - `funny`: Bouncy, staccato articulations, sudden pitch leaps, humorous accents.
  - `dungeon`: Dark, low registers, ostinato lines, **16-bit pure tone bass coupling** on Channels 1+2.
  - `ending`: Resonant major/modal chordal voicings, march-style cadences.
- **Controls:** Seed (`--seed`), root key (`--key`), tempo (`--tempo`), intensity (`--intensity`), motivic variation level (`--variation`), length (`--length` short/medium/long).
- **Execution:** Zero external dependencies, deterministic outputs, instant generation ($< 0.1\text{ s}$).

### B. AI Mode (LLM Directed)
In AI mode, an LLM acts strictly as a **symbolic composer and arranger**. The model does **NOT** generate 6502 opcodes or direct hardware register values.
- **Model Role:** Generates a structured composition in either **canonical JSON** (`AICompositionDoc`) or compact **Music DSL** (`.dsl`).
- **Input Formats (`--format`):**
  - `json` (default): Schema-constrained JSON representation.
  - `dsl`: Ultra-compact, line-oriented Music DSL (~49.4% token reduction in empirical benchmarks), parsed directly and losslessly into `AICompositionDoc`. Since `v0.26.0`, DSL instruments can reference the SSOT catalog directly with `INSTRUMENT <id> catalog=<instrument_id>` (short form `cat=`).
- **Providers (`--provider`):**
  - `deepseek` (default) / `openai`: Connects to DeepSeek (`api.deepseek.com`), OpenAI, or compatible endpoints via `OpenAICompositionProvider` using Structured Outputs (`beta.chat.completions.parse` or JSON object fallback).
  - `mock`: Offline deterministic mock provider supporting canned success and repair scenarios.
- **Prompting & Quality Controls:** `--prompt-profile [classic|rich]`, `--tempo-grid [describe|exact]`, `--plan-first`, `--quality-passes N`, `--rhythmic-density [low|medium|high|extreme]`, and `--use-instrument-catalog`.
- **Arrangement Features:**
  - `form_plan`: High-level architectural plan (e.g. `rondo_variation`, `ternary_variation`).
  - `role`: Pattern classification (`intro`, `theme`, `variation`, `contrast`, `bridge`, `breakdown`, `fill`, `outro`).
  - `variation_of`: Explicit thematic derivation linking variation patterns to base themes.
  - `texture_notes`: Dynamic instrumentation shifts (e.g. "bass and drums breakdown").

---

## 6. Composition Data Model (`AICompositionDoc` v1)

All AI and import workflows operate on the versioned `atari-music-composition` schema defined in `src/atari_music/ai/schema.py` (serving as the Single Source of Truth, regardless of whether input was JSON or Music DSL):

```json
{
  "format": "atari-music-composition",
  "version": 1,
  "metadata": {
    "title": "Dungeon Depths",
    "author": "AI Composer",
    "key": "A",
    "mode": "dorian",
    "bpm": 90,
    "duration_seconds": 64.0
  },
  "hardware": {
    "channels": 4,
    "use_16bit_bass": true
  },
  "instruments": [
    {
      "id": "lead",
      "name": "Square Lead",
      "character": "bright_lead",
      "attack_frames": 1,
      "decay_frames": 4,
      "sustain_vol": 12,
      "release_frames": 6
    },
    {
      "id": "deep_bass",
      "name": "16-bit Sub Bass",
      "character": "bass"
    },
    {
      "id": "perc",
      "name": "Noise Snare",
      "character": "percussion"
    }
  ],
  "patterns": [
    {
      "id": "ThemeA",
      "length_steps": 16,
      "role": "theme",
      "channels": {
        "1": [
          {"step": 0, "note": "A3", "instrument": "lead", "duration": 4, "volume": 14},
          {"step": 4, "note": "C4", "instrument": "lead", "duration": 4, "volume": 14},
          {"step": 8, "note": "E4", "instrument": "lead", "duration": 8, "volume": 12}
        ],
        "2": [],
        "3": [
          {"step": 0, "note": "A1", "instrument": "deep_bass", "duration": 16, "volume": 14}
        ],
        "4": [
          {"step": 4, "note": "C5", "instrument": "perc", "duration": 2, "volume": 10},
          {"step": 12, "note": "C5", "instrument": "perc", "duration": 2, "volume": 10}
        ]
      }
    },
    {
      "id": "ThemeA_var",
      "length_steps": 16,
      "role": "variation",
      "variation_of": "ThemeA",
      "channels": { ... }
    }
  ],
  "sequence": ["ThemeA", "ThemeA_var", "ThemeA"],
  "loop_point": 0
}
```

### Key Schema Elements:
1. **`patterns` & `channels`:** Channel keys can be 1-based (`"1".."4"`) or 0-based (`"0".."3"`). The engine normalizes them to 1..4.
2. **`events`:** Each event must specify `step` (0-indexed offset within pattern), `note` (standard pitch name e.g. `"A3"`, `"F#2"`, or rest `"---"`/`"REST"`), `instrument` (matching an ID in `instruments`), `duration` ($\ge 1$), and `volume` ($0..15$).
3. **Monophony Constraint:** Overlapping notes on the same channel within a pattern are strictly illegal (`step + duration > next_step`).
4. **`sequence` & `loop_point`:** The playback order is an array of pattern IDs. `loop_point` defines the zero-based index in `sequence` to jump back to when the end is reached.
5. **16-Bit Bass Coupling (`use_16bit_bass: true`):** Hardware Channels 1 and 2 are joined (`AUDCTL = $10`). Channel 1 holds the combined 16-bit frequency divider, while Channel 2 is a hardware slave and must have **no independent active notes**.

---

## 7. 3-Tier Validation & Composition Repair Loop

Every composition passes through the 3-Tier Validator (`src/atari_music/ai/validation.py`):

```text
┌────────────────────────────────────────────────────────────────────────┐
│ Tier 1: Schema Validation (MusicCompositionSchemaError)                │
│ - JSON structure, required fields, format == "atari-music-composition" │
│ - Version == 1, valid types, ranges (BPM 40..250, channels 1..4)       │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ PASS
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│ Tier 2: Musical Validation (MusicCompositionValidationError)           │
│ - Strict channel monophony (NOTE_OVERLAP check)                        │
│ - Valid note strings, pitch bounds (playable POKEY frequencies)        │
│ - Pattern duration bounds: step + duration <= length_steps             │
│ - Reference integrity: instrument IDs exist, pattern IDs in sequence   │
│ - Sequence validity: non-empty, loop_point in range                    │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ PASS
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│ Tier 3: Hardware Validation (MusicIRValidationError)                   │
│ - Max 4 simultaneous POKEY channels                                    │
│ - 16-bit bass pairing conflicts (BASS16_CHANNEL_CONFLICT on Ch1+Ch2)    │
│ - 4-bit volume range (0..15)                                           │
│ - Distortion modes ($A0 pure, $C0 4-bit poly, $00 5-bit poly noise)    │
└────────────────────────────────────────────────────────────────────────┘
```

### The Composition Repair Loop
When an AI provider generates a document with errors:
1. Validator generates a structured `ValidationReport` accumulating all issues with exact paths (e.g. `patterns[ThemeA].channels[1].events[2]`).
2. `ValidationReport.format_feedback()` generates a precise markdown correction prompt containing error codes (`NOTE_OVERLAP`, `INVALID_NOTE`), locations, and an explicit preservation directive: *"Preserve all valid parts of the existing composition. Modify ONLY what is necessary to resolve the reported validation errors."*
3. The client calls the provider again with the invalid composition and feedback (up to `max_retries`, default: 3).

---

## 8. Output Artifacts Deep Dive

### A. Music Data (`music_data.asm` — Format `v1` & `v2`)
Generated by `export_mads_asm(result, format_version=1 | 2)` in Python (or CLI `--player-version auto|v1|v2`). Formatted as Structure-of-Arrays (SoA) for $O(1)$ 6502 indexed addressing (full binary spec in [docs/reference/song-format-v2.md](docs/reference/song-format-v2.md)):
- **`SONG_FORMAT_VERSION = 1` (Legacy 4-Instrument Header — 6 bytes):**
  - `frames_per_tick` (`.byte`): VBLANK tick divider (e.g. 3..6 frames per step @ 50 Hz).
  - `audctl_mode` (`.byte`): POKEY `AUDCTL` register configuration (`$00` for 8-bit, `$10` or `$50` for 16-bit bass, `$01` for 15 kHz clock).
  - `instruments_ptr` (`.word`): Pointer to v1 instrument table (6-byte records per channel: `distortion`, `attack_frames`, `decay_frames`, `sustain_vol`, `release_frames`, `mod_flags`).
  - `sequence_ptr` (`.word`): Pointer to sequence word list terminated by `$FFFF`.
- **`SONG_FORMAT_VERSION = 2` (Multi-Instrument Macro, Vibrato, Glide & Arpeggio Engine):**
  - Selected automatically by CLI `--player-version auto` (via `song_requires_v2()`) when v2 features exist, or forced via `--player-version v2` / `format_version=2`.
  - Supports up to `32` instruments (`MAX_V2_INSTRUMENTS = 32`), explicit `initial_ch_inst[0..3]`, deduplicated shared transient macros (`1..8` steps of 4 bytes), signed 8-bit pitch envelopes, delayed vibrato (`core_v2_iter2`, `v0.24.0`), and 4-byte 0-tick extended track commands `[$00, $00, opcode, param]`:
    - `$01` (`OPCODE_PROGRAM_CHANGE`): switch channel instrument (`0..N-1`).
    - `$02` (`OPCODE_GLIDE`): per-note pitch glide from previous sounding note (`IRNote.glide_rate`, `v0.24.0`).
    - `$03` / `$04` (`OPCODE_ARP_A` / `OPCODE_ARP_B`): chord arpeggio extra note dividers (`IRNote.arpeggio_offsets` or catalog `arpeggio`, `v0.25.0`).
  - `--player-version v1` enforces strict `v1` output and raises `FormatVersionError` / `InstrumentPlanError` if any v2 feature is required.
- **Pattern Track Lists:** 4 words per pattern pointing to `ch1_data`, `ch2_data`, `ch3_data`, `ch4_data`.
- **Track Event Streams:** Compact 3-byte note/rest events (`[audf, duration_ticks, volume]`) plus optional 4-byte extended commands in `v2`, terminated by `.byte $FF`.

### B. Relocatable 6502 Player (`player.asm`)
The player source at `src/atari_music/asm/player.asm` (bundled in the release wheel, with a byte-identical copy in root `player.asm`) is written in official MOS 6502 assembly (MADS syntax) and has **zero hardcoded memory addresses**.

#### Public API:
```asm
music_init        ; Inputs: X = song_data low byte, Y = song_data high byte
                  ; Initializes song pointers, resets envelopes/macros, silences POKEY.
music_play        ; Starts or unpauses playback.
music_stop        ; Stops playback and silences all 4 POKEY audio channels.
music_update      ; Advances sequencer, envelopes, macros, vibrato, glide, and arpeggios.
                  ; MUST be called exactly once per 50 Hz VBLANK frame.
music_is_playing  ; Returns A=1 if playing, A=0 if stopped/paused.
```

#### Zero Page Requirements:
Requires exactly 10 bytes in Zero Page (`PLAYER_ZERO_PAGE_BYTES = 10`). Default base is `$80` (`$80..$89`, valid range `$80..$F2` when keeping `$8A..$8D` screen pointers separate in standalone XEX builds).
To relocate to another Zero Page area in your project:
```asm
PLAYER_ZP_BASE = $90    ; Relocate player Zero Page pointers to $90..$99
icl 'player.asm'
```

#### The one hard limit: the player must be strictly smaller than 2560 bytes
The project's only byte limit applies to the **assembled player** (code + BSS runtime state), and it is
**exclusive** — a player of exactly `2560` bytes fails (raised from `2048 B` in `v0.25.0` to make room for chord arpeggios). Measured through
`atari_music.player_budget.measure_player_size(DEFAULT_PLAYER_ASM, mads)`,
the player currently assembles to **2129 bytes** (`431 bytes` headroom under `2560 B`, including `147 B` BSS RAM).

Observed VBI CPU cycles (`py65`, out of `35,568` cycles per 50 Hz PAL frame):
- Format v1 baseline: `490..1524` cycles (`~809` avg).
- Format v2 steady active (4 channels with macros + pitch envelopes): `1117..2572` cycles.
- Format v2 worst-case single tick (all 4 channels switching instrument + glide + arpeggio + vibrato start): `~8720` cycles (`< 9000` test budget).

Three other quantities are *not* bounded by the `2560 B` player limit, and must not be conflated with it:

| quantity | bounded by 2560? |
| :--- | :--- |
| assembled player (code + runtime state) | **yes — strictly below** |
| exported song data (patterns, sequence, instrument table) | no — separate POKEY-IR budget |
| complete `.xex` file (harness + player + song data) | **no — not bounded at all** |
| loaded segments (`org` addresses and lengths) | no — bounded by the Atari memory map |

Use `atari_music.player_budget.player_size_limit_ok(size)` / `check_player_size(size)` / `find_mads()` rather than comparing against a hardcoded number.

#### XEX memory layout is validated, not the file size
Because the file's size is not a criterion, `build-xex` parses the container MADS emitted
(`atari_music.xex_layout`) and judges the **address ranges**:

- user segments must lie entirely inside `$0400-$BFFF` — below is zero page, the hardware
  stack and the OS/DOS vectors this binary itself uses (RUN `$02E0/$02E1`, IOCBs `$0340-$03BF`,
  the `$02C6`/`$02C8`/`$02FC` shadows, the player's zero page); above is OS kernel ROM
  (`$C000-$CFFF`), hardware registers (`$D000-$DFFF`, including POKEY) and OS ROM
  (`$E000-$FFFF`). `AGENTS.md` §3.1: user code and data must end at or below `$BFFF`;
- `$A000-$BFFF` (the BASIC ROM window) is permitted on purpose — the project relocates there;
- two segments may never claim the same memory (the loader writes them in file order);
- the RUN/INIT vector blocks are loader protocol and are exempt.

A failure removes the binary just written and names the segment, its range and the reason. See
[docs/reference/xex-memory-layout.md](docs/reference/xex-memory-layout.md) and
[docs/reference/xex-verification.md](docs/reference/xex-verification.md).

---

## 9. CLI Reference

The CLI entrypoint is `atari-music` (or `python -m atari_music`).

### Global Option: `--log-level`
Accepts `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` (case-insensitive).
- **Default:** `WARNING` (ensures zero console clutter; stdout is clean for data pipelines).
- **Stream:** Logs are directed to `sys.stderr`.
- **Secret Redaction:** API keys (`sk-...`) and Authorization headers are automatically redacted in all log messages.

```bash
# Global options before subcommand:
atari-music --log-level DEBUG compose --profile action --output-wav test.wav
atari-music --env-file custom.env ai-compose --style "dungeon" -o dungeon.json

# Or as options directly on ai-compose:
atari-music ai-compose --env-file custom.env --provider openai --log-level DEBUG --style "dungeon" -o dungeon.json
```

### Core Commands

#### 1. `compose` (Procedural Non-AI Generator)
```bash
atari-music compose \
    --profile action \
    --seed 301 \
    --key G \
    --tempo 140 \
    --length medium \
    --intensity 0.8 \
    --variation 0.5 \
    --output-wav action.wav \
    --output-json action.json \
    --output-asm action_data.asm
```

#### 2. `ai-compose` (LLM Composition Generator)
```bash
# Generate canonical JSON composition:
atari-music ai-compose \
    --style "dark dungeon exploration" \
    --mood mysterious --mood tense \
    --duration 75.0 \
    --bpm 88 \
    --channels 4 \
    --use-16bit-bass \
    --provider openai \
    --model deepseek-flash \
    --format json \
    --max-retries 3 \
    --output dungeon.json

# Generate compact Music DSL composition (--format dsl):
atari-music ai-compose \
    --style "dark dungeon exploration" \
    --format dsl \
    --output dungeon.dsl

# Generate richer composition with PAL timing grid, rhythmic density, pre-planning & musical critique:
atari-music ai-compose \
    --format dsl \
    --prompt-profile rich \
    --style "boss fight" \
    --key E \
    --mode phrygian \
    --bpm 140 \
    --duration 40 \
    --use-16bit-bass \
    --rhythmic-density high \
    --tempo-grid exact \
    --plan-first \
    --quality-passes 1 \
    --use-instrument-catalog \
    --output boss.dsl
```

#### 3. `import-json` (Validate, Render & Export Composition JSON)
```bash
atari-music import-json dungeon.json \
    --output-wav dungeon.wav \
    --output-asm dungeon_data.asm \
    --output-ir dungeon_pokey.json
```

#### 4. `import-dsl` (Validate, Render & Export Music DSL)
```bash
atari-music import-dsl dungeon.dsl \
    --output-wav dungeon.wav \
    --output-asm dungeon_data.asm \
    --output-ir dungeon_pokey.json \
    --output-json canonical_dungeon.json
```

#### 5. `export-mads` (Convert POKEY IR JSON to MADS ASM)
```bash
atari-music export-mads dungeon_pokey.json -o dungeon_data.asm
```

#### 6. `build-xex` (Directly Compile Composition JSON or DSL to Atari XEX)
```bash
# From JSON (MADS and player.asm are auto-detected by default):
atari-music build-xex dungeon.json \
    --format json \
    --output dungeon.xex \
    --player-address 0x6000 \
    --music-address 0x8000 \
    --zp-base 0x80

# From Music DSL (including DSL files with INSTRUMENT <id> catalog=<id>):
atari-music build-xex dungeon.dsl \
    --format dsl \
    --output dungeon.xex
```
> Note: `player.asm` is resolved automatically from (1) current working directory, (2) repository root, and (3) wheel package data (`atari_music/asm/player.asm`), or via `--player-asm`. MADS is resolved via `--mads`, `ATARI_MUSIC_MADS`, `tools/mads/mads[.exe]`, or `mads` on `PATH`.


#### 7. `analyze` (Analyze Musical & Hardware Properties of Composition JSON)
```bash
# Human-readable terminal report (rhythm, melody, harmony, POKEY hardware, SHA-256 fingerprint):
atari-music analyze dungeon.json

# Include macro-structural form analysis (deduced form, repetition, diversity):
atari-music analyze dungeon.json --structure

# Machine-readable JSON output for automated agent pipelines:
atari-music analyze dungeon.json --json
atari-music analyze dungeon.json --structure -o analysis.json
```

#### 8. `list-instruments`, `inspect-instrument`, `validate-instruments` (SSOT Instrument Catalog — 31 Profiles / 25 Behaviors)
```bash
# List curated instruments & compatibility with target backend (xex_v2, xex_v1, wav):
# Includes 8 core_v1, 18 core_v2_iter1 (incl. CMC+ & Rhytmizer drums; rhytmizer_closed_hihat is default v2 perc),
# 3 core_v2_iter2 (lead_pure_vibrato, chord_arp_major, chord_arp_minor), and 2 experimental_deferred profiles.
atari-music list-instruments --target xex_v2

# Machine-readable JSON catalog (includes midi_range, waveform_family, preferred_clock_hz,
# required_audctl_bits, poly4_safe_tuning, and envelope per profile):
atari-music list-instruments --target xex_v2 --json

# Inspect full hardware constraints, envelope, transient macro / vibrato / arpeggio & per-target diagnostics:
atari-music inspect-instrument perc_kick_tight --json

# Verify src/atari_music/instruments/catalog.json integrity (works from wheel install too):
atari-music validate-instruments
```

#### 9. `arrange` (Decoupled Channel Instrument Re-Arrangement)
```bash
# Re-arrange an existing composition JSON (AICompositionDoc or IRSong) with SSOT profiles
# without invoking any AI provider or modifying notes/durations/tempo/sequence:
atari-music arrange dungeon.json \
    --channel-instrument 1=bass_16bit_pure \
    --channel-instrument 3=lead_attack_bite \
    --channel-instrument 4=perc_snare_crisp \
    --program-change-policy replace \
    --player-version v2 \
    --output-wav arranged.wav \
    -o arranged.xex

# Compile untouched original composition instruments with legacy v1 player ("vanilla"):
atari-music arrange dungeon.json \
    --player-version v1 \
    --output-wav vanilla.wav \
    -o vanilla.xex
```

#### 10. `atari-music-studio` (Optional PySide6 Desktop GUI)
```bash
# Launch Studio (requires `pip install "atari_music[studio]"` or `pip install -e ".[studio]"`):
atari-music-studio examples/songs/Vaults-of-Nhyrmeth.dsl
```
Provides interactive per-channel SSOT catalog assignment, A/B comparison, persistent presets (`~/.atari_music_studio/presets/`), on-demand PCM WAV preview (`Render Preview` in `TransportBar`), and validated Atari `.xex` export with companion `.asm` and `.arrangement.json` manifest files.

#### 11. `generate_arrangements.py` (Unified Smart Batch Runner)
Standalone stdlib Python script (`generate_arrangements.py` in repository root) replacing legacy 8-bit/16-bit PowerShell scripts:
- Queries `atari-music.exe list-instruments --target xex_v2 --json`.
- Accepts `.dsl` (auto-converted via `atari-music.exe import-dsl`) or `.json` (`AICompositionDoc` / `IRSong`).
- Automatically detects 16-bit (`CH1+CH2` joined) vs. 8-bit bass and analyzes per-channel role (`bass`, `melody`, `harmony`, `percussion`), MIDI range (`midi_min..midi_max`), note durations, and pitch variety.
- Scores and ranks compatible channel combinations into numbered files `01_<slug>.wav/.xex` .. `06_<slug>.wav/.xex` plus `vanilla.wav/.xex` (`--player-version v1`), and writes full match rationale to `<output-dir>/arrangements.log`.

```bash
# Dry-run: analyze composition, score candidates, and write arrangements.log only:
python generate_arrangements.py -i examples/songs/wybierak-2.dsl -o output/w2 --dry-run

# Render ranked arrangements (.wav + .xex) + arrangements.log from any working directory:
python generate_arrangements.py \
    -i .\examples\ai\action_fast.json \
    -o .\output\action_fast \
    -m tools\mads\mads.exe
```


---

## 10. Debugging, Logging & Stream Separation

### Architectural Rule: Strict Separation of Logs and Composition Data

`atari-music-composer` maintains a strict architectural boundary between diagnostic logging and composition output data:

1. **Python `logging` Exclusively for Diagnostics:** All application diagnostics, network telemetry, and validation notices use Python's standard `logging` framework (or CLI informational echoes directed to `stderr`).
2. **`stderr` for Diagnostics, Never `stdout`:** All log records and diagnostic messages are emitted strictly to `stderr`. They **must never** contaminate `stdout`.
3. **Clean, Parseable `stdout`:** When `stdout` is used for machine-readable output (such as piping `ai-compose` output), it contains **only** the requested data/result (valid JSON) and remains cleanly parseable by tools (`jq`, Python `json.loads`) independently of the active `--log-level` (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`).
4. **Composition Artifacts Separated from Logs:** Composition data and generated artifacts (`.json`, `.asm`, `.wav`, `.xex`) are completely decoupled from diagnostic logs. Output files written to disk contain pure artifact data without log banners.
5. **No Semantic Changes under `--log-level DEBUG`:** Enabling `--log-level DEBUG` increases the volume of diagnostic information sent to `stderr` but **never** alters the semantic content, structure, or formatting of composition outputs on `stdout` or in files.
6. **Dual-Stream Contract for Agent Integration:** Agents integrating this tool into automated pipelines or external subagents must treat diagnostic logs (`stderr`) and composition artifacts (`stdout` or generated files) as two separate, independent data streams.
7. **Diagnostic Only (No LLM Log Scraping):** Debug logging of LLM/API requests and responses (payloads, token stats, timings) is strictly for diagnostics; it **must never** be relied upon or parsed as an output interface. Always use the structured composition JSON.
8. **Universal Secret Redaction:** Secret masking and redaction apply at all times to diagnostic logging. Even under `--log-level DEBUG`, API keys, Bearer tokens, and sensitive headers are guaranteed to be redacted before emission to `stderr`.

#### Practical Piping Example

Redirect machine-readable composition JSON from `stdout` while diagnostic logs stream cleanly to `stderr`:

```bash
# Diagnostic logs (API payload, validation results, repair attempts) go to stderr.
# Clean, validated JSON composition goes to stdout -> composition.json.
atari-music --log-level DEBUG ai-compose \
    --style "dark dungeon exploration" \
    --duration 45.0 \
    --provider openai \
    --model deepseek-flash > composition.json

# composition.json is 100% valid JSON and immediately parseable:
jq .format composition.json
# Output: "atari-music-composition"
```

### What is logged in `DEBUG`:
1. **API Endpoint & Parameters:** Target base URL (sanitized), model name, message count, message roles, and temperature.
2. **Payload:** The complete JSON payload sent to the LLM.
3. **API Response:** Received HTTP response ID, approximate character size, and latency.
4. **Structured Parsing:** Indicates whether native structured parsing (`beta.chat.completions.parse`) succeeded or if JSON object fallback parsing was invoked.
5. **Validation Diagnostics:** Full list of validation issues found by category, machine-readable code, and exact JSON path.
6. **Repair Loop Trace:** Attempt index, feedback text transmitted to the model, and resolution status.
7. **Credentials Safety:** Any string matching API keys (`sk-...`) or Bearer tokens is masked to `sk-x...xxxx` or `[REDACTED]` prior to emission.

---

## 11. Typical Workflows

### Workflow A: Generate Procedural Music (Non-AI)
```bash
# Generate action music in G minor at 145 BPM, export both audio preview and 6502 assembly:
atari-music compose --profile action --seed 1234 --key G --tempo 145 --output-wav action.wav --output-asm action_data.asm
```

### Workflow B: Generate and Validate Music with AI (LLM)
```bash
# Configure environment (.env or environment variable):
export AI_API_KEY="sk-your-key-here"
# (Legacy variables DEEPSEEK_API_KEY and OPENAI_API_KEY are also supported)
# Optional: export AI_PROVIDER=deepseek AI_BASE_URL=https://api.deepseek.com AI_MODEL=deepseek-flash

# Generate composition JSON using AI provider with auto-repair:
atari-music ai-compose \
    --provider openai \
    --model deepseek-flash \
    --style "ancient temple exploration" \
    --duration 60.0 \
    --use-16bit-bass \
    --output temple.json

# Convert validated JSON into playable WAV and 6502 assembly:
atari-music import-json temple.json --output-wav temple.wav --output-asm temple_data.asm
```

### Workflow C: Compile a Standalone Executable (XEX) for Altirra or Real Atari
```bash
# Compile composition JSON directly to XEX executable (requires MADS assembler):
atari-music build-xex temple.json -o temple.xex --player-address 0x4000 --zp-base 0x80
# Run temple.xex in Altirra or copy to SD card (SIO2SD/FujiNet) for real hardware.
```

### Workflow D: Integrating Music into an External Atari 6502 Game
1. Generate `music_data.asm` using Workflow A or B.
2. Copy `player.asm` and `music_data.asm` into your game source tree.
3. Include them in your main game file:

```asm
; --- In your game's main assembly file ---
    org $3000                   ; Game code origin

init_game:
    ; 1. Point X/Y to song data and initialize
    ldx #<song_data
    ldy #>song_data
    jsr music_init
    jsr music_play

    ; 2. Enable VBLANK interrupt or hook into your game frame loop
    cli
    rts

game_vblank_hook:
    ; 3. Call music_update ONCE every 50 Hz frame
    jsr music_update
    rts

; --- Include Player and Music Data ---
PLAYER_ZP_BASE = $80            ; Customize Zero Page if $80-$89 is occupied
    icl 'player.asm'            ; 2129 bytes assembled (code + BSS, limit < 2560 B)
    icl 'music_data.asm'        ; song data (Format v1 or v2)
```

### Workflow E: Structural & Repetition Analysis of a Composition
```python
from atari_music.ai import load_composition_json, analyze_composition_structure

doc = load_composition_json("temple.json")
metrics = analyze_composition_structure(doc)

print(f"Repetition Ratio    : {metrics.repetition_ratio:.1%}")
print(f"Material Reuse      : {metrics.material_reuse_ratio:.1%}")
print(f"Thematic Variations : {metrics.variation_count}")
print(f"Transitions/Fills   : {metrics.transition_fill_count}")
print(f"Deduced Form        : {metrics.form.compact_form}")
print(f"Form Archetype      : {metrics.form.archetype}")
```

### Workflow F: Debugging a Failed AI Composition Request
```bash
# Run with --log-level DEBUG to view raw prompts, validation errors, and feedback:
atari-music --log-level DEBUG ai-compose \
    --provider openai \
    --model deepseek-flash \
    --style "complex jazz fusion" \
    --output debug_out.json
```

### Workflow G: Working with Music DSL (Import, Export, Catalog Instruments & Compilation)
```bash
# 1. Generate Music DSL via LLM:
atari-music ai-compose --provider openai --format dsl --style "fast arcade" -o arcade.dsl

# 2. Optional (v0.26.0+): bind SSOT catalog profiles directly in .dsl:
#    INSTRUMENT lead catalog=lead_pure_vibrato
#    INSTRUMENT chords cat=chord_arp_minor
#    INSTRUMENT perc catalog=rhytmizer_snare

# 3. Import DSL and export both audio WAV and canonical JSON:
atari-music import-dsl arcade.dsl --output-wav arcade.wav --output-json arcade.json

# 4. Direct compilation of DSL to Atari XEX executable (auto-selects Format v2 when catalog instruments need it):
atari-music build-xex arcade.dsl --format dsl -o arcade.xex
```

```python
# Python API:
from atari_music.ai import load_composition_dsl, export_music_dsl, build_xex_from_composition

# Load and validate DSL file:
doc = load_composition_dsl("arcade.dsl")

# Export to canonical DSL string:
dsl_text = export_music_dsl(doc)

# Compile to XEX directly from DSL file:
build_xex_from_composition("arcade.dsl", output_path="arcade.xex", format="dsl")
```

### Workflow H: Decoupled Re-Arrangement & Smart Batch Processing (`arrange` & `generate_arrangements.py`)
```bash
# 1. Inspect available compatible instruments as structured JSON:
atari-music list-instruments --target xex_v2 --json

# 2. Run the adaptive batch arranger on a Music DSL or JSON song:
#    - Detects 16-bit vs 8-bit bass and actual roles/MIDI ranges on CH1..CH4
#    - Outputs ranked 01_... .. 06_... WAV/XEX (v2) + vanilla WAV/XEX (v1) + arrangements.log
python generate_arrangements.py -i examples/songs/wybierak-2.dsl -o output/w2 -m tools/mads/mads.exe

# 3. Inspect matching scores, per-channel statistics, and exact CLI commands:
cat output/w2/arrangements.log
```

---

## 12. Agent Guidance & Heuristics

When acting as an AI assistant on an Atari music task, follow these guidelines:

1. **Non-AI vs. AI Preference:**
   - If the user wants standard, deterministic, retro game chiptunes (e.g. background music for an action or dungeon game), **use Composer v4 (`atari-music compose`)**. It requires no API keys, executes instantly, and is guaranteed to pass all hardware constraints.
   - If the user wants custom styles, specific narrative moods, complex multi-thematic forms, or text-driven creativity, **use AI mode (`atari-music ai-compose`)**.
2. **Never Edit `player.asm` Internals for Song Changes:**
   - Musical changes (notes, tempo, instruments, volumes) belong in `music_data.asm` or the composition JSON. Never alter `player.asm` to modify song logic.
3. **Respect Memory Limits ($BFFF OS Boundary):**
   - On Atari XL/XE with OS enabled, user RAM ends at `$BFFF`. Ensure player and music data reside below `$C000`. Default addresses (`$4000` or `$6000`) are safe.
4. **Zero Page Allocation Safety:**
   - The player uses 10 Zero Page bytes (`PLAYER_ZP_BASE + 0..9`). If the user's project uses `$80..$89`, define `PLAYER_ZP_BASE = $90` (or another free 10-byte block in `$80..$F2`) before including `player.asm`.
5. **16-bit Bass Pairing Rules:**
   - If `use_16bit_bass` is enabled, Channel 2 is hardware-paired to Channel 1. Channel 2 **must not** contain independent note events in any pattern.
6. **MADS Dependency Awareness:**
   - Compiling `.xex` binaries requires MADS (auto-discovered via `--mads`, `ATARI_MUSIC_MADS`, `tools/mads/mads[.exe]`, or `mads` on `PATH`). If MADS is not present in the environment, you can still generate `.wav` previews and `.asm` data files without error.
7. **Always Use `--log-level DEBUG` When Troubleshooting:**
   - If `ai-compose` fails or returns unexpected results, activate `--log-level DEBUG` to inspect the exact validation codes returned by the 3-Tier engine.
8. **Treat Logs and Artifacts as Disjoint Data Streams:**
   - In automated agent pipelines or scripts, always capture `stdout` (or file outputs) for pure composition data and direct `stderr` to operational logs. Never attempt to scrape composition data from diagnostic logs, and never expect diagnostic messages in `stdout`.
9. **Decouple Composition from Instrumentation (`arrange` & `generate_arrangements.py`):**
   - Never re-invoke an AI LLM just to test different POKEY timbres or drum sounds. Save the validated composition once (`.dsl` or `.json`), query `atari-music list-instruments --target xex_v2 --json`, and iterate offline using `atari-music arrange` or `python generate_arrangements.py`.
   - Do **not** hardcode fixed channel numbers for roles in 8-bit songs (`CH1..CH4` roles vary across compositions, and `CH4` may hold harmony rather than percussion); inspect actual channel roles and MIDI ranges before assigning `--channel-instrument` (prefer `bass_15khz_pure` when 8-bit bass descends below MIDI 46, and keep `CH2` unassigned when `uses_16bit_bass` is true).
10. **Installing Outside the Repository Checkout:**
    - When working in another Atari 6502 project, install a pre-built release wheel directly from https://github.com/grzes71/atari-music-composer/releases (the wheel bundles both `catalog.json` and `player.asm`).

