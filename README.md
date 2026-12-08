# Sepang for F1 25 (scripts, measurements and notes)

Pajko's Sepang International Circuit (under EA's `bahrain24` slot) with KMT's fixes, carried on from KMT 1.1.5. Private
builds for the user's own use; the track's files never go in this repository. Rules: `CLAUDE.md`. Builds:
`builds/README.md`. Lessons: `docs/LESSONS_SEPANG.md`. Practice programmes: `docs/PRACTICE_PROGRAMMES.md`.

Rebuild 1.1.6 from the 1.1.5 addon (siblings `../kuwait-f1-mod`, `../Dubai-Autodrome`, `../Buddh-F1` next to this one;
a Python with numpy, scipy and zstandard):

    PY=python3 sh tools/sepang/build_s116.sh "Sepang - 1.1.5 KMT.swoftyaddon"
