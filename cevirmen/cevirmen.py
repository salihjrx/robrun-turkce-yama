"""ROB RUN Turkce ekran cevirmeni v2.

Oyunun ekranini okur (sadece goruntu), Ingilizce yazilari bizim Turkce ceviriyle eslestirir
ve ustune seffaf, tiklanamaz bir katmanda Turkcesini yazar. Oyun dosyalarina / bellegine dokunmaz.

Kisayollar:  F7 = panel   F8 = ac/kapat   F9 (basili) = Ingilizce aslini gor   F10 = cikis
"""
import ctypes, ctypes.wintypes as wt, json, os, queue, re, sys, threading, time, traceback
import tkinter as tk
import tkinter.font as tkfont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from yollar import kaynak, veri  # noqa: E402
SURUM = "2.0"


# ---------- hata kaydi (pythonw ile konsol yok, hatalar dosyaya) ----------
def _hata_yaz(tip, deger, tb):
    try:
        with open(veri("hata_kaydi.txt"), "a", encoding="utf-8") as fh:
            fh.write(f"\n--- {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
            fh.write("".join(traceback.format_exception(tip, deger, tb)))
    except Exception:
        pass


sys.excepthook = _hata_yaz
threading.excepthook = lambda a: _hata_yaz(a.exc_type, a.exc_value, a.exc_traceback)


def _paket_testi():
    """'--test': check that every part loads (OCR, dictionary, Tk, tray, screen capture) without opening
    a window or touching a running copy. Writes paket_testi.txt next to the player's files."""
    from PIL import Image, ImageDraw, ImageFont
    import mss, numpy, pystray  # noqa: F401
    from ocr import ocr_lines, ENGINE
    from sozluk import Sozluk
    out = [f"surum {SURUM}", "ocr dili: " + ENGINE.recognizer_language.language_tag]
    img = Image.new("RGB", (900, 160), (25, 25, 25))
    ImageDraw.Draw(img).text((30, 40), "SELL TO THE FENCE", fill=(240, 240, 240), font=ImageFont.truetype("arial.ttf", 56))
    s = Sozluk(kaynak("sozluk.json"), veri("ek_sozluk.json"))
    out.append(f"sozluk: {len(s.keys)} kayit")
    for l in ocr_lines(img, 1.0):
        out.append(f"okunan: {l['text']!r} -> {s.bul(l['text'])}")
    r = tk.Tk()
    r.withdraw()
    r.update_idletasks()
    r.destroy()
    out.append("tk: tamam")
    with getattr(mss, "MSS", mss.mss)() as sct:
        sct.grab({"left": 0, "top": 0, "width": 40, "height": 40})
    out.append("ekran yakalama: tamam")
    return out


if "--test" in sys.argv:
    try:
        _sonuc, _kod = _paket_testi(), 0
    except Exception:
        _sonuc, _kod = [traceback.format_exc()], 1
    with open(veri("paket_testi.txt"), "w", encoding="utf-8") as _fh:
        _fh.write("\n".join(_sonuc) + "\n")
    sys.exit(_kod)

user32 = ctypes.windll.user32
_k32 = ctypes.windll.kernel32

# ---------- tek kopya: ikinci acilis, calisan kopyanin panelini acar ----------
_k32.CreateMutexW.restype = wt.HANDLE
_k32.CreateEventW.restype = wt.HANDLE
_k32.OpenEventW.restype = wt.HANDLE
_k32.SetEvent.argtypes = (wt.HANDLE,)
_k32.WaitForSingleObject.argtypes = (wt.HANDLE, wt.DWORD)
_KAPAT = "--kapat" in sys.argv  # "cevirmen.py --kapat" = close the running copy cleanly
_MUTEX = _k32.CreateMutexW(None, False, "ROBRUN_TR_Cevirmen_Mutex")
if _k32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
    ev = _k32.OpenEventW(0x0002, False, "ROBRUN_TR_Cevirmen_Cikis" if _KAPAT else "ROBRUN_TR_Cevirmen_Panel")
    user32.AllowSetForegroundWindow.argtypes = (wt.DWORD,)
    user32.AllowSetForegroundWindow(0xFFFFFFFF)  # let the running copy bring its panel to the front
    if ev:
        _k32.SetEvent(ev)
    sys.exit(0)
if _KAPAT:
    sys.exit(0)  # nothing running
PANEL_EVENT = _k32.CreateEventW(None, False, False, "ROBRUN_TR_Cevirmen_Panel")
CIKIS_EVENT = _k32.CreateEventW(None, False, False, "ROBRUN_TR_Cevirmen_Cikis")

from PIL import Image  # noqa: E402
import numpy as np  # noqa: E402
import mss  # noqa: E402
from ocr import ocr_lines  # noqa: E402
from sozluk import Sozluk, norm  # noqa: E402
from ayarlar import Ayarlar, RENKLER  # noqa: E402

# Run below normal priority so the game always gets the CPU first.
_k32.SetPriorityClass(_k32.GetCurrentProcess(), 0x4000)
# Windows OCR spreads over every core; pin us to the last 2 logical CPUs so the game keeps the rest.
try:
    _k32.GetCurrentProcess.restype = wt.HANDLE
    _k32.SetProcessAffinityMask.argtypes = (wt.HANDLE, ctypes.c_size_t)
    _n = os.cpu_count() or 1
    if _n >= 4:
        _k32.SetProcessAffinityMask(_k32.GetCurrentProcess(), 0b11 << (_n - 2))
except Exception:
    pass
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    user32.SetProcessDPIAware()

GAME_TITLE = "ROB RUN"
VK_F7, VK_F8, VK_F9, VK_F10 = 0x76, 0x77, 0x78, 0x79
MOTION = 6.0         # frame diff above this = camera moving (gameplay), not a menu
MOTION_GAP = 3.0     # while moving, OCR at most this often
STICKY = 1.5         # seconds a translation survives OCR missing it on the same page
TEXT_SAME = 0.55     # correlation above this = same text still on screen
SMALL_CHANGE = 1.2   # below this the frame counts as unchanged
REFRESH = 2.0        # re-read an unchanged screen at most this often (timers, counters)
BIG = 24             # px: text taller than this is read from a downscaled frame
KEY = "#ff00fe"      # transparent color
BIL_PATH = veri("bilinmeyenler.json")


def game_rect():
    hwnd = user32.FindWindowW(None, GAME_TITLE)
    if not hwnd or user32.IsIconic(hwnd):
        return None
    r = wt.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(r))
    p = wt.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(p))
    if r.right < 200 or r.bottom < 200:
        return None
    return p.x, p.y, r.right, r.bottom, hwnd


def group_blocks(lines):
    """Merge OCR lines that look like one paragraph."""
    lines = sorted(lines, key=lambda l: (l["y"], l["x"]))
    blocks = []
    for l in lines:
        for b in blocks:
            last = b["lines"][-1]
            gap = l["y"] - (last["y"] + last["h"])
            if (0 <= gap < last["h"] * 0.9 and abs(l["h"] - last["h"]) < last["h"] * 0.35
                    and abs(l["x"] - b["x"]) < last["h"] * 1.5):
                b["lines"].append(l)
                b["w"] = max(b["x"] + b["w"], l["x"] + l["w"]) - b["x"]
                b["h"] = l["y"] + l["h"] - b["y"]
                break
        else:
            blocks.append({"x": l["x"], "y": l["y"], "w": l["w"], "h": l["h"], "lines": [l]})
    return blocks


def anlamli(text):
    """Is this OCR line worth listing as 'untranslated'? (skip numbers, noise, single letters)"""
    q = norm(text)
    harf = sum(c.isalpha() for c in q)
    return 3 <= len(q) <= 160 and harf >= 3 and harf / max(1, len(q.replace(" ", ""))) >= 0.7


user32.RegisterHotKey.argtypes = (wt.HWND, ctypes.c_int, wt.UINT, wt.UINT)
user32.GetMessageW.argtypes = (ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT)
user32.SetForegroundWindow.argtypes = (wt.HWND,)


class Kisayollar(threading.Thread):
    """Global hotkeys (RegisterHotKey). Unlike polling the keyboard, a real hotkey gives this program
    the right to bring its window in front of the game, and the game itself doesn't get the key."""
    TUSLAR = {1: (VK_F7, "panel_tus"), 2: (VK_F8, "toggle"), 3: (VK_F10, "cikis")}

    def __init__(self, cmd):
        super().__init__(daemon=True)
        self.cmd = cmd
        self.basarisiz = set()  # keys another program already owns: polled instead
        self.hazir = threading.Event()

    def run(self):
        for i, (vk, _) in self.TUSLAR.items():
            if not user32.RegisterHotKey(None, i, 0x4000, vk):  # MOD_NOREPEAT
                self.basarisiz.add(vk)
        self.hazir.set()
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x0312 and msg.wParam in self.TUSLAR:  # WM_HOTKEY
                self.cmd.put(self.TUSLAR[msg.wParam][1])


class Worker(threading.Thread):
    def __init__(self, ayar, out):
        super().__init__(daemon=True)
        self.ayar, self.out = ayar, out
        self.s = Sozluk(kaynak("sozluk.json"), veri("ek_sozluk.json"))
        self.enabled = True
        self.donuk = False  # panel open over the game: keep translations still (live preview of settings)
        self.cache = {}
        self.reload = False
        # istatistik (panel okur)
        self.durum = "Başlıyor"
        self.n_ocr = self.n_okunan = self.n_cevrilen = 0
        self.ocr_ms = 0.0
        self.son, self.son_id = [], 0
        # cevrilemeyenler
        self.bil_lock = threading.Lock()
        try:
            d = json.load(open(BIL_PATH, encoding="utf-8"))
            self.bil, self.yoksay = dict(d.get("sayac", {})), set(d.get("yoksay", []))
        except Exception:
            self.bil, self.yoksay = {}, set()
        self.bil_kirli, self.bil_kayit = False, time.time()
        try:  # fuzzy matches seen so far (OCR text -> [turkish, score]), for reviewing wrong matches
            self.bulanik = json.load(open(veri("bulanik_eslesmeler.json"), encoding="utf-8"))
        except Exception:
            self.bulanik = {}

    # ---- cevrilemeyenler ----
    def bil_ekle(self, text):
        t = re.sub(r"\s+", " ", text).strip()
        if not self.ayar["bilinmeyen_kaydet"] or not anlamli(t) or t in self.yoksay:
            return
        with self.bil_lock:
            self.bil[t] = self.bil.get(t, 0) + 1
            self.bil_kirli = True

    def bil_kaydet(self, zorla=False):
        if not self.bil_kirli or (not zorla and time.time() - self.bil_kayit < 15):
            return
        with self.bil_lock:
            d = {"sayac": dict(sorted(self.bil.items(), key=lambda kv: -kv[1])[:3000]), "yoksay": sorted(self.yoksay)}
            self.bil_kirli, self.bil_kayit = False, time.time()
        try:
            with open(BIL_PATH, "w", encoding="utf-8") as fh:
                json.dump(d, fh, ensure_ascii=False, indent=1)
            with open(veri("bulanik_eslesmeler.json"), "w", encoding="utf-8") as fh:
                json.dump(dict(list(self.bulanik.items())[-2000:]), fh, ensure_ascii=False, indent=1)
        except Exception:
            pass

    def bil_sil(self, text, yoksay=False):
        with self.bil_lock:
            if text is None:
                self.bil.clear()
            else:
                self.bil.pop(text, None)
                if yoksay:
                    self.yoksay.add(text)
            self.bil_kirli = True
        self.bil_kaydet(zorla=True)

    def lookup(self, text):
        if text not in self.cache:
            r = self.s.bul(text)
            self.cache[text] = r
            if r and r[1] < 100:  # fuzzy hit: keep a record so wrong matches can be found and fixed
                self.bulanik[text] = [r[0], round(r[1])]
                self.bil_kirli = True
        return self.cache[text]

    def log(self, msg):
        try:
            p = veri("olay_kaydi.txt")
            if os.path.exists(p) and os.path.getsize(p) > 2_000_000:
                os.replace(p, p + ".eski")
            with open(p, "a", encoding="utf-8") as fh:
                fh.write(f"{time.time():.2f} {msg}\n")
        except Exception:
            pass

    def hide(self, why=""):
        self.log(f"HIDE {why}")
        self.last_sig = None
        self.memory = []
        self.out.put(("hide", None))

    @staticmethod
    def crop(img, b):
        """Small grayscale snapshot of the area a translation covers (used to notice that text changed)."""
        x0, y0 = max(0, int(b["x"])), max(0, int(b["y"]))
        x1, y1 = min(img.width, int(b["x"] + b["w"]) + 1), min(img.height, int(b["y"] + b["h"]) + 1)
        if x1 - x0 < 2 or y1 - y0 < 2:
            return None
        a = np.asarray(img.crop((x0, y0, x1, y1)).convert("L").resize((64, 16), Image.BILINEAR), np.float32)
        a -= a.mean()
        n = float(np.sqrt((a * a).sum()))
        return a / n if n > 1e-3 else None

    def still_there(self, m, img):
        """Compare the *shape* of the text (normalized correlation), so a moving background or
        lighting change behind the text doesn't count as a change. Needs 2 misses in a row."""
        c = self.crop(img, m[0])
        if m[4] is None or c is None:
            return True
        same = float((c * m[4]).sum()) > TEXT_SAME
        key = id(m[0])
        if same:
            self.misses.pop(key, None)
            return True
        self.misses[key] = self.misses.get(key, 0) + 1
        return self.misses[key] < 2

    def send(self, rect):
        sig = tuple(sorted((tr, round(b["x"] / 8), round(b["y"] / 8)) for b, tr, *_ in self.memory))
        if sig == self.last_sig:
            return  # nothing changed: don't redraw
        self.log(f"DRAW n={len(self.memory)}")
        self.last_sig = sig
        self.out.put(("draw", (rect, [(b, tr, im) for b, tr, im, *_ in self.memory])))

    def prune(self, rect, img):
        """Drop only the translations whose own text area changed (cheap, no OCR)."""
        keep = [m for m in self.memory if self.still_there(m, img)]
        if len(keep) != len(self.memory):
            self.log(f"PRUNE {len(self.memory) - len(keep)}")
            self.memory = keep
            self.send(rect)

    def publish(self, rect, items, img):
        """Merge fresh OCR results with recent ones so a line OCR misses once doesn't blink out."""
        now = time.time()

        def overlaps(a, b):
            return not (a["x"] + a["w"] < b["x"] or b["x"] + b["w"] < a["x"] or a["y"] + a["h"] < b["y"] or b["y"] + b["h"] < a["y"])

        merged = [(b, tr, im, now, self.crop(img, b)) for b, tr, im in items]
        for old in self.memory:
            if (now - old[3] < STICKY and self.still_there(old, img)
                    and not any(overlaps(old[0], m[0]) for m in merged)):
                merged.append(old)
        self.memory = merged
        self.send(rect)

    def para_lookup(self, text):
        k = ("P", text)
        if k not in self.cache:
            p = self.s.paragraf(text)
            self.cache[k] = p
            if p and p[1] < 100:
                self.bulanik["¶ " + text] = [p[0][:120], round(p[1])]
                self.bil_kirli = True
        return self.cache[k]

    @staticmethod
    def grow(b, lines, used, eng_len):
        """A paragraph matched from part of its lines: pull in the neighbouring lines of the same
        paragraph (even if OCR garbled them) so the whole thing gets covered."""
        lh = sum(l["h"] for l in b["lines"]) / len(b["lines"])
        chars = sum(len(l["text"]) for l in b["lines"])
        want = max(1, round(eng_len / max(1, chars / len(b["lines"]))))
        added = True
        while added and len(b["lines"]) < want + 1:
            added = False
            top, bot = b["y"], b["y"] + b["h"]
            for l in sorted(lines, key=lambda l: l["y"]):
                if id(l) in used or abs(l["h"] - lh) > lh * 0.6 or abs(l["x"] - b["x"]) > lh * 2:
                    continue
                below = 0 <= l["y"] - bot < lh * 1.2
                above = 0 <= top - (l["y"] + l["h"]) < lh * 1.2
                if below or above:
                    used.add(id(l))
                    b["lines"].append(l)
                    x0 = min(b["x"], l["x"])
                    b["w"] = max(b["x"] + b["w"], l["x"] + l["w"]) - x0
                    b["x"] = x0
                    y0 = min(b["y"], l["y"])
                    b["h"] = max(b["y"] + b["h"], l["y"] + l["h"]) - y0
                    b["y"] = y0
                    added = True
                    break
        b["lines"].sort(key=lambda l: l["y"])
        b["para"] = True
        return b

    def translate(self, lines, img):
        items, used, paras = [], set(), {}
        for b in group_blocks(lines):
            if all(id(l) in used for l in b["lines"]):
                continue
            b["lines"] = [l for l in b["lines"] if id(l) not in used]
            full = " ".join(l["text"] for l in b["lines"])
            r = self.lookup(full) if len(b["lines"]) > 1 else None
            if r:
                used.update(id(l) for l in b["lines"])
                items.append((b, r[0], img))
                continue
            # piece of a long wrapped paragraph?
            p = self.para_lookup(full)
            if not p and len(b["lines"]) > 1:
                p = next((x for x in map(self.para_lookup, (l["text"] for l in b["lines"])) if x), None)
            if p and p[3] not in paras:
                used.update(id(l) for l in b["lines"])
                b = self.grow(dict(b, lines=list(b["lines"])), lines, used, p[2])
                paras[p[3]] = b
                items.append((b, p[0], img))
                continue
            if p:  # same paragraph seen in another block: just hide these lines under it
                used.update(id(l) for l in b["lines"])
                continue
            for l in b["lines"]:
                r = self.lookup(l["text"])
                if r:
                    used.add(id(l))
                    items.append(({"x": l["x"], "y": l["y"], "w": l["w"], "h": l["h"], "lines": [l]}, r[0], img))
        for l in lines:
            if id(l) not in used:
                self.bil_ekle(l["text"])
        return items

    def merge_passes(self, big, small):
        """Big-text pass reads small text as garbage. Keep a big line only if it means something
        (dictionary hit) or the small pass found nothing inside it."""
        lines, taken = [], set()
        for b in big:
            inner = [l for l in small
                     if b["x"] <= l["x"] + l["w"] / 2 <= b["x"] + b["w"] and b["y"] <= l["y"] + l["h"] / 2 <= b["y"] + b["h"]]
            if inner and not self.lookup(b["text"]):
                continue  # trust the small-pass reading
            lines.append(b)
            taken.update(id(l) for l in inner)
        lines.extend(l for l in small if id(l) not in taken)
        return lines

    def run(self):
        self.memory, self.last_sig, self.misses = [], None, {}
        last_thumb = prev_thumb = None
        last_ocr_time = 0.0
        with getattr(mss, "MSS", mss.mss)() as sct:
            while True:
                poll, min_gap, small_scale = self.ayar.profil
                time.sleep(poll)
                self.bil_kaydet()
                if self.reload:
                    self.reload = False
                    self.s = Sozluk(kaynak("sozluk.json"), veri("ek_sozluk.json"))
                    self.cache = {}
                    self.memory, self.last_sig, last_thumb = [], None, None
                    self.out.put(("hide", None))
                if not self.enabled:
                    self.durum = "Kapalı"
                    last_thumb = None
                    continue
                if self.donuk:
                    self.durum = "Panel açık"
                    last_thumb = None
                    continue
                g = game_rect()
                if not g or user32.GetForegroundWindow() != g[4]:
                    self.durum = "Oyun bekleniyor" if not g else "Oyun arka planda"
                    if self.memory:
                        self.hide("oyun on planda degil")
                    last_thumb = None
                    continue
                self.durum = "Çalışıyor"
                x, y, w, h, _ = g
                rect = (x, y, w, h)
                shot = sct.grab({"left": x, "top": y, "width": w, "height": h})
                img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
                # 1) instantly remove translations whose text area changed (menu switched etc.)
                if self.memory:
                    self.prune(rect, img)
                # 2) decide whether to OCR
                thumb = np.asarray(img.resize((96, 54), Image.BILINEAR).convert("L"), np.float32)
                diff = 999.0 if last_thumb is None else float(np.abs(thumb - last_thumb).mean())
                motion = 0.0 if prev_thumb is None else float(np.abs(thumb - prev_thumb).mean())
                prev_thumb = thumb
                since = time.time() - last_ocr_time
                if since < min_gap or (diff < SMALL_CHANGE and since < REFRESH):
                    continue
                if motion > MOTION and since < MOTION_GAP and last_thumb is not None:
                    continue  # screen still moving (gameplay): wait for it to settle or for MOTION_GAP
                last_thumb, last_ocr_time = thumb, time.time()
                t0 = time.perf_counter()
                try:
                    big = [l for l in ocr_lines(img, 0.6) if l["h"] >= BIG]
                    if not self.memory:  # empty overlay: show titles right away
                        self.publish(rect, self.translate(big, img), img)
                    small = [l for l in ocr_lines(img, small_scale) if l["h"] < BIG]
                except Exception as e:
                    self.log(f"OCR hata: {e}")
                    continue
                lines = self.merge_passes(big, small)
                items = self.translate(lines, img)
                self.publish(rect, items, img)
                ms = (time.perf_counter() - t0) * 1000
                self.ocr_ms = ms if not self.n_ocr else self.ocr_ms * 0.8 + ms * 0.2
                self.n_ocr += 1
                self.n_okunan, self.n_cevrilen = len(lines), len(items)
                self.son = [(l["text"], (self.cache.get(l["text"]) or (None,))[0]) for l in lines]
                self.son_id += 1


def bg_color(img, b):
    x0, y0 = int(b["x"]), int(b["y"])
    x1, y1 = int(b["x"] + b["w"]), int(b["y"] + b["h"])
    pts = []
    for (px, py) in ((x0 - 3, y0 - 3), (x1 + 3, y0 - 3), (x0 - 3, y1 + 3), (x1 + 3, y1 + 3), (x0 - 3, (y0 + y1) // 2), (x1 + 3, (y0 + y1) // 2)):
        if 0 <= px < img.width and 0 <= py < img.height:
            pts.append(img.getpixel((px, py)))
    if not pts:
        return (20, 20, 20)
    pts.sort(key=sum)
    return pts[len(pts) // 2]


class App:
    def __init__(self):
        self.ayar = Ayarlar()
        self.root = tk.Tk()
        self.root.title("ROB RUN Cevirmen Katman")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.config(bg=KEY)
        self.root.attributes("-transparentcolor", KEY)
        self.cv = tk.Canvas(self.root, bg=KEY, highlightthickness=0)
        self.cv.pack(fill="both", expand=True)
        self.root.geometry("10x10+0+0")
        self.root.update_idletasks()
        hwnd = user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
        GWL_EXSTYLE = -20
        ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex | 0x80000 | 0x20 | 0x80 | 0x08000000)  # layered|transparent|toolwindow|noactivate
        user32.SetWindowDisplayAffinity(hwnd, 0x11)  # WDA_EXCLUDEFROMCAPTURE: our own text never gets OCR'd
        self.q = queue.Queue()
        self.cmd = queue.Queue()
        self.worker = Worker(self.ayar, self.q)
        self.worker.start()
        self.kisayol = Kisayollar(self.cmd)
        self.kisayol.start()
        self.kisayol.hazir.wait(2)
        self.worker.log(f"KISAYOL alinamayan: {sorted(self.kisayol.basarisiz) or 'yok'}")
        self.visible = True
        self.peek = False
        self.keys = {k: False for k in (VK_F7, VK_F8, VK_F9, VK_F10)}
        self.fonts = {}
        self.drawn, self.items, self.rect = {}, [], None
        self.ayar_surum = self.ayar.surum
        self.karsilama = False  # one-time "v2 is on" badge when the game is first seen
        self.root.attributes("-alpha", self.ayar["saydamlik"] / 100)

        import tepsi
        try:
            tepsi.ico_yaz()
        except Exception:
            pass
        self.tray = tepsi.baslat(self.cmd.put)
        from panel import Panel
        self.panel = Panel(self)
        if not self.ayar["panel_acilista"]:
            self.panel.gizle()
        self.root.after(50, self.tick)

    # ---- panelin kullandiklari ----
    def toggle(self):
        self.visible = not self.visible
        self.worker.enabled = self.visible
        self.worker.last_sig = None
        if not self.visible:
            self.clear()
        self.rozet("ÇEVİRİ AÇIK" if self.visible else "ÇEVİRİ KAPALI", "#3ecf6e" if self.visible else "#ff5c5c")

    def oyun_hwnd(self):
        return user32.FindWindowW(None, GAME_TITLE) or 0

    def panel_tus(self):
        """F7: open the panel on top of the game, or close it if it's already open."""
        p = self.panel
        fg = user32.GetForegroundWindow()
        if p.gorunur() and (p.oyun_ustunde or fg == p.hwnd()):
            p.gizle()
        else:
            p.goster(ust=bool(fg) and fg == self.oyun_hwnd())

    def yeniden_ciz(self):
        self.clear()
        self.worker.last_sig = None

    def sozluk_yenile(self):
        self.worker.reload = True

    def bilinmeyenler(self):
        with self.worker.bil_lock:
            return dict(self.worker.bil)

    def bilinmeyen_sil(self, text, yoksay=False):
        self.worker.bil_sil(text, yoksay)

    def quit(self):
        try:
            self.worker.bil_kaydet(zorla=True)
        except Exception:
            pass
        try:
            if self.tray:
                self.tray.stop()
        except Exception:
            pass
        self.root.destroy()

    # ---- cizim ----
    def font(self, px):
        px = max(8, int(px))
        key = (px, self.ayar["font"], self.ayar["kalin"])
        if key not in self.fonts:
            self.fonts[key] = tkfont.Font(family=key[1], size=-px, weight="bold" if key[2] else "normal")
        return self.fonts[key]

    def pressed(self, vk):
        down = bool(user32.GetAsyncKeyState(vk) & 0x8000)
        was = self.keys[vk]
        self.keys[vk] = down
        return down and not was

    def clear(self):
        self.cv.delete("kutu")
        self.drawn = {}

    def rozet(self, text, renk, sure=1600):
        """Short status label in the game's top-left corner."""
        g = game_rect()
        if g and self.rect != g[:4]:
            x, y, w, h, _ = g
            self.root.geometry(f"{w}x{h}+{x}+{y}")
            self.rect = (x, y, w, h)
            self.clear()
        self.cv.delete("rozet")
        f = tkfont.Font(family="Segoe UI", size=-18, weight="bold")
        tw = f.measure(text)
        self.cv.create_rectangle(16, 16, 16 + tw + 34, 50, fill="#16181d", outline=renk, width=2, tags="rozet")
        self.cv.create_oval(26, 28, 36, 38, fill=renk, outline="", tags="rozet")
        self.cv.create_text(44, 33, text=text, fill="#ffffff", font=f, anchor="w", tags="rozet")
        if getattr(self, "_rozet_id", None):
            self.root.after_cancel(self._rozet_id)
        self._rozet_id = self.root.after(sure, lambda: self.cv.delete("rozet"))

    def draw(self, rect, items):
        """Incremental: boxes that stay on screen are never touched, so they can't flicker."""
        self.items = items
        x, y, w, h = rect
        if self.rect != rect:
            self.root.geometry(f"{w}x{h}+{x}+{y}")
            self.rect = rect
            self.clear()
        wanted = {}
        for b, tr, img in items:
            wanted.setdefault((tr, round(b["x"] / 8), round(b["y"] / 8)), (b, tr, img))
        for k in list(self.drawn):
            if k not in wanted:
                self.cv.delete(self.drawn.pop(k))
        for k, (b, tr, img) in wanted.items():
            if k in self.drawn:
                continue
            tag = f"t{id(b)}_{len(self.drawn)}"
            self.drawn[k] = tag
            self.draw_one(b, tr, img, tag)

    def draw_one(self, b, tr, img, tag):
        tags = (tag, "kutu")
        olcek = self.ayar["boyut"] / 100
        lh = sum(l["h"] for l in b["lines"]) / len(b["lines"])
        bx, by, bw, bh = b["x"] - 3, b["y"] - 3, b["w"] + 6, b["h"] + 6
        c = bg_color(img, b)
        fg = RENKLER.get(self.ayar["renk"]) or ("#111111" if sum(c) > 380 else "#ffffff")
        px = lh * 1.15 * olcek
        multi = len(b["lines"]) > 1 or b.get("para")
        min_px = max(9, lh * 0.8 * olcek) if multi else 9  # paragraphs: grow the box instead of tiny text
        while True:
            f = self.font(px)
            if multi:
                tid = self.cv.create_text(0, -9999, text=tr, font=f, width=max(bw, 40), anchor="nw")
                x0, y0, x1, y1 = self.cv.bbox(tid)
                self.cv.delete(tid)
                fits = (y1 - y0) <= bh * 1.25
            else:
                fits = f.measure(tr) <= bw * 1.25
            if fits or px <= min_px:
                break
            px -= 1
        if multi:
            bh = max(bh, (y1 - y0) + 6)
        else:
            tw = f.measure(tr) + 8
            if tw > bw:
                bx -= (tw - bw) / 2
                bw = tw
            th = f.metrics("linespace") + 2
            if th > bh:
                by -= (th - bh) / 2
                bh = th
        hex_c = "#%02x%02x%02x" % c
        if hex_c.lower() == KEY:
            hex_c = "#fe00fe"
        self.cv.create_rectangle(bx, by, bx + bw, by + bh, fill=hex_c,
                                 outline=fg if self.ayar["kenarlik"] else "", width=1, tags=tags)
        if multi:
            self.cv.create_text(bx + 3, by + 2, text=tr, font=f, fill=fg, width=bw - 4, anchor="nw", tags=tags)
        else:
            self.cv.create_text(bx + bw / 2, by + bh / 2, text=tr, font=f, fill=fg, anchor="center", tags=tags)

    # ---- dongu ----
    def tick(self):
        yedek = self.kisayol.basarisiz  # hotkeys we couldn't register: poll those keys instead
        if (VK_F10 in yedek and self.pressed(VK_F10)) or _k32.WaitForSingleObject(CIKIS_EVENT, 0) == 0:
            self.quit()
            return
        if VK_F8 in yedek and self.pressed(VK_F8):
            self.toggle()
        if VK_F7 in yedek and self.pressed(VK_F7):
            self.panel_tus()
        if _k32.WaitForSingleObject(PANEL_EVENT, 0) == 0:
            self.panel.goster()
        self.pressed(VK_F9)
        peek = self.keys[VK_F9]
        if peek != self.peek:  # F9 held: show the original English underneath
            self.peek = peek
            self.cv.itemconfigure("kutu", state="hidden" if peek else "normal")
        if not self.karsilama and self.visible and self.worker.durum == "Çalışıyor":
            self.karsilama = True
            self.rozet(f"TÜRKÇE ÇEVİRMEN v{SURUM} AÇIK  ·  F7 panel", "#3ecf6e", 4000)
        try:
            while True:
                c = self.cmd.get_nowait()
                if c == "panel":
                    self.panel.goster()
                elif c == "panel_tus":
                    self.worker.log("F7")
                    self.panel_tus()
                elif c == "toggle":
                    self.toggle()
                elif c == "cikis":
                    self.quit()
                    return
        except queue.Empty:
            pass
        p = self.panel
        if p.oyun_ustunde:  # panel opened over the game: hide it once the player clicks back into the game
            fg = user32.GetForegroundWindow()
            if fg == p.hwnd():
                p.odaklandi = True
            elif p.odaklandi and fg and fg == self.oyun_hwnd():
                p.gizle(oyuna_don=False)
        self.worker.donuk = p.oyun_ustunde and p.gorunur()
        if self.ayar.surum != self.ayar_surum:  # settings changed: apply now
            self.ayar_surum = self.ayar.surum
            self.root.attributes("-alpha", self.ayar["saydamlik"] / 100)
            if self.rect and self.items:
                self.clear()
                self.draw(self.rect, self.items)
        last = None
        try:
            while True:
                last = self.q.get_nowait()  # only the newest state matters
        except queue.Empty:
            pass
        if last and self.visible:
            kind, data = last
            if kind == "hide":
                self.clear()
                self.items = []
            else:
                self.draw(*data)
                if self.peek:
                    self.cv.itemconfigure("kutu", state="hidden")
        self.root.after(30, self.tick)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    App().run()
