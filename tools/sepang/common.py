"""Paths and imports shared by Sepang's tools. KMT's and Dubai's tools are run in place, never edited."""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HOME = REPO.parent
KMT = HOME / "kuwait-f1-mod"
DUBAI = HOME / "Dubai-Autodrome"
DELHI = HOME / "Buddh-F1"
sys.path[1:1] = [str(DUBAI / "tools/dubai"), str(KMT / "tools/package"), str(KMT / "tools/egoformats")]

EA_CURVE = DUBAI / "data/ai_difficulty_ea.json"        # records / physics on 28 EA tracks (Dubai lesson 65)
EA_BRAKE = DELHI / "builds/d2/brkcurve_r0.json"        # EA's hardest-50 m braking per step, ERS mode, mass (median)
REF = "f1_2026_vehicle_package"
