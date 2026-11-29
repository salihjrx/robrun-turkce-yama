"""Kalici ayarlar (ayarlar.json). Panelden degisir, calisirken aninda uygulanir."""
import json, os, threading

from yollar import veri

PATH = veri("ayarlar.json")

# Performans profilleri: (ekran kontrol araligi, en kisa OCR araligi, kucuk yazi buyutme)
PROFILLER = {
    "Hafif (en yuksek FPS)": (0.5, 1.2, 1.0),
    "Dengeli": (0.3, 0.8, 1.0),
    "Hizli (en az gecikme)": (0.15, 0.45, 1.25),
}
FONTLAR = ["Segoe UI", "Bahnschrift", "Arial", "Tahoma", "Verdana", "Calibri"]
RENKLER = {"Otomatik": None, "Beyaz": "#ffffff", "Sari": "#ffe14d", "Acik mavi": "#8fd3ff", "Siyah": "#111111"}

VARSAYILAN = {
    "profil": "Dengeli",
    "font": "Segoe UI",
    "kalin": True,
    "boyut": 100,          # yazi boyutu yuzdesi
    "saydamlik": 100,      # katman opakligi yuzdesi
    "renk": "Otomatik",
    "kenarlik": False,     # kutularin etrafina ince cizgi
    "panel_acilista": True,
    "bilinmeyen_kaydet": True,
}


class Ayarlar:
    def __init__(self):
        self._lock = threading.Lock()
        self.d = dict(VARSAYILAN)
        try:
            with open(PATH, encoding="utf-8") as fh:
                self.d.update({k: v for k, v in json.load(fh).items() if k in VARSAYILAN})
        except Exception:
            pass
        if self.d["profil"] not in PROFILLER:
            self.d["profil"] = "Dengeli"
        self.surum = 0  # degisince artar; cizim tarafi buna bakip yeniden cizer

    def __getitem__(self, k):
        return self.d[k]

    def set(self, k, v):
        with self._lock:
            if self.d.get(k) == v:
                return
            self.d[k] = v
            self.surum += 1
            try:
                with open(PATH, "w", encoding="utf-8") as fh:
                    json.dump(self.d, fh, ensure_ascii=False, indent=2)
            except Exception:
                pass

    @property
    def profil(self):
        return PROFILLER[self.d["profil"]]
