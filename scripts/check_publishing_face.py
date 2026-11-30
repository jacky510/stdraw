#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Publishing-face pins: the demos are re-renders, the gallery shots follow them.

Two independent, mechanically decidable gates (2026-11-30):

  1. DEMO PIN — every ``demos/*-2d*.html`` must be byte-identical to a fresh
     render of its source ``.cld`` by the current engine.  The mapping lives in
     ``DEMO_SOURCES`` below; an unmapped demo is a FAIL (never a silent pass):
     a new demo page cannot slip out of the gate by not being listed.
  2. GALLERY PAIRING — ``docs/gallery/manifest.json`` records, per PNG,
     ``sha256(png)`` plus ``source`` + ``sha256(source)`` (the demo page or
     certificate JSON the shot was taken from).  A PNG that no longer matches
     its recorded hash, or a source whose bytes moved while the PNG did not,
     is a FAIL: the published image is then either un-registered or stale.
     PNG bytes themselves are not compared across machines (rasterisation
     differs); only the pairing of "these demo bytes -> this shot" is pinned,
     so the gate needs no screenshot stack.

Fix commands in the failure text.  Stdlib only; renders via ``-m stdraw``.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# demo page -> (source .cld, extra CLI args)  -- the recipe each page shipped with
DEMO_SOURCES = {
    "classic-cld-2d.html": ("examples/classic-cld-growth-and-burden.cld",
                            ["--name", "classic-cld"]),
    "debt-spiral-2d.html": ("benchmarks/corpus/classic/debt-spiral.cld", []),
    "debt-spiral-2d-en.html": ("demos/debt-spiral-en.cld", []),
}

MANIFEST = os.path.join("docs", "gallery", "manifest.json")
GALLERY_DIR = os.path.join("docs", "gallery")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_source(path):
    """Hash of a TEXT source (demo page / certificate JSON), line-ending agnostic.

    The repo stores LF (``core.autocrlf`` gives a CRLF working tree on Windows),
    and CI checks the tree out on Linux, so a raw byte hash of a source file
    differs between the machine that took the screenshot and the machine that
    runs the gate.  The shot is stale or not for *content* reasons only, so the
    source pin hashes CRLF-normalised bytes -- which equal the git blob and are
    therefore identical on every OS.  PNG bytes stay raw (binary).
    """
    with open(path, "rb") as f:
        data = f.read()
    return hashlib.sha256(data.replace(bytes.fromhex("0d0a"), bytes.fromhex("0a"))).hexdigest()


def demo_files():
    out = []
    for name in sorted(os.listdir(os.path.join(ROOT, "demos"))):
        if name.endswith(".html") and "-2d" in name:
            out.append(name)
    return out


def check_demos(failures):
    tmp = tempfile.mkdtemp(prefix="stdraw-face-")
    for name in demo_files():
        pinned = os.path.join(ROOT, "demos", name)
        if name not in DEMO_SOURCES:
            failures.append(
                "FAIL demo pin: demos/%s has no entry in scripts/"
                "check_publishing_face.py DEMO_SOURCES -- add its source .cld "
                "and recipe (an unpinned publishing page is not allowed)" % name)
            continue
        source, extra = DEMO_SOURCES[name]
        outdir = os.path.join(tmp, name)
        cmd = [sys.executable, "-m", "stdraw", "layout", source,
               "--outdir", outdir] + list(extra)
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        if p.returncode != 0:
            failures.append(
                "FAIL demo pin: re-render of %s (for demos/%s) exited %d -- %s"
                % (source, name, p.returncode, (p.stderr or "")[-300:]))
            continue
        fresh = os.path.join(outdir, "demo-2d.html")
        with open(pinned, "rb") as a, open(fresh, "rb") as b:
            same = a.read() == b.read()
        if not same:
            failures.append(
                "FAIL demo pin: demos/%s is not byte-identical to a re-render by "
                "the current engine (stale deliverable) -- rerun `python -m stdraw "
                "layout %s --outdir <tmp> %s` and copy demo-2d.html over demos/%s, "
                "then re-shoot the gallery PNG and update docs/gallery/manifest.json"
                % (name, source, " ".join(extra), name))
        else:
            print("OK  demo pin: demos/%s == fresh render of %s"
                  % (name, source))


def check_gallery(failures):
    gdir = os.path.join(ROOT, GALLERY_DIR)
    mpath = os.path.join(ROOT, MANIFEST)
    if not os.path.exists(mpath):
        failures.append("FAIL gallery: %s is missing -- a gallery image without a "
                        "recorded source is unpinnable" % MANIFEST)
        return
    with open(mpath, encoding="utf-8") as f:
        man = json.load(f)
    entries = {e["png"]: e for e in man.get("images", [])}
    on_disk = sorted(n for n in os.listdir(gdir) if n.lower().endswith(".png"))
    for name in on_disk:
        if name not in entries:
            failures.append(
                "FAIL gallery: %s/%s has no entry in %s -- add {png, sha256, "
                "source, source_sha256} in the same commit as the new shot"
                % (GALLERY_DIR.replace("\\", "/"), name, MANIFEST))
    for name in sorted(entries):
        e = entries[name]
        png = os.path.join(gdir, name)
        if not os.path.exists(png):
            failures.append("FAIL gallery: manifest lists %s but the file is gone" % name)
            continue
        cur = sha256(png)
        if cur != e.get("sha256"):
            failures.append(
                "FAIL gallery: %s/%s bytes differ from the manifest (%s != %s) -- "
                "re-shoot from its source and update %s in the same commit"
                % (GALLERY_DIR.replace("\\", "/"), name, cur[:12],
                   str(e.get("sha256"))[:12], MANIFEST))
            continue
        src = e.get("source")
        spath = os.path.join(ROOT, src) if src else None
        if not spath or not os.path.exists(spath):
            failures.append("FAIL gallery: %s records source %r which does not exist"
                            % (name, src))
            continue
        ssha = sha256_source(spath)
        if ssha != e.get("source_sha256"):
            failures.append(
                "FAIL gallery: source %s changed (%s != %s) but %s was not "
                "re-shot -- the published image is stale; re-shoot it from the "
                "current source and update %s"
                % (src, ssha[:12], str(e.get("source_sha256"))[:12], name, MANIFEST))
        else:
            print("OK  gallery pin: %s <- %s (both hashes match the manifest)"
                  % (name, src))


def main():
    os.chdir(ROOT)
    failures = []
    check_demos(failures)
    check_gallery(failures)
    for line in failures:
        print(line)
    if failures:
        print("publishing-face gate: %d failure(s)" % len(failures))
        return 1
    print("publishing-face gate: OK (every demo page is a re-render, every "
          "gallery shot is paired with its source bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
