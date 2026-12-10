# S119 / Swofty 1.1.9: the AI from T9 to T10 on the road as it is (10 Dec 2026)

**The question:** do the AI (and the Track Acclimatisation targets that follow them) now take the exit of T9 into
T10 at a speed a car on this road can hold, so the boxes there can be purple without spinning?

The user (10 Dec, on 1.1.8): spinning when accelerating from T9 towards T10 whatever the setup; the two boxes after
T9 never purple, "any quicker I get spun out". They chose this build (1.1.9b) over easing the boxes alone.

1.1.8 with only the AI pace records changed from T9's slowest point to past T10, and the slider and `lb_min_time`
re-derived from them (1.1.6's rule). Everything else is 1.1.8's. Recipe: `tools/sepang/build_s119.sh`.

## 1. The files

| File | Bytes | sha256 |
|---|---|---|
| `Sepang - 1.1.9 KMT_PRIVATE.swoftyaddon` (joined) | 1,097,220,837 | `bf74f66fb5e13b42c920c4a5836d2ea6dfb87b177bc84c3890d2ae0768b2f4db` |
| `.part0` | 419,430,400 | `f33b4840c6e2290ae156bbd153e3cbf24f1e40fb0e99af5f9f9ed39ca5b20cb4` |
| `.part1` | 419,430,400 | `9f22b3dbe110aaad3cb01b1f2a3defdcddb8c8dcc93e3be5fa5e5c081adf8411` |
| `.part2` | 258,360,037 | `e7799c5cb2a797e4306e568eed7cdc8afa2ff225af05029e03d2b50ffc711b90` |
| `bahrain24.erp` inside | — | `9cb9faad7ebcf9cdff2426cf70cfcddbf4a6a8224a735e2e8b0806f326bd1dbf` |
| `manifest.json` inside | — | `acf954ea35a4a70f38f4e2cb278011a707181336aa19f46d21f21a4f99e42360` |

## 2. Join and check (Windows)

    copy /b "Sepang - 1.1.9 KMT_PRIVATE.swoftyaddon.part0" + "Sepang - 1.1.9 KMT_PRIVATE.swoftyaddon.part1" + "Sepang - 1.1.9 KMT_PRIVATE.swoftyaddon.part2" "Sepang - 1.1.9 KMT_PRIVATE.swoftyaddon"
    certutil -hashfile "Sepang - 1.1.9 KMT_PRIVATE.swoftyaddon" SHA256

The hash must read `bf74f66f…f4db`. Remove 1.1.8 from Swofty first (both are `kmt.sepang`).

## 3. The road (measured on the collision along the AI line, `t9t10.json`)

From T9's apex (~3,155 m on the track line from the timing line): the road climbs at up to 7–8%, crests at
~3,215 m (vertical radius ~970 m) and leans to the inside of the line's bend towards T10 (off-camber: the road falls
to the outside) by up to ~3–5% round 3,215–3,250 m, ~1% by 3,300 m, while the car accelerates from ~85 to ~225 km/h.
The AI's records there had been driven on a flat road (KMT's re-time on EA's flat car tables).

## 4. The change (`tools/sepang/t9t10.py`)

From each record's slowest point at T9 to 3,340 m, each record keeps its own effort (its acceleration over what the
car could do on a flat road there, at most 1) and what the car can do becomes what it can do on this road: grip scaled
by the normal load the crest takes away (a dip adds nothing), the off-camber's g·sin added to the sideways load,
acceleration the smaller of the engine's (EA's table) and the grip left over from cornering, less g × the grade, and
the cornering speed capped by the grip left. Past 3,340 m each record accelerates at its own effort until it meets its
old speed. Braking untouched; nothing quicker anywhere.

McLaren 2026, the fastest record at each step (light fuel, full ERS), km/h at the boxes:

| | Lap | T9 apex box 3,186 | 3,220 | T9 exit box 3,260 | T10 box 3,312 | T10 exit box 3,392 |
|---|---|---|---|---|---|---|
| Difficulty 60, 1.1.8 → 1.1.9 | 87.63 → 87.80 s | 100 → 99 | 145 → 142 | 185 → 181 | **221 → 205** | 255 → 245 |
| Difficulty 100, 1.1.8 → 1.1.9 | 83.94 → 84.27 s | 103 → 99 | 150 → 142 | 191 → 181 | **226 → 205** | 260 → 245 |

The AI loses 0.17 s a lap at difficulty 60 and 0.33 s at 100, all of it here. Across all 49,536 records the median
lap is 0.1 s longer; the largest drop at one point is 21.7 km/h.

## 5. Gates (all PASS, `gates.json`)

Every step inside EA's p10–p90; difficulty 60 at EA's median (+0.07%); braking within 5% of EA's (worst −4.4%);
slider ÷ records = 1 (the slider re-derived: `manifest_values.json`; `lb_min_time` 88.104 → 87.731);
`ai.pace` PASS (the first build failed it: a speed jump of 7 km/h in one sample where the cornering cap lifted, from an
effort ratio above 1; capped at 1). New (`t9_check.json`): only the VPTimes changed in the track file and only the
slider times and `lb_min_time` in the manifest; no record quicker anywhere; every change between T9 and past T10;
every braking zone unchanged. Cue onsets unchanged (`cue_shift.json`). Timing-line origin −2 m.

## 6. To check in game

- Track Acclimatisation: the T9-exit and T10 boxes should now be purple at a speed you can hold.
- A race: the AI out of T9 should no longer pull away there; the lap is otherwise 1.1.8's.
- Not done: the boxes themselves were not moved (1.1.9a); if they still sit in the worst of the traction zone, that is
  the next step.
