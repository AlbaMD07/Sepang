# S116 / Swofty 1.1.6: Sepang's AI at the level of the user's other tracks (8 Dec 2026)

**The question:** does Sepang's AI now feel like the AI on the user's other tracks at the same difficulty, and are the
career practice programmes' targets fair?

The user (8 Dec): "fix the AI difficulty in this track to match the other tracks we have worked on and also work on
the programs parameters in driver career mode practice sessions as they are not optimized for this track."
Built from KMT's 1.1.5 (the user's file is exactly KMT's 1.1.5: track file `a3bddedc…`). Recipe:
`tools/sepang/build_s116.sh` (reproduced byte for byte).

## 1. The files

| File | Bytes | sha256 |
|---|---|---|
| `Sepang - 1.1.6 KMT_PRIVATE.swoftyaddon` (joined) | 1,097,579,642 | `543e2956fda22c894f26a2581f50f575ba1c6ebdec59ffa1e465f184d165964f` |
| `.part0` | 419,430,400 | `4e91a9672c7131321e1db0023a6f33999c9033c1903372af2041340e28d67e11` |
| `.part1` | 419,430,400 | `ca0bcfdbb1b2e99a708a4442a7f320a52868ba38cc902aa5533f9c13b4d8f892` |
| `.part2` | 258,718,842 | `2c996cee87488902119e9485f3af8a2746572167d212605b6653f676ec6daa27` |
| `bahrain24.erp` inside | — | `486daa67b340dd0af2d8ad37e5ec21a51c745c6c0aaf5d0a54eb6772ef7a7e9d` |
| `manifest.json` inside | — | `32feb8b7f39553e9e668a956cbfcaea4f9cb776f84a5f632eb516a85bdd6ae63` |

## 2. Join and check (Windows)

    copy /b "Sepang - 1.1.6 KMT_PRIVATE.swoftyaddon.part0" + "Sepang - 1.1.6 KMT_PRIVATE.swoftyaddon.part1" + "Sepang - 1.1.6 KMT_PRIVATE.swoftyaddon.part2" "Sepang - 1.1.6 KMT_PRIVATE.swoftyaddon"
    certutil -hashfile "Sepang - 1.1.6 KMT_PRIVATE.swoftyaddon" SHA256

The hash must read `543e2956…964f`. Remove 1.1.5 from Swofty before adding this one: both are `kmt.sepang` on
`bahrain24`.

## 3. What was wrong

**The AI was quicker than on EA's tracks and the user's other tracks, at every difficulty** (`data/s115/measure.json`).
The yardstick is Dubai's (lesson 65), which Delhi and Aragón use: the AI's planned lap at each difficulty step ÷ the
physics lap of the same car (EA's 2026 McLaren) on the track's own line, against EA's 28 tracks.

| Step (difficulty) | 0.0 | 0.28 | 0.37 | 0.48 | **0.625 (60)** | 0.78 | 0.87 | 1.0 (100) |
|---|---|---|---|---|---|---|---|---|
| EA p10 | 1.343 | 1.250 | 1.222 | 1.191 | 1.154 | 1.119 | 1.104 | 1.096 |
| EA median | 1.376 | 1.279 | 1.242 | 1.212 | 1.172 | 1.144 | 1.127 | 1.115 |
| EA p90 | 1.425 | 1.300 | 1.261 | 1.225 | 1.195 | 1.155 | 1.139 | 1.128 |
| Sepang 1.1.5 | **1.323** | **1.229** | **1.205** | **1.174** | **1.150** | 1.127 | 1.114 | 1.103 |
| Sepang 1.1.6 | 1.348 | 1.252 | 1.227 | 1.196 | **1.172** | 1.149 | 1.135 | 1.125 |

- In 1.1.5, five of the eight steps were below EA's 10th percentile (bold): the AI drove 1–4% nearer the car's limit
  than EA's AI does. At difficulty 60 it was 1.9% quicker than EA's median. Delhi D2 sits at 1.166 there, and Dubai
  was levelled to EA's median.
- **Why KMT's checks missed it.** KMT levelled Sepang with its own yardstick, `aicalib` (target ÷ model). That one
  read it as at EA's level (1.0020 / 1.0068 against 1.0025 / 1.0084). The two yardsticks disagree on Pajko's tracks
  (Delhi lesson 15). The user's standing rule is that Dubai's wins where both rest on EA (it predicted "I smoke the
  AI at 60").

**The practice programmes** (the database rows and the targets): see `docs/PRACTICE_PROGRAMMES.md`.
- Sepang's rows (fuel, ERS, qualifying pace, race pace, tyre wear; 2025 and 2026) already hold EA's values. They are
  Bahrain's, which are the values on 24 of EA's 26 tracks; only Monaco and Baku get looser ones. No change.
- The rows are multipliers on the track's own lap, fuel and battery. The lap the targets scale from was the too-quick
  one, so the targets came out 1–4% harder than on the user's other tracks. 1.1.6 fixes that with the level.
- **Not fixed here:** Sepang has no track-acclimatisation programme. Its worlds have no `track_data` layer and the
  file has no `.taprogram`, while every track built since KMT carries both, with its own corners. Building one needs
  Bahrain's programme and layer from the user's game files (`docs/PRACTICE_PROGRAMMES.md` §3).

## 4. What changed

| Item | 1.1.5 | 1.1.6 | Rule (source) |
|---|---|---|---|
| AI level | difficulty 60 at 1.150 (EA median 1.172); 5 of 8 steps quicker than EA's p10 | every step inside EA's p10–p90; difficulty 60 on EA's median (1.1723) | Dubai 65, Delhi D2 (one factor; difficulty 60 = the step the user races at) |
| How | — | every record ×1.024 in time, except in braking zones: each keeps its own deceleration and its slowest point; it starts 0–10 m later (`tools/sepang/level.py`) | so braking stays at EA's (a plain ×1.024 would leave it 5–8% gentler, past WG 22's 5% mark) |
| Reference lap (McLaren 2026, difficulty 60, ERS 1, 773 kg) | 94.05 s | 95.84 s | |
| Generic car (`fom_car`) | 2.1–2.4% behind McLaren | the same, levelled with the field | Aragón 48 (the equal-performance car) |
| Difficulty slider (`ai_track_difficulties`, 7 packages) | slider ÷ records 1.0000 | re-derived from the new records: 1.0000; ballast steps at the ratios they had | Dubai `slider.pkg_laps` (EA's definition) |
| `lb_min_time` | 88.104 (Bahrain's ratio, 0.956) | 87.669 (0.933 × difficulty 100) | Aragón 25 (EA's 2026 median) |
| ERS race harvest cap | 7.2 MJ (1.32 MJ/km) | 7.769 MJ (1.42 MJ/km of the 5,471 m AI lap) | the user's standing rule |
| ERS qualifying cap, deploy, derate, torque, overtake points | | unchanged (KMT 1.1.3's net-zero values) | |

Nothing else changed: of the track file's 7,629 resources, only the 47 AI pace record sets differ (every other resource's
MD5 is 1.1.5's). Of the addon's 117 entries, 114 are byte for byte 1.1.5's. The 97 Swofty ops are unchanged.

## 5. Gates

| Gate | Result |
|---|---|
| Level inside EA's p10–p90 at every step | PASS (8 / 8; 1.1.5: 3 / 8) |
| Difficulty 60 at EA's median (±0.5%) | PASS (−0.00%) |
| EA braking by difficulty (hardest 50 m above 250 km/h), within 5% | PASS: worst −4.4% (top step, ERS 0, heavy); median −1.6% (1.1.5: −4.0 / −1.2) |
| Slider ÷ records | PASS, 1.0000 in every package |
| `ai.pace` (KMT lint's measure) | PASS: braking at most 1.17 of the car's limit (1.1.5: 1.16), acceleration ≤ +2.5 m/s² |
| Timing-line origin (`origin_test.py`) | −2 m, IQR 5 (gate ±10): unchanged |
| Cue: braking onset / slowest point, 8 heavy zones | onset 0–10 m later; slowest point 0 m |
| Zip | 117 entries test clean; parts rejoin to the sha256 |
| Not run here (no game files in this container) | `dbcheck` / `opcheck` against the user's database: the manifest edits are the same paths 1.1.5 set, with new values only |

## 6. What to test

1. Remove 1.1.5 from Swofty, add 1.1.6. Does it load?
2. **A race at your usual difficulty (60), 5 laps or more**, recorded if you can. Is the gap to the AI as on your
   other tracks? 1.1.6's AI is about 1.9% slower at 60 than 1.1.5's, which is about 1.8 s a lap.
3. **Career practice**: run the fuel, ERS, qualifying-pace and race-pace programmes. Are the targets now as hard as on
   your other tracks? Does Track Acclimatisation appear, and what does it show (see §3)?
4. Braking cues: the red can start up to 10 m later at the heavy stops. Do they still feel right? 1.1.4 confirmed
   them.
