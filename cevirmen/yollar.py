"""Where files live.

Run from source (CEVIRMENI_BASLAT.bat / pythonw cevirmen.py): everything next to the code, as before.
Packaged exe (PyInstaller): the dictionary and icon are read from inside the package; the player's
own files (settings, own translations, logs) go to %LOCALAPPDATA%\\ROBRUN_TR so they survive updates.
"""
import os
import sys

KOD = os.path.dirname(os.path.abspath(__file__))
PAKET = bool(getattr(sys, "frozen", False))
KAYNAK = getattr(sys, "_MEIPASS", KOD) if PAKET else KOD
VERI = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "ROBRUN_TR") if PAKET else KOD
try:
    os.makedirs(VERI, exist_ok=True)
except Exception:
    pass


def kaynak(ad):
    """Read-only file shipped with the program (sozluk.json, simge.ico)."""
    return os.path.join(KAYNAK, ad)


def veri(ad):
    """The player's own file (ayarlar.json, ek_sozluk.json, logs)."""
    return os.path.join(VERI, ad)
