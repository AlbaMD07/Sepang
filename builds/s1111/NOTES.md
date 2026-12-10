# S1111 / Swofty 1.1.11: the race track's rubbered line, at EA's strength (10 Dec 2026)

**The question:** does the race track's tarmac now look like a stock track's, with a rubbered racing line where the
cars drive?

The user (10 Dec, on 1.1.10): "improving the tarmac of the race track itself to make sure it drives well and it is to
the standard of a stock track", then, on the plan, "Go ahead with your plan."

This is 1.1.10 with only the track-info map changed: the texture `ast_trackinfo_a_01_inf.tif` (its image) and the tod
copy `sepang_trackinfo.trackinfotex`. The collision, the mesh, every material, the AI, its records and the manifest's
values are 1.1.10's. Recipe: `tools/sepang/build_s1111.sh` (`trackinfo.py`, then the gates in `trackinfo_check.py`).

## 1. The files

| File | Bytes | sha256 |
|---|---|---|
| `Sepang - 1.1.11 KMT_PRIVATE.swoftyaddon` (joined) | 1,097,173,718 | `45c0a50943422e4d1c73692c7d8302dd8ba70860fd1d8f23d85486e841710061` |
| `.part0` | 419,430,400 | `cd4fca945deabb6c3c0be7aaef7caa35d2d6b91a11a8dfc7341642d08b51426c` |
| `.part1` | 419,430,400 | `77ff399ceee70a4f144a070a8397fd28d5e87f25f698efe994cc195add2b8477` |
| `.part2` | 258,312,918 | `b4cbb97b514507ddb85bb0807a2f63c62c9198aebe669e63f17d42dea640f722` |
| `bahrain24.erp` inside | — | `c44576a5463e69c747962042b095140b5e34b2cc77d79ecb4bccf7fc9fd4aa80` |
| `manifest.json` inside | — | `b3c1d17093d10425f109fe48de39f0766985183334757ad055f6db0132570c53` |

## 2. Join and check (Windows)

    copy /b "Sepang - 1.1.11 KMT_PRIVATE.swoftyaddon.part0" + "Sepang - 1.1.11 KMT_PRIVATE.swoftyaddon.part1" + "Sepang - 1.1.11 KMT_PRIVATE.swoftyaddon.part2" "Sepang - 1.1.11 KMT_PRIVATE.swoftyaddon"
    certutil -hashfile "Sepang - 1.1.11 KMT_PRIVATE.swoftyaddon" SHA256

The hash must read `45c0a509…0061`. Remove 1.1.10 from Swofty first (both are `kmt.sepang`). 1.1.10 is the rollback.

## 3. The drive: left alone, measured (report only)

| | Sepang | EA Bahrain |
|---|---|---|
| bumps under the line, RMS / p99 | 1.5 / 5.0 mm | 1.6 / 5.9 mm |
| twist p99 / max | 1.3 / 7 mm | 9.5 / 50.5 mm |
| steps against the grade > 5 mm, per km | 0 | 5.6 |
| drawn surface minus collision, across the width: p99 / max | 31 / 76 mm | 66 / 117 mm |
| points more than 2 cm / 5 cm apart | 1,106 / 3 of 13,593 | 5,468 / 664 of 12,871 |

The race track's collision is as smooth as EA's or smoother, and its drawn surface sits closer to the collision than
Bahrain's. So nothing there was changed. The largest gaps (5–8 cm) are a few points at s ≈ 2,078 m, 3,222 m and
3,860 m, on the track's edges.

## 4. The look: what was wrong

EA's race asphalt reads its rubber (R), grain (G) and wetness mask (A) from a track-space map through the mesh's own
uv1. Each map was read that way against its own AI line, by distance from the line, as the median R:

| distance from the AI line | 0–0.5 | 0.5–1 | 1–1.5 | 1.5–2 | 2–2.5 | 2.5–3 | 3–4 | 4–5 | 5–7 | 7–10 m |
|---|---|---|---|---|---|---|---|---|---|---|
| Bahrain, fast corners | 255 | 255 | 249 | 163 | 87 | 37 | 5 | 0 | 0 | 0 |
| Bahrain, slow corners | 255 | 255 | 255 | 234 | 143 | 75 | 16 | 0 | 0 | 0 |
| Sepang 1.1.10, fast | 118 | 126 | 123 | 98 | 78 | 60 | 50 | 36 | 19 | 0 |
| Sepang 1.1.10, slow | 146 | 162 | 178 | 177 | 131 | 103 | 66 | 42 | 115 | 231 |
| **Sepang 1.1.11, fast** | 255 | 254 | 248 | 165 | 89 | 40 | 8 | 1 | 0 | 0 |
| **Sepang 1.1.11, slow** | 255 | 255 | 254 | 227 | 143 | 80 | 21 | 1 | 0 | 0 |

- Under the line (< 1 m): Bahrain 254, Sepang 1.1.10 123, 1.1.11 253.
- Off the line (> 5 m): Bahrain 6.7, Sepang 1.1.10 78, 1.1.11 0.
- Share of the lap rubbered (10 m stretches): Bahrain 100%, Sepang 1.1.10 39%, 1.1.11 100%.

So 1.1.10's map was patches of rubber, not a line where the cars drive. Its tod copy was also a different image (R
correlation 0.18); EA's two copies are one image.

## 5. The change (`tools/sepang/trackinfo.py`)

- **R (rubber):** Bahrain's profile above, at each texel's distance to Sepang's AI racing line. It blends from the
  fast to the slow profile between 175 and 125 km/h. A smooth jitter of that distance (0.32 m) gives EA's spread at
  the band's edges.
- **Texel positions:** taken from Sepang's own mesh. The maintrack's 19,770 triangles are sampled (8.8 M points) and
  splatted through their uv1. This covers 92% of the texels; the rest, which nothing draws, take the nearest.
- **G (grain):** Sepang's own, kept.
- **A:** max(R, 105), as both EA's and Sepang's maps.
- **Both copies:** the texture is encoded BC7 with 5 mips (same format and size), and the TGA gets the same image.
  Its header and footer are kept.

No second lines into braking zones: Bahrain's map has none to measure.

## 6. Gates (`gates.json`, all pass)

- Only the map's two resources changed.
- The TGA is the texture's image: BC7 error p99 7 levels, the same as Bahrain's own copies (7–8).
- G is kept, and A = max(R, 105).
- Every distance bin is within 30 levels of Bahrain's; the largest deviation is 7.
- Under the line 253 (gate ≥ 240), off the line 0 (gate ≤ 15), lap rubbered 100% (gate ≥ 90%).

## 7. To test in game

- Is there a darker, rubbered line where you drive, all round, as at a stock track? Is the track either side of it
  clean?
- Wet sessions: A (the wetness mask) follows the line as EA's, so the line should dry first.
- Nothing about the grip or the ride should change (no surface or collision change). If it feels different, say where.
