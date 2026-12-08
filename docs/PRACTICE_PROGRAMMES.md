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

## 3. Track acclimatisation: Sepang has none of its own (not fixed yet)

| | EA's Bahrain | KMT, Dubai, Aragón, Watkins Glen | Sepang (Pajko) |
|---|---|---|---|
| `track_data` layer (`GeneralTrackData` → `trackAcclimatisation`) | yes | yes | **no** (51 layers in `bahrain24_common.wep`; none is `track_data`) |
| `practice_programs/track_acclimatisation/<code>.taprogram` | yes (15 corners) | yes, laid on the track's own corners (KMT `route7.taprogram`) | **no** |

So no programme ties Track Acclimatisation's corner gates to Sepang's corners. What the game does with a world that has
no `GeneralTrackData` (hides the programme, or falls back to another track's) is not known here; the user's view of
it in 1.1.6 will tell.

**To fix (1.1.7):** KMT's `route7.taprogram` re-fills Bahrain's programme with the track's corners (two gates per
corner, three for long ones, the UI marker at the apex), and a `track_data` layer like Bahrain's points to it. Both
start from Bahrain's own files: `wep/bahrain_common.erp` (its `track_data` layer and
`game_package/practice_programs/track_acclimatisation/bahrain.taprogram`). They are in the user's game-files
collection (`Dubai_game_files.zip`, from Dubai's `tools/collect/COLLECT_FOR_DUBAI.bat`), which is not in this
container. Sepang's corners come from its own AI line (15 corners, as the manifest's `numberOfCorners`).
