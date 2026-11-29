"""Build the one-click package for friends: a folder with ROBRUN_Turkce_Ceviri.exe (no Python needed)
and a zip of it.

  python -I tools/build_release.py        -> dist/ROBRUN_Turkce_Ceviri_v<SURUM>.zip
"""
import json, os, re, shutil, subprocess, sys, zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SRC = os.path.join(ROOT, "cevirmen")
BUILD = os.path.join(ROOT, "build")
STAGE = os.path.join(BUILD, "kaynak")
DIST = os.path.join(ROOT, "dist")
NAME = "ROBRUN_Turkce_Ceviri"
CODE = ["cevirmen.py", "ocr.py", "sozluk.py", "panel.py", "tepsi.py", "ayarlar.py", "yollar.py"]


def surum():
    m = re.search(r'SURUM\s*=\s*"([^"]+)"', open(os.path.join(SRC, "cevirmen.py"), encoding="utf-8").read())
    return m.group(1)


def main():
    v = surum()
    shutil.rmtree(BUILD, ignore_errors=True)
    os.makedirs(STAGE)
    for f in CODE:
        shutil.copy2(os.path.join(SRC, f), STAGE)
    shutil.copy2(os.path.join(SRC, "simge.ico"), STAGE)
    # the shipped dictionary = game dictionary + the hand-added words (players start with an empty ek_sozluk)
    d = json.load(open(os.path.join(SRC, "sozluk.json"), encoding="utf-8"))
    ek = os.path.join(SRC, "ek_sozluk.json")
    if os.path.exists(ek):
        d.update(json.load(open(ek, encoding="utf-8")))
    with open(os.path.join(STAGE, "sozluk.json"), "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False)

    sep = os.pathsep
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--windowed",
           "--name", NAME, "--icon", os.path.join(STAGE, "simge.ico"),
           "--add-data", os.path.join(STAGE, "sozluk.json") + sep + ".",
           "--add-data", os.path.join(STAGE, "simge.ico") + sep + ".",
           "--collect-all", "winrt", "--collect-all", "rapidfuzz",
           "--hidden-import", "pystray._win32",
           "--exclude-module", "matplotlib", "--exclude-module", "scipy", "--exclude-module", "pandas",
           "--distpath", os.path.join(BUILD, "dist"), "--workpath", os.path.join(BUILD, "work"),
           "--specpath", BUILD, os.path.join(STAGE, "cevirmen.py")]
    print(" ".join(cmd))
    subprocess.run(cmd, check=True, cwd=STAGE)

    out = os.path.join(BUILD, "dist", NAME)
    # PyInstaller names the exe after --name; readme goes next to it
    readme = open(os.path.join(SRC, "BENIOKU.txt"), encoding="utf-8").read().replace("{SURUM}", v)
    with open(os.path.join(out, "BENIOKU.txt"), "w", encoding="utf-8-sig") as fh:
        fh.write(readme.replace("\n", "\r\n"))

    os.makedirs(DIST, exist_ok=True)
    zpath = os.path.join(DIST, f"{NAME}_v{v}.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for base, _, files in os.walk(out):
            for f in files:
                p = os.path.join(base, f)
                z.write(p, os.path.join(NAME, os.path.relpath(p, out)))
    mb = os.path.getsize(zpath) / 1e6
    print(f"OK: {zpath} ({mb:.1f} MB)")


if __name__ == "__main__":
    main()
