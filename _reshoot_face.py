# -*- coding: utf-8 -*-
"""Publishing-face re-render + gallery re-shoot (placement-balance card).

Follows docs/gallery/manifest.json recipe: Playwright + local Chrome,
device-scale-factor 1, scroll to top, 300ms settle; demo shots at the
pinned viewport sizes; certificate.png clip recipe on the classic demo page.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable

DEMOS = {
    "classic-cld-2d.html": ("examples/classic-cld-growth-and-burden.cld",
                            ["--name", "classic-cld"], 1280, 860),
    "debt-spiral-2d.html": ("benchmarks/corpus/classic/debt-spiral.cld",
                            [], 1280, 920),
    "debt-spiral-2d-en.html": ("demos/debt-spiral-en.cld", [], 1280, 920),
}


def sha_raw(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def sha_text(path):
    with open(path, "rb") as f:
        return hashlib.sha256(
            f.read().replace(b"\r\n", b"\n")).hexdigest()


def render(classic_out):
    for name, (src, extra, _w, _h) in DEMOS.items():
        outdir = os.path.join(classic_out, name)
        cmd = [PY, "-m", "stdraw", "layout", src, "--outdir", outdir] + extra
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        assert p.returncode == 0, (name, p.stderr[-500:])
        shutil.copyfile(os.path.join(outdir, "demo-2d.html"),
                        os.path.join(ROOT, "demos", name))
        print("demo re-rendered:", name)
    # classic certificate json pin
    shutil.copyfile(
        os.path.join(classic_out, DEMOS["classic-cld-2d.html"][0] and
                     os.path.join("classic-cld-2d.html", "certificate.json")),
        os.path.join(ROOT, "demos", "classic-certificate.json"))
    print("certificate pin re-rendered")


def main():
    tmp = tempfile.mkdtemp(prefix="stdraw-face2-")
    render(tmp)
    from playwright.sync_api import sync_playwright
    shots = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True,
                                     args=["--force-device-scale-factor=1"])
        for name, (_src, _extra, w, h) in DEMOS.items():
            page = browser.new_page(viewport={"width": w, "height": h},
                                    device_scale_factor=1)
            page.goto("file:///" + os.path.join(ROOT, "demos", name)
                      .replace("\\", "/"))
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(300)
            png = os.path.join(ROOT, "docs", "gallery",
                               name.replace(".html", ".png"))
            page.screenshot(path=png)
            shots.append(png)
            print("shot:", os.path.basename(png), os.path.getsize(png))
        # certificate.png: classic page, h1 + svg hidden, clip to scrollHeight
        page = browser.new_page(viewport={"width": 1312, "height": 800},
                                device_scale_factor=1)
        page.goto("file:///" + os.path.join(ROOT, "demos", "classic-cld-2d.html")
                  .replace("\\", "/"))
        page.wait_for_timeout(300)
        page.add_style_tag(content="h1{display:none!important}"
                                   "#stdraw-svg{display:none!important}"
                                   "html{overflow:hidden!important}")
        page.wait_for_timeout(200)
        sh = page.evaluate("document.documentElement.scrollHeight")
        page.screenshot(path=os.path.join(ROOT, "docs", "gallery",
                                          "certificate.png"),
                        clip={"x": 0, "y": 0, "width": 1312, "height": sh})
        shots.append(os.path.join(ROOT, "docs", "gallery", "certificate.png"))
        print("shot: certificate.png", os.path.getsize(shots[-1]))
        browser.close()

    # update manifest pins
    man_path = os.path.join(ROOT, "docs", "gallery", "manifest.json")
    man = json.load(open(man_path, encoding="utf-8"))
    src_of = {"classic-cld-2d.png": "demos/classic-cld-2d.html",
              "debt-spiral-2d.png": "demos/debt-spiral-2d.html",
              "debt-spiral-2d-en.png": "demos/debt-spiral-2d-en.html",
              "certificate.png": "demos/classic-certificate.json"}
    for img in man["images"]:
        png = os.path.join(ROOT, "docs", "gallery", img["png"])
        src = os.path.join(ROOT, src_of[img["png"]])
        img["sha256"] = sha_raw(png)
        img["source_sha256"] = sha_text(src)
    man["_meta"]["recipe_note"] = ("re-shot 2026-12-07 by the placement-balance"
                                   " card (same recipe; arrow-midpoint engine)")
    json.dump(man, open(man_path, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("manifest repinned")


if __name__ == "__main__":
    main()
