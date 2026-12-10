# S1110 / Swofty 1.1.10: the pit road's tarmac as EA's stock pit lane (10 Dec 2026)

**The question:** does the pit road, from leaving the race track to rejoining it, now feel and look like a stock pit
lane?

The user (10 Dec, on 1.1.9): "replace the tarmac in the pitlane with the pitlane tarmac of stock tracks. Not only the
texture change but also how bumpy it feels", from leaving the race track to rejoining it. The user confirmed the plan
(collision surface, collision and drawn heights, the look) after its implications were set out.

This is 1.1.9 with only three things changed: the collision, the track terrain's mesh (vertex positions, index buffer,
draw ranges) and one material, `sep_pitlane_a`. The AI, its records and the manifest's values are 1.1.9's.
Recipe: `tools/sepang/build_s1110.sh` (`pitroad.py`, then the gates in `pitroad_check.py`).

## 1. The files

| File | Bytes | sha256 |
|---|---|---|
| `Sepang - 1.1.10 KMT_PRIVATE.swoftyaddon` (joined) | 1,097,220,972 | `aa244a7fb0da347de817a6595419005106e5833e392a71d0d41448895b0f0003` |
| `.part0` | 419,430,400 | `1a31d75fa3a07549601a9e5052bad485e34b30f8b354cabca543e2204768cb04` |
| `.part1` | 419,430,400 | `ddd4e6ad2731f6ffedf74d8b7a39304fecb1bb6b93aaef31043fe06a55a1c2f3` |
| `.part2` | 258,360,172 | `03b57cfb1b2d1465647555055628c1dec88472b5898521a3baee69aac7bbe675` |
| `bahrain24.erp` inside | — | `fb9de135820dc7cf6414d620084ff721c611331eebdf7990058a4a668bc4ece6` |
| `manifest.json` inside | — | `07b9ef4f35e9996e92a59eee55df90de1b1e68b9b751a2382fad01fbe0bcffd6` |

## 2. Join and check (Windows)

    copy /b "Sepang - 1.1.10 KMT_PRIVATE.swoftyaddon.part0" + "Sepang - 1.1.10 KMT_PRIVATE.swoftyaddon.part1" + "Sepang - 1.1.10 KMT_PRIVATE.swoftyaddon.part2" "Sepang - 1.1.10 KMT_PRIVATE.swoftyaddon"
    certutil -hashfile "Sepang - 1.1.10 KMT_PRIVATE.swoftyaddon" SHA256

The hash must read `aa244a7f…0003`. Remove 1.1.9 from Swofty first (both are `kmt.sepang`).

## 3. What EA does (Bahrain, the user's game files)

- **Surface:** the pit lane is `SDT+`, the same as the race track. Bahrain uses no `PDT+` anywhere.
- **Look:** the pit lane is drawn with `bah_offtrack_a_01`. It has every parameter of the race track's material
  (`bah_track_a_01_main`); only its info map differs, so there is no rubbered racing line.
- **Ride:** measured as the load the road's shape puts on the car, `v² × curvature`. The pit lane at 80 km/h peaks at
  0.15 g (0.06 g at the 95th percentile). The exit road at 100 km/h peaks at 0.40 g (0.25 g at the 95th percentile).

## 4. The change (`tools/sepang/pitroad.py`)

**The zone.** The zone is the pit surface within 25 m of the AI pit route, from where it leaves the race track
(pit route 249 m) to where it rejoins:
- the pit lane, its boxes, and the entry and exit roads;
- never anything inside the track limits;
- 2,172 collision triangles, 15,106 m².

**1. Surface.** The zone's 2,062 `PDT+` triangles become `SDT+`. `PDT+` is left only in the paddock, beyond 25 m.

**2. Heights.** Two steps:
- A local-plane fit at 2 m takes out the short bumps and keeps the slope and camber.
- Then the profile along the road is smoothed: least curvature at an 8 m scale, with the race track's heights held at
  both joins, so the pit road leaves and rejoins at the track's own height and slope. The change at each station is
  the same across the road, so the camber is kept exactly.
- Any vertex that coincides with a moved road vertex moves with it.
- The ground beside the road (white lines, grass, run-off) follows, fading out over 3 m. This never touches walls,
  the race track, or anything more than 0.5 m above or below the road.
- Largest move: 10 cm, on the entry road's crests.

**3. Drawn road.** Every drawn vertex on the road is moved onto the new collision, keeping its 1.1.9 offset to it. The
ground beside the road follows the same feather. In total 10,566 drawn vertices moved.

**4. Look.** The pit road's run-off asphalt triangles are now drawn with `sep_pitlane_a`: 1,472 triangles, including
22 in the gore at the split. That is Sepang's own pit-lane material, with the same shader, EA textures and vertices.
Its tints and scales are set to the race track material's values, as EA's pit lane is:

| Parameter | Was | Now |
|---|---|---|
| `me_roughTintColour` | 1.0 | 0.65 |
| `me_smoothTintColour` | 0.91 | 0.65 |
| `me_tarmacWSMScale` | 0.3 | 0.5 |
| `me_wetWSMScale` | 0.025 | 0.03 |

The pit road is now the race track's grey rather than a lighter grey. It isn't desaturated: it's a grey tint on grey
asphalt.

## 5. Measured (`pitroad_check.json`)

Measured along the AI pit route:

| Section | Load max: 1.1.9 → 1.1.10 | Load 95th percentile | Bumps under 2 m (std) | EA Bahrain |
|---|---|---|---|---|
| Entry road (100 km/h) | 1.11 → **0.34 g** | 0.48 → 0.21 g | 4.96 → 2.22 mm | exit road: 0.40 / 0.25 g, 2.04 mm |
| Pit lane (80 km/h) | 0.33 → **0.11 g** | 0.13 → 0.04 g | 1.92 → 0.63 mm | pit lane: 0.15 / 0.06 g, 0.9 mm |
| Exit road (100 km/h) | 0.26 → **0.10 g** | 0.06 → 0.04 g | 0.85 → 0.46 mm | exit road: 0.40 / 0.25 g |

All the gates PASS:
- only the expected resources changed;
- the pit road is all `SDT+`;
- every section is within Bahrain's;
- the short bumps are no worse anywhere;
- the race track under the AI line is unchanged (0.0 mm, no surface changed);
- the drawn road stays on the collision (99th percentile 6.8 mm, at most 14 mm; the two meshes are triangulated
  differently, and 1.1.9's own offset there ranges up to 3 cm);
- the road's edges show no step: ground changes by at most 3.5 mm, and no gap opens under a wall's foot;
- KMT's structural check of the terrain mesh passes.

KMT's `pit_system.py` reads the same as on 1.1.9: the garages, their facing, the paths and the markup are unchanged.
The steepest grade between pit gates goes from 3.1% to 2.9%. The sign near pit route 534 and the stale pit gate heights
are 1.1.8's known items, not new.

## 6. To test in game

1. Drive in and out of the pits: feel and sound from T15's split to the merge, and the colour at the split and the
   merge. The entry road's crests at about 285 m and 350 m along the pit route should now be gentle.
2. Look at the white edge lines along the entry road. They now follow the road; tell me if any looks raised or
   broken.
3. Check that the AI still turn into the pit-entry road (1.1.8's fix). The heights moved by up to 10 cm there; the
   AI's line is unchanged.

If anything looks or feels wrong, 1.1.9 is the rollback (one build, one question).
