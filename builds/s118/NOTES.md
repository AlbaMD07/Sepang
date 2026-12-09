# S118 / Swofty 1.1.8: the AI turns left into the pit-entry road (9 Dec 2026)

**The question:** do the AI now follow the pit-entry road's left bend into the pit lane, instead of running straight
into the wall?

The user (9 Dec, on 1.1.7): "Most of the cars are crashing as they leave the tarmac into the road that leads to the
entrance of the pit lane; that intermediate tarmac between the actual tarmac and the pitlane is a left hander and the
cars are crashing into the wall ahead of them and not turning left into the pitlane entrance."

1.1.7 plus a change to the AI spline (one corner added) and to the pit block of every AI pace record. Nothing else
changes: the main blocks (the lap), the brake lines, the gates, the limiter zone, the practice programme, every other
file. Recipe: `tools/sepang/build_s118.sh`.

## 1. The files

| File | Bytes | sha256 |
|---|---|---|
| `Sepang - 1.1.8 KMT_PRIVATE.swoftyaddon` (joined) | 1,097,335,159 | `9fc64f4183a425bd5035b90cb67ec9942f90d7348f13c32c0bf280f337e4c6cc` |
| `.part0` | 419,430,400 | `7df752b30e1e155e1572a39e14dd4d62f8188d2cd6ce742f054c8904751e6742` |
| `.part1` | 419,430,400 | `f135e92550829956cb6722f7f3980c263bcf036c0a921dbe0f48159fc91e8cb3` |
| `.part2` | 258,474,359 | `e33606947bc04209fa262350704afbf906f2574830fcee3aca3b185f4c37c383` |
| `bahrain24.erp` inside | — | `de4a00c968fd05c1690b800ea01ff62c2065611d4066f41f38c75a5e61820ca8` |
| `manifest.json` inside | — | `54a29a666f9d6585cc8035f623fed9b1d8db5eebba463044fa07b325a2bb68bb` (1.1.7's, version 1.1.8) |

## 2. Join and check (Windows)

    copy /b "Sepang - 1.1.8 KMT_PRIVATE.swoftyaddon.part0" + "Sepang - 1.1.8 KMT_PRIVATE.swoftyaddon.part1" + "Sepang - 1.1.8 KMT_PRIVATE.swoftyaddon.part2" "Sepang - 1.1.8 KMT_PRIVATE.swoftyaddon"
    certutil -hashfile "Sepang - 1.1.8 KMT_PRIVATE.swoftyaddon" SHA256

The hash must read `9fc64f41…c6cc`. Remove 1.1.7 from Swofty first (both are `kmt.sepang`).

## 3. What was wrong (measured on 1.1.7; the same in KMT's 1.1.5)

- **The road.** The AI's pit route leaves the lap at main 4,970 m and follows the racing line into T15's hairpin. At the
  hairpin's exit it leaves the track onto the pit-entry road (Pajko's `PDT+` surface), which bends left round to the
  pit lane: from pit s 174 to 394 the route turns 185° left without a straight, tightest about 57 m radius at s 304.
  A car that doesn't turn runs straight across the gravel into the outer wall: the user's crash.
- **The brake lines.** Two brake lines stand on that stretch: 908 at s 174 (the hairpin) and 909 at s 304 (the bend).
  Neither lies inside a corner. Every other brake line on Sepang does, and so does every one of EA's (Bahrain 12/12,
  Autopolis 17/17: KMT TEST12 #1). In a race the AI takes its corner speeds from the brake lines (KMT H24, Dubai 64).
- **The pace records.** The pit block (the AI's speeds along the pit route) left the hairpin at 89 km/h and
  accelerated to 147 km/h by s 260, into the bend, then asked for 107 km/h at s 320. KMT H38 crashed on this pattern:
  the AI follows the block between brake lines and brakes only for brake lines.

## 4. The fix (`tools/sepang/pitentry.py`, `pitentry.json`)

- **A corner round 908 and 909** (id 12): from pit gate 342 (s 135.5, four gates before 908, as EA's starts come
  3–17 gates before their brake line) to gate 368 (s 394.0, where the route stops turning). No other corner is
  touched; none overlaps it.
- **Every record's pit block** (50,724 records, 47 files): from the hairpin's slowest point to the corner's end, no
  faster than the bend's own slowest speed (107 km/h); after it, it accelerates again at the AI car's own rate (EA's
  tables) and is never faster than before. The surge was 147–162 km/h; now the bend's peak is 107 km/h.
- **Cost:** the AI's pit-lane time grows by 1.43–1.44 s (44.4 → 45.8 s along the pit route).

## 5. Gates (all PASS, `gates.json`)

1.1.6's five unchanged (the lap records are byte for byte 1.1.7's). Timing-line origin −2 m. New
(`pit_check.json`): every brake line inside a corner; only the AI spline and the VPTimes changed; no pit block speeds
up between the hairpin and the corner's end beyond the bend's own slowest speed; the main blocks, the pit block before
the hairpin and from the 910 line (the limiter) on are 1.1.7's (to 0.05 km/h, the float32 rounding).

## 6. Not touched, noted

- KMT's `pit_system.py` on 1.1.7 also reports a collision face marked `SIGN` within 1.5 m of the pit route at pit
  s ~534 (x 174, z −8…−15: on the straight part of the entry road, past the bend), and 51 of 82 pit gates more than
  0.1 m off the ground (up to 0.23 m; Dubai 119: felt as bumps). Neither fits the user's description (the crash is at the bend);
  if the AI get past the bend and still stop or crash further on, the sign is the next suspect.
- 1.1.6's `level.py` levelled the pit blocks with the lap's factor too, so the limiter zone is 77 km/h (was 79;
  limit 80). Harmless (under the limit); left as it is.

## 7. To check in game

Career practice (where pit stops are frequent) or a race with stops: watch several AI cars into the pits at T15. They
should leave the hairpin, slow for the left bend and follow the road into the pit lane.
