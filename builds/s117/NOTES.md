# S117 / Swofty 1.1.7: Sepang's own Track Acclimatisation programme (9 Dec 2026)

**The question:** does Driver Career's Track Acclimatisation now run on Sepang's own corners?

1.1.6 plus two resources and one changed: nothing else. The AI records, slider, `lb_min_time`, ERS and every other file
are byte for byte 1.1.6's. Built from 1.1.6's track file with the user's `bahrain_common.erp` (from
`Dubai_game_files.zip`, 9 Dec). Recipe: `tools/sepang/build_s117.sh` (reproduced byte for byte).

## 1. The files

| File | Bytes | sha256 |
|---|---|---|
| `Sepang - 1.1.7 KMT_PRIVATE.swoftyaddon` (joined) | 1,097,581,106 | `e7af2833c3b8734071eefaf03591ac91baecae0aa5bfa1af0e4a7909557ce13b` |
| `.part0` | 419,430,400 | `803a31d9a17e03ca00a792a77b6de7da802896445368a79df9e741b176806c7e` |
| `.part1` | 419,430,400 | `777bb3edaa75202b5084f48602b5db83b37e8b846e41e57ceedf326d59f017bb` |
| `.part2` | 258,720,306 | `eb68acdbcd931f296b2281476d57865324a275552f12c2bf14c947feaa4399d9` |
| `bahrain24.erp` inside | — | `cb49f4d59b84912a99a687e5dedc673598f5aea45b133417008cf5641af3bebf` |
| `manifest.json` inside | — | `212ccc661083936f08c4cca2e96cd2cc566c594d2235fd6ffdc3b262292c60e0` (1.1.6's, version 1.1.7) |

## 2. Join and check (Windows)

    copy /b "Sepang - 1.1.7 KMT_PRIVATE.swoftyaddon.part0" + "Sepang - 1.1.7 KMT_PRIVATE.swoftyaddon.part1" + "Sepang - 1.1.7 KMT_PRIVATE.swoftyaddon.part2" "Sepang - 1.1.7 KMT_PRIVATE.swoftyaddon"
    certutil -hashfile "Sepang - 1.1.7 KMT_PRIVATE.swoftyaddon" SHA256

The hash must read `e7af2833…e13b`. Remove 1.1.6 from Swofty first (both are `kmt.sepang`).

## 3. What changed (`tools/sepang/taprogram.py`, `taprogram.json`)

| Resource | |
|---|---|
| `practice_programs/track_acclimatisation/kmt_sepang.taprogram` | added: Bahrain's programme re-laid on Sepang's 15 corners, both seasons (`_25`, `_26`) |
| `tracks/sepang/wep/sepang-track_data.layer` | added: Bahrain's `GeneralTrackData`, `trackAcclimatisation` → the programme above, its own unique id |
| `tracks/bahrain24/wep/bahrain24_common.wep` | the layer listed after `sepang-ai.layer` (Bahrain's order) |

The gates follow EA's own pattern on Bahrain (measured, `docs/PRACTICE_PROGRAMMES.md` §4): one at the apex, one about
100 m before it at turn-in, one 60–90 m after at the exit, 40 m apart from the next corner's. Sweepers over 150 m (T3,
T5, T6, T13) get the apex at their curvature-weighted middle. 38 gates (Bahrain 34). Speeds are Bahrain's
(minimum 0.75, optimum 0.90; T1's apex 0.85, as Bahrain's T1). Each corner's map marker sits at its apex.

| Corner | Apex m | Gates m | AI's slowest point m (km/h) |
|---|---|---|---|
| T1 | 672 | 576, 672 | 674 (83) |
| T2 | 796 | 728, 796 | 780 (80) |
| T3 | 1030 | 848, 1030, 1232 | flat-ish sweeper (165) |
| T4 | 1604 | 1536, 1604, 1676 | 1581 (102) |
| T5 | 1974 | 1810, 1974, 2128 | 2002 (251) |
| T6 | 2208 | 2208, 2328 | 2169 (248) |
| T7 | 2588 | 2522, 2588, 2658 | 2569 (186) |
| T8 | 2698 | 2698, 2766 | — (taken from T7) |
| T9 | 3186 | 3120, 3186, 3260 | 3162 (77) |
| T10 | 3312 | 3312, 3392 | — (accelerating from T9) |
| T11 | 3544 | 3470, 3544, 3624 | 3512 (138) |
| T12 | 3872 | 3792, 3872 | 3856 (261) |
| T13 | 4092 | 3948, 4092 | — (braking into T14) |
| T14 | 4236 | 4162, 4236, 4318 | 4206 (114) |
| T15 | 5172 | 5078, 5172, 5266 | 5164 (86) |

Metres from the timing line along the track's own centre line (5,548.8 m; the AI's line is 5,471.1 m).

## 4. Gates (all PASS, `gates.json`)

1.1.6's five unchanged: every step inside EA's p10–p90, difficulty 60 at EA's median (−0.00%), braking worst −4.4%,
slider ÷ records = 1, `ai.pace` PASS. Timing-line origin −2 m. New: only the world changed and the layer and the
programme were added (`ta_check.json`); the world lists the layer; both seasons read back with 15 corners; every
corner's slowest AI point lies within its gates.

## 5. Not known until the user drives it

- Whether the game takes a programme under a name of its own (`kmt_sepang`). KMT's `route7.taprogram` works the same
  way, but the name is the first suspect if the programme doesn't appear.
- The DRS markers: Bahrain's programme has 3 (`_25`) and 4 (`_26`) offsets. Sepang keeps 2 and 4, one per DRS /
  overtake zone in its own data, with Bahrain's values (where along each zone the marker goes).
- **To check in game:** Driver Career → a Sepang weekend → practice → Track Acclimatisation. The gates should sit on
  Sepang's corners, the map markers on the right corners, and the targets should be reachable.
