# Sepang (Pajko's, with KMT's treatment) for F1 25: standing rules

Pajko's Sepang under `bahrain24` (EA's dormant Sepang slot), fixed by KMT through 1.1.5
(`../kuwait-f1-mod/docs/reviews/SEPANG.md`, scripts in `../kuwait-f1-mod/tools/audit/community/sepang/`). From 1.1.6 it
is carried on here, brought to the standard of the user's later tracks (Dubai, Aragón, Delhi, Road America, Watkins
Glen). The sibling repositories are checked out next to this one.
- **Never change anything in those repositories.** Run their tools in place through `tools/sepang/` (`common.py` puts
  them on the path after this folder), or copy them here.

- **The method:** Dubai's `docs/CONSTITUTION.md` and the lessons of every sibling. When lessons conflict, the most recent
  wins, or the one with evidence. A finding counts only if it agrees with EA's stock tracks and files, or rests on a
  measurement or an in-game drive.
- **Ship code: `bahrain24`** (the author's choice; EA's own Sepang slot). Swofty id `kmt.sepang`.
- **Private build, for the user's own use only** (Pajko's track): `*_PRIVATE.swoftyaddon`, never published, never
  committed. Only scripts, measurements and docs are committed; the base addon and the game files stay out of git.
- **Deliverables:** the Swofty addon only (as every track since 26 Nov).
- **Colours: never desaturate.** Cars stay 1.5 m from the white lines (`SHRINK_M = 1.5`). No mesh simplification.
- **The Malaysian flag:** 14 red and white horizontal stripes, red at the top; the blue canton at the hoist with the
  yellow crescent and 14-point star.
- Split zips over 400 MiB, with the manifest at the zip root and a sha256 for every build. Always give the Windows
  `copy /b` join and `certutil` commands.
- **Never make a drastic change without confirming it first and explaining its implications.** One build answers one
  question.
- AI pace records are laid out from the **timing line** (`origin_test.py` median within ±10 m). The AI car model is
  EA's (KMT 1.1.3).
- **The AI's level is measured by Dubai's yardstick** (records ÷ physics on the track's own line, against EA's 28
  tracks: `tools/sepang/measure.py`) and set with one factor (`tools/sepang/level.py`), braking zones keeping their
  deceleration. Gates before every zip (`tools/sepang/build_s116.sh`): every step inside EA's p10–p90, difficulty 60
  on EA's median, braking within 5% of EA's at every step, slider ÷ records = 1, `ai.pace` not FAIL.
- Race pace comes from the AI records and brake lines, not the slider or `lb_min_time` (Dubai 116–122);
  `difficulty_ratio` is left alone.
- Don't ship a fix for a felt problem until a measurement differs from stock, predicts the symptom's direction and
  ranks the tracks as the user does; otherwise ask for a recording or offer an A/B.
- ERS: race harvest cap 1.42 MJ/km of the AI lap; qualifying at the net-zero rule's cap.
- **Every lesson learned is documented** in `docs/LESSONS_SEPANG.md`, in the same commit as its fix.
- Every shipped build: its sha256 recorded in the repo (`builds/README.md`), and its base track file kept. Never
  delete the user's source files without asking. No model identifiers in commits.

- **The fleet playbook and gates (9 Dec 2026).** At the start of a session read `../Dubai-Autodrome/docs/PLAYBOOK.md` §0–§3 and §6 (§0: working on a budget; §7: the rulings where lessons conflict; §8.3: symptom → first suspect). Before every zip run `../Dubai-Autodrome/tools/gates/trackgates.py` with this track's config (`tools/gates/README.md` there; copy `configs/watkins_glen.json`). Both are on Dubai-Autodrome's branch `claude/epic-mccarthy-q4tedp` until merged.
