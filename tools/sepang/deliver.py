"""Sepang's Swofty addon: the user's 1.1.5 addon with the new track file, manifest and version; every other entry copied
byte for byte, in the same order, stored (as 1.1.5). Split at 400 MiB, with the sha256 of the whole and of each part,
and the Windows commands to join and check it (DELIVERY.json).

    python deliver.py <1.1.5 swoftyaddon> <bahrain24.erp> <manifest.json> <version> <out dir> <build notes dir>"""
import hashlib
import json
import sys
import zipfile
from pathlib import Path

PART = 400 * 2**20


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def main(src, erp, man, version, out, notes):
    out, notes = Path(out), Path(notes)
    out.mkdir(parents=True, exist_ok=True)
    name = f"Sepang - {version} KMT_PRIVATE.swoftyaddon"
    dst = out / name
    for old in out.glob("Sepang - *"):
        old.unlink()
    replaced = {"track/bahrain24.erp": Path(erp), "track/manifest.json": Path(man)}
    with zipfile.ZipFile(src) as zi, zipfile.ZipFile(dst, "w", zipfile.ZIP_STORED, allowZip64=True) as zo:
        for info in zi.infolist():
            ni = zipfile.ZipInfo(info.filename, info.date_time)
            ni.compress_type, ni.external_attr = zipfile.ZIP_STORED, info.external_attr
            if info.filename == "swofty.json":
                sw = json.loads(zi.read(info))
                sw["version"] = version
                zo.writestr(ni, json.dumps(sw, indent=2) + "\n")
            elif info.filename in replaced:
                with open(replaced[info.filename], "rb") as f, zo.open(ni, "w", force_zip64=True) as w:
                    for b in iter(lambda: f.read(1 << 22), b""):
                        w.write(b)
            else:
                with zi.open(info) as f, zo.open(ni, "w", force_zip64=True) as w:
                    for b in iter(lambda: f.read(1 << 22), b""):
                        w.write(b)
    with zipfile.ZipFile(dst) as z:
        assert z.testzip() is None
        n = len(z.infolist())
    parts = []
    if dst.stat().st_size > PART:
        with open(dst, "rb") as f:
            k = 0
            while True:
                b = f.read(PART)
                if not b:
                    break
                p = out / f"{name}.part{k}"
                p.write_bytes(b)
                parts.append({"name": p.name, "bytes": p.stat().st_size, "sha256": sha256(p)})
                k += 1
    rep = {"file": name, "bytes": dst.stat().st_size, "sha256": sha256(dst), "entries": n,
           "bahrain24.erp_sha256": sha256(erp), "manifest_sha256": sha256(man), "parts": parts,
           "windows": ([f'copy /b {" + ".join(chr(34) + p["name"] + chr(34) for p in parts)} "{name}"'] if parts else [])
           + [f'certutil -hashfile "{name}" SHA256']}
    notes.mkdir(parents=True, exist_ok=True)
    (notes / "DELIVERY.json").write_text(json.dumps(rep, indent=1) + "\n")
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
