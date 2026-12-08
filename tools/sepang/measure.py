"""Sepang's AI measured against EA's stock tracks, from the track file alone (no game files needed):

  level    the AI's planned lap at each difficulty step / the physics lap of the same car (EA's 2026 McLaren tables,
           which Sepang carries since KMT 1.1.3) on Sepang's own AI line: Dubai's ai_difficulty.curve (lesson 65),
           against EA's 28 tracks (Dubai data/ai_difficulty_ea.json), step by step (EA's tracks have their own steps;
           the i-th step is compared with the i-th)
  braking  the hardest 50 m above 250 km/h per difficulty step, ERS mode and fuel (KMT brkcurve, as Delhi D2),
           against EA's median (Delhi builds/d2/brkcurve_r0.json)
  slider   each package's record laps (Dubai slider.pkg_laps: ERS 0, heaviest, field median) against the manifest's
           ai_track_difficulties times: EA's definition is slider / records = 1
  fom      the generic car's (fom_car) lap / McLaren's at each step

    python measure.py <bahrain24.erp> <manifest.json> <out json>"""
import json
import sys

import numpy as np

import common as C
from egoformats import bxml
from egoformats.erp import Erp
from kuwaitpkg import aigen as A
import ai_difficulty as AD
import slider as SL
import stock_cue as SC


def ea_steps():
    ea = json.loads(C.EA_CURVE.read_text())
    rows = [list(v["ratio"].values()) for v in ea.values() if "ratio" in v and len(v["ratio"]) == 8]
    a = np.array(rows)
    return {q: [round(float(x), 4) for x in np.percentile(a, q, axis=0)] for q in (10, 50, 90)} | {"n": len(rows)}


def level(res):
    car = SC.envelope(res, f"{C.REF}/mclaren/")
    tp, lt = AD.curve(res, car)
    return tp, lt


def hard(res, L):
    """Delhi D2's brkcurve.hard on McLaren 2026's records (KMT's measure)."""
    r = next(r for r in res if r.type == "VPTimes" and f"{C.REF}/mclaren/" in r.name)
    rr = A.vpt_parse(r.fragments[0].data())[0]["recs"]
    diffs = sorted({round(x["head"][2], 3) for x in rr})
    out = {}
    for x in rr:
        h = x["head"]
        if h[3] != 0 or abs(h[6] - 1) > 1e-3:
            continue
        t = np.asarray(x["t"])[None]
        V = A._speeds(t, L)[0][2:-3]
        d = L / (t.shape[1] - 1)
        n = max(1, int(round(50 / d)))
        v0, v1 = V[:-n], V[n:]
        dec = (v0 ** 2 - v1 ** 2) / 100.0
        ok = v0 > 250 / 3.6
        k = f"{diffs.index(round(h[2], 3))},{int(h[4])},{'heavy' if h[1] > 1.05 else 'light'}"
        if ok.any():
            out.setdefault(k, []).append(float(dec[ok].max()))
    return {k: float(np.median(v)) for k, v in out.items()}


def fom_ratio(res):
    def laps(team):
        r = next(r for r in res if r.type == "VPTimes" and f"{C.REF}/{team}/" in r.name)
        L = {}
        for x in A.vpt_parse(r.fragments[0].data())[0]["recs"]:
            h = x["head"]
            if h[3] == 0 and abs(h[6] - 1) < 1e-3 and int(h[4]) == 1:
                L.setdefault(round(h[2], 3), []).append(float(x["t"][-1]))
        return {d: float(np.median(v)) for d, v in L.items()}
    m, f = laps("mclaren"), laps("fom_car")
    return {str(d): round(f[d] / m[d], 4) for d in sorted(set(m) & set(f))}, sorted(f)


def slider(res, man):
    tov = {o["path"]: o["value"] for o in man["activation"]["track_overrides"]}
    out = {}
    for pk in sorted({p.split(".")[1] for p in tov if p.startswith("ai_track_difficulties.")}):
        d, lap = SL.pkg_laps(res, pk)
        t = [float(x) for x in tov[f"ai_track_difficulties.{pk}.time"].split(",")]
        out[pk] = [round(t[i] / lap[x], 4) for i, x in enumerate(d[:7])] if d else None
    return out, float(tov["lb_min_time"]), [float(x) for x in tov[f"ai_track_difficulties.{C.REF}.time"].split(",")]


def measure(erp, manp):
    res = Erp.read(erp).resources
    man = json.loads(open(manp).read())
    sp = A.load_spline(bxml.parse(next(r for r in res if r.type == "AISplineData").fragments[0].data()))
    tp, lt = level(res)
    ea = ea_steps()
    steps = list(lt)
    ratio = [lt[d] / tp for d in steps]
    br = hard(res, sp.main.L)
    eab = json.loads(C.EA_BRAKE.read_text())
    fom, fom_steps = fom_ratio(res)
    sl, lb, ref_t = slider(res, man)
    return {
        "route_m": round(sp.main.L, 1),
        "level": {"phys_s": round(tp, 3), "steps": steps, "lap_s": [round(lt[d], 3) for d in steps],
                  "ratio": [round(x, 4) for x in ratio], "ea_p10": ea[10], "ea_p50": ea[50], "ea_p90": ea[90],
                  "ea_tracks": ea["n"],
                  "vs_ea_median_pct": [round(100 * (r / m - 1), 2) for r, m in zip(ratio, ea[50])],
                  "inside_p10_p90": [bool(lo <= r <= hi) for r, lo, hi in zip(ratio, ea[10], ea[90])]},
        "braking": {k: {"ea": round(eab[k][0], 2), "sepang": round(v, 2), "pct": round(100 * (v / eab[k][0] - 1), 1)}
                    for k, v in sorted(br.items()) if k in eab},
        "fom_over_mclaren": fom,
        "slider_over_records": sl,
        "lb_min_time": lb,
        "lb_over_difficulty_100": round(lb / ref_t[6], 4),
        "ers": man.get("ers"),
    }


if __name__ == "__main__":
    rep = measure(sys.argv[1], sys.argv[2])
    open(sys.argv[3], "w").write(json.dumps(rep, indent=1) + "\n")
    lv = rep["level"]
    print("step        " + " ".join(f"{d:7.3f}" for d in lv["steps"]))
    for k in ("ea_p10", "ea_p50", "ea_p90", "ratio"):
        print(f"{k:11s} " + " ".join(f"{x:7.4f}" for x in lv[k]))
    print("vs median % " + " ".join(f"{x:7.2f}" for x in lv["vs_ea_median_pct"]))
    print("braking worst gentler %", min(v["pct"] for v in rep["braking"].values()),
          "median %", float(np.median([v["pct"] for v in rep["braking"].values()])))
    print("fom/mclaren", rep["fom_over_mclaren"])
    print("slider/records", {k: (min(v), max(v)) if v else None for k, v in rep["slider_over_records"].items()})
    print("lb_min_time", rep["lb_min_time"], "/ difficulty 100", rep["lb_over_difficulty_100"])
