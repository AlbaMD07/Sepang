# Sepang's career practice programmes (8 Dec 2026)

The user (8 Dec): the programmes' parameters in Driver Career practice "are not optimized for this track".

## 1. The database rows: already EA's

F1 25 keeps the programmes' tuning in ten per-track tables (KMT `addons/kuwait-career/track_tables.json`):

| Table (2025 and 2026 each) | Fields |
|---|---|
| fuel management | lap time ×, fuel to save ×, pass / excellent ×, difficulty × |
| ERS management | lap time ×, pass / excellent battery delta, difficulty × |
| qualifying pace | pass / excellent ×, tyre wear progress |
| race pace evaluation | target time ×, difficulty × |
| tyre wear (two tables) | time × per compound, wear × per compound, full-bar ×, short-race lengths, usable range |

On EA's 26 stock tracks these are one set of values everywhere, except Monaco and Baku: their lap-time and
target-time multipliers are 0.005 looser (street tracks). Sepang's rows are Bahrain's (KMT 1.1.0, `copy_from_track
bahrain`), and every one of its 66 fields is EA's majority value (`data/practice_programmes_ea.json`, from the user's
database as Delhi's audit dumped it). Nothing there is Sepang-specific in EA's own data, so nothing changes.

## 2. The targets: they scale from the AI's pace, which was too quick

The multipliers act on the track's own lap, fuel and battery (KMT SEPANG.md 1.1.0). The lap is the AI's pace at the
player's difficulty: the slider (`ai_track_difficulties`), which EA defines as the records' own laps (slider ÷ records
= 1 on Sepang). Sepang's AI was 1–4% quicker than EA's against the car's physics (`builds/s116/NOTES.md` §3). So every
lap-time target (fuel, ERS, qualifying pace, race pace) asked for 1–4% more than the same programme on the user's other
tracks. That is ~1.8 s a lap at difficulty 60.

1.1.6 puts the AI, and with it the slider, at EA's level at every step: the targets follow.
To confirm in game: the targets in 1.1.6 against the same programme on another track at the same difficulty.

## 3. Track acclimatisation: Sepang's own from 1.1.7

| | EA's Bahrain | KMT, Dubai, Aragón, Watkins Glen | Sepang 1.1.5–1.1.6 (Pajko) | Sepang 1.1.7 |
|---|---|---|---|---|
| `track_data` layer (`GeneralTrackData` → `trackAcclimatisation`) | yes | yes | **no** (51 layers in `bahrain24_common.wep`) | `sepang-track_data.layer`, after `sepang-ai.layer` |
| `practice_programs/track_acclimatisation/<name>.taprogram` | yes (15 corners, 34 gates) | yes, on the track's own corners (KMT `route7.taprogram`) | **no** | `kmt_sepang.taprogram`, 15 corners, 38 gates |

Built by `tools/sepang/taprogram.py` from Bahrain's own two files (`wep/bahrain_common.erp` in the user's
`Dubai_game_files.zip`), checked by `tools/sepang/ta_check.py`. The corners and gates are in `builds/s117/NOTES.md` §3.

## 4. How EA lays a programme out (measured on Bahrain's)

- `CornerData` holds `practice_programmes_25` and `_26`, the same corners in each.
- A corner's `Apex` gates sit at `Position progressDelta` = fraction of the trackspace `main` line from its knot 0
  (the timing line). Bahrain's gates fall on its corners by this reading and by no other.
- The pattern: one gate ~100 m before the apex (turn-in), one at the apex (peak curvature), one 60–100 m after (exit);
  two where the next corner is close; Speed minimum 0.75, optimum 0.90 (0.85 at T1's apex).
- `UIMarker Position x, y` is the apex on the track map: the trackspace knots' bounding square ×1.02, x from z and y
  from x (KMT `route7`; fits Bahrain's markers to ~3% of the map).
- `DRSActivationSettings/MarkerParameters` holds one `offset_N` per DRS (`_25`) or overtake (`_26`) zone.
