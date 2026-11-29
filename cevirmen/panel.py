"""Kontrol paneli: ayarlar, durum, sozluk duzenleyici, bilinmeyen yazilar, canli okuma."""
import ctypes, json, os, re
import tkinter as tk
from tkinter import ttk, messagebox

from ayarlar import PROFILLER, FONTLAR, RENKLER

from yollar import kaynak, veri

ANA = kaynak("sozluk.json")
EK = veri("ek_sozluk.json")

BG, BG2, BG3 = "#16181d", "#1f2229", "#2a2e37"
FG, FG2 = "#e8eaed", "#9aa0a6"
ACCENT, GREEN, RED = "#e30a17", "#3ecf6e", "#ff5c5c"
TAG = re.compile(r"<[^>]*>")
user32 = ctypes.windll.user32


def _load(p):
    try:
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


class Panel:
    def __init__(self, app):
        self.app = app
        self.ayar = app.ayar
        self.w = tk.Toplevel(app.root)
        self.w.title("ROB RUN Türkçe Çevirmen")
        self.w.geometry("820x600")
        self.w.minsize(700, 500)
        self.w.configure(bg=BG)
        self.w.protocol("WM_DELETE_WINDOW", self.gizle)
        self.w.bind("<Escape>", lambda e: self.gizle())
        self.oyun_ustunde = False  # opened with F7 on top of the game
        self.odaklandi = False     # ...and actually got the focus since then
        self._hwnd = 0
        try:
            self.w.iconbitmap(kaynak("simge.ico"))
        except Exception:
            pass
        self._stil()
        self._baslik()
        nb = ttk.Notebook(self.w)
        nb.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.nb = nb
        self._genel(nb)
        self._sozluk(nb)
        self._bilinmeyen(nb)
        self._canli(nb)
        self.w.after(300, self.yenile)

    # ---------- gorunum ----------
    def _stil(self):
        s = ttk.Style(self.w)
        s.theme_use("clam")
        s.configure(".", background=BG, foreground=FG, fieldbackground=BG3, bordercolor=BG3,
                    lightcolor=BG3, darkcolor=BG3, font=("Segoe UI", 10))
        s.configure("TNotebook", background=BG, borderwidth=0)
        s.configure("TNotebook.Tab", background=BG2, foreground=FG2, padding=(16, 7), borderwidth=0)
        s.map("TNotebook.Tab", background=[("selected", BG3)], foreground=[("selected", FG)])
        s.configure("TFrame", background=BG)
        s.configure("Kart.TFrame", background=BG2)
        s.configure("TLabel", background=BG, foreground=FG)
        s.configure("Kart.TLabel", background=BG2, foreground=FG)
        s.configure("Soluk.TLabel", background=BG2, foreground=FG2, font=("Segoe UI", 9))
        s.configure("Deger.TLabel", background=BG2, foreground=FG, font=("Segoe UI Semibold", 15))
        s.configure("Bolum.TLabel", background=BG, foreground=FG2, font=("Segoe UI Semibold", 9))
        s.configure("TCheckbutton", background=BG, foreground=FG)
        s.map("TCheckbutton", background=[("active", BG)])
        s.configure("TButton", background=BG3, foreground=FG, padding=(12, 6), borderwidth=0)
        s.map("TButton", background=[("active", "#3a3f4b")])
        s.configure("Ana.TButton", background=ACCENT, foreground="#fff", font=("Segoe UI Semibold", 10))
        s.map("Ana.TButton", background=[("active", "#ff2d3a")])
        s.configure("TCombobox", fieldbackground=BG3, background=BG3, foreground=FG, arrowcolor=FG)
        s.map("TCombobox", fieldbackground=[("readonly", BG3)], foreground=[("readonly", FG)])
        self.w.option_add("*TCombobox*Listbox.background", BG3)
        self.w.option_add("*TCombobox*Listbox.foreground", FG)
        s.configure("TEntry", fieldbackground=BG3, foreground=FG, insertcolor=FG)
        s.configure("Horizontal.TScale", background=BG, troughcolor=BG3)
        s.configure("Treeview", background=BG2, fieldbackground=BG2, foreground=FG, rowheight=24, borderwidth=0)
        s.configure("Treeview.Heading", background=BG3, foreground=FG2, borderwidth=0)
        s.map("Treeview", background=[("selected", "#3a3f4b")])

    def _baslik(self):
        f = tk.Frame(self.w, bg=BG)
        f.pack(fill="x", padx=14, pady=(12, 8))
        tk.Label(f, text="●", fg=ACCENT, bg=BG, font=("Segoe UI", 20)).pack(side="left")
        tk.Label(f, text=" ROB RUN Türkçe Çevirmen", fg=FG, bg=BG, font=("Segoe UI Semibold", 16)).pack(side="left")
        tk.Label(f, text="  v2.0", fg=FG2, bg=BG, font=("Segoe UI", 10)).pack(side="left", pady=(6, 0))
        self.durum_lbl = tk.Label(f, text="", fg=FG2, bg=BG, font=("Segoe UI Semibold", 10))
        self.durum_lbl.pack(side="right")

    def _kart(self, parent, baslik, col):
        k = ttk.Frame(parent, style="Kart.TFrame", padding=(14, 10))
        k.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 8, 0))
        ttk.Label(k, text=baslik, style="Soluk.TLabel").pack(anchor="w")
        v = ttk.Label(k, text="-", style="Deger.TLabel")
        v.pack(anchor="w")
        return v

    # ---------- GENEL ----------
    def _genel(self, nb):
        t = ttk.Frame(nb, padding=14)
        nb.add(t, text="  Genel  ")
        kartlar = ttk.Frame(t)
        kartlar.pack(fill="x")
        for i in range(4):
            kartlar.columnconfigure(i, weight=1)
        self.k_durum = self._kart(kartlar, "DURUM", 0)
        self.k_oran = self._kart(kartlar, "ÇEVRİLEN / OKUNAN", 1)
        self.k_hiz = self._kart(kartlar, "OKUMA SÜRESİ", 2)
        self.k_sayi = self._kart(kartlar, "TARAMA SAYISI", 3)

        btns = ttk.Frame(t)
        btns.pack(fill="x", pady=14)
        self.ac_btn = ttk.Button(btns, text="", style="Ana.TButton", command=self.app.toggle)
        self.ac_btn.pack(side="left")
        ttk.Button(btns, text="Katmanı yenile", command=self.app.yeniden_ciz).pack(side="left", padx=8)
        ttk.Button(btns, text="Çıkış", command=self.app.quit).pack(side="right")

        g = ttk.Frame(t)
        g.pack(fill="x")
        g.columnconfigure(1, weight=1)
        g.columnconfigure(3, weight=1)
        r = 0

        def bolum(text):
            nonlocal r
            ttk.Label(g, text=text, style="Bolum.TLabel").grid(row=r, column=0, columnspan=4, sticky="w", pady=(10, 4))
            r += 1

        def satir(lbl, w, col=0):
            ttk.Label(g, text=lbl).grid(row=r, column=col, sticky="w", padx=(0 if col == 0 else 18, 10), pady=4)
            w.grid(row=r, column=col + 1, sticky="ew", pady=4)

        bolum("PERFORMANS")
        self.v_profil = tk.StringVar(value=self.ayar["profil"])
        cb = ttk.Combobox(g, textvariable=self.v_profil, values=list(PROFILLER), state="readonly")
        cb.bind("<<ComboboxSelected>>", lambda e: self.ayar.set("profil", self.v_profil.get()))
        satir("Profil", cb)
        ttk.Label(g, text="Hafif = oyun FPS'i en yüksek, Hızlı = çeviri en çabuk gelir",
                  foreground=FG2).grid(row=r, column=2, columnspan=2, sticky="w", padx=18)
        r += 1

        bolum("YAZI GÖRÜNÜMÜ")
        self.v_font = tk.StringVar(value=self.ayar["font"])
        cb = ttk.Combobox(g, textvariable=self.v_font, values=FONTLAR, state="readonly")
        cb.bind("<<ComboboxSelected>>", lambda e: self.ayar.set("font", self.v_font.get()))
        satir("Yazı tipi", cb)
        self.v_renk = tk.StringVar(value=self.ayar["renk"])
        cb = ttk.Combobox(g, textvariable=self.v_renk, values=list(RENKLER), state="readonly")
        cb.bind("<<ComboboxSelected>>", lambda e: self.ayar.set("renk", self.v_renk.get()))
        satir("Yazı rengi", cb, 2)
        r += 1

        self.v_boyut = tk.IntVar(value=self.ayar["boyut"])
        self.l_boyut = ttk.Label(g, text="")
        sc = ttk.Scale(g, from_=70, to=150, variable=self.v_boyut, command=lambda v: self._kaydir("boyut", self.v_boyut, self.l_boyut))
        satir("Yazı boyutu", sc)
        self.l_boyut.grid(row=r, column=2, sticky="w", padx=18)
        r += 1
        self.v_saydam = tk.IntVar(value=self.ayar["saydamlik"])
        self.l_saydam = ttk.Label(g, text="")
        sc = ttk.Scale(g, from_=40, to=100, variable=self.v_saydam, command=lambda v: self._kaydir("saydamlik", self.v_saydam, self.l_saydam))
        satir("Opaklık", sc)
        self.l_saydam.grid(row=r, column=2, sticky="w", padx=18)
        r += 1
        self._kaydir("boyut", self.v_boyut, self.l_boyut, kaydet=False)
        self._kaydir("saydamlik", self.v_saydam, self.l_saydam, kaydet=False)

        fr = ttk.Frame(g)
        fr.grid(row=r, column=0, columnspan=4, sticky="w", pady=4)
        r += 1
        for key, text in (("kalin", "Kalın yazı"), ("kenarlik", "Kutu kenarlığı"),
                          ("panel_acilista", "Açılışta bu paneli göster"), ("bilinmeyen_kaydet", "Çevrilemeyenleri kaydet")):
            v = tk.BooleanVar(value=self.ayar[key])
            ttk.Checkbutton(fr, text=text, variable=v, command=lambda k=key, v=v: self.ayar.set(k, v.get())).pack(side="left", padx=(0, 18))

        bolum("KISAYOLLAR (oyun içinde)")
        ttk.Label(g, text="F7  Paneli aç / kapat      F8  Çeviriyi aç / kapat      F9  (basılı tut) İngilizce aslını gör      F10  Kapat",
                  foreground=FG2).grid(row=r, column=0, columnspan=4, sticky="w")
        r += 1
        ttk.Label(g, text="İpucu: Oyunda dil English, ekran modu Kenarlıksız Pencere olmalı. Oyundayken F7 bu paneli oyunun "
                          "üstünde açar; F7, Esc ya da oyuna tıklamak paneli gizler. Program saatin yanındaki simgede "
                          "çalışmaya devam eder.", foreground=FG2, wraplength=740).grid(row=r, column=0, columnspan=4, sticky="w", pady=(8, 0))

    def _kaydir(self, key, var, lbl, kaydet=True):
        v = int(round(float(var.get()) / 5) * 5)
        lbl.config(text=f"%{v}")
        if kaydet:
            self.ayar.set(key, v)

    # ---------- SOZLUK ----------
    def _sozluk(self, nb):
        t = ttk.Frame(nb, padding=14)
        nb.add(t, text="  Sözlük  ")
        top = ttk.Frame(t)
        top.pack(fill="x")
        ttk.Label(top, text="Ara:").pack(side="left")
        self.v_ara = tk.StringVar()
        e = ttk.Entry(top, textvariable=self.v_ara)
        e.pack(side="left", fill="x", expand=True, padx=8)
        self.v_ara.trace_add("write", lambda *a: self._ara_gecikmeli())
        self.l_say = ttk.Label(top, text="", foreground=FG2)
        self.l_say.pack(side="right")

        fr = ttk.Frame(t)
        fr.pack(fill="both", expand=True, pady=10)
        self.tv = ttk.Treeview(fr, columns=("en", "tr", "k"), show="headings", selectmode="browse")
        for c, h, wd in (("en", "İngilizce", 330), ("tr", "Türkçe", 330), ("k", "Kaynak", 70)):
            self.tv.heading(c, text=h)
            self.tv.column(c, width=wd, stretch=c != "k")
        sb = ttk.Scrollbar(fr, orient="vertical", command=self.tv.yview)
        self.tv.configure(yscrollcommand=sb.set)
        self.tv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tv.tag_configure("ek", foreground="#ffd479")
        self.tv.bind("<<TreeviewSelect>>", self._sec)

        ed = ttk.Frame(t)
        ed.pack(fill="x")
        ed.columnconfigure(1, weight=1)
        ttk.Label(ed, text="İngilizce").grid(row=0, column=0, sticky="w", pady=3)
        self.v_en = tk.StringVar()
        ttk.Entry(ed, textvariable=self.v_en).grid(row=0, column=1, sticky="ew", padx=8)
        ttk.Label(ed, text="Türkçe").grid(row=1, column=0, sticky="w", pady=3)
        self.v_tr = tk.StringVar()
        ttk.Entry(ed, textvariable=self.v_tr).grid(row=1, column=1, sticky="ew", padx=8)
        b = ttk.Frame(ed)
        b.grid(row=0, column=2, rowspan=2)
        ttk.Button(b, text="Kaydet", style="Ana.TButton", command=self._kaydet).pack(fill="x", pady=2)
        ttk.Button(b, text="Aslına döndür", command=self._sil).pack(fill="x", pady=2)
        ttk.Label(t, text="Sarı satırlar senin eklediğin / değiştirdiğin çeviriler (ek_sozluk.json). "
                          "Kaydedince çevirmen anında yeni haliyle çalışır.", foreground=FG2).pack(anchor="w", pady=(6, 0))
        self._ara_id = None
        self._veri_yukle()

    def _veri_yukle(self):
        self.ana, self.ek = _load(ANA), _load(EK)
        self.hepsi = dict(self.ana)
        self.hepsi.update(self.ek)
        self._ara()

    def _ara_gecikmeli(self):
        if self._ara_id:
            self.w.after_cancel(self._ara_id)
        self._ara_id = self.w.after(200, self._ara)

    def _ara(self):
        self._ara_id = None
        q = self.v_ara.get().strip().lower()
        self.tv.delete(*self.tv.get_children())
        self._iid_en = {}
        n = 0
        for en, tr in self.hepsi.items():
            if q and q not in en.lower() and q not in tr.lower():
                continue
            n += 1
            if n <= 1500:
                ek = en in self.ek
                self.tv.insert("", "end", iid=f"i{n}", values=(TAG.sub("", en), TAG.sub("", tr), "senin" if ek else "oyun"),
                               tags=("ek",) if ek else ())
                self._iid_en[f"i{n}"] = en
        self.l_say.config(text=f"{n} kayıt" + (" (ilk 1500 gösteriliyor)" if n > 1500 else ""))

    def _sec(self, _e=None):
        s = self.tv.selection()
        if s:
            en = self._iid_en.get(s[0])
            self.v_en.set(en)
            self.v_tr.set(self.hepsi.get(en, ""))

    def _ek_yaz(self):
        with open(EK, "w", encoding="utf-8") as fh:
            json.dump(self.ek, fh, ensure_ascii=False, indent=2)
        self.app.sozluk_yenile()

    def _kaydet(self):
        en, tr = self.v_en.get().strip(), self.v_tr.get().strip()
        if not en or not tr:
            messagebox.showwarning("Eksik", "İngilizce ve Türkçe alanları dolu olmalı.", parent=self.w)
            return
        self.ek[en] = tr
        self._ek_yaz()
        self.hepsi[en] = tr
        self.app.bilinmeyen_sil(en)
        self._ara()
        self._bil_doldur()

    def _sil(self):
        en = self.v_en.get().strip()
        if en in self.ek:
            del self.ek[en]
            self._ek_yaz()
            self.hepsi = dict(self.ana)
            self.hepsi.update(self.ek)
            self.v_tr.set(self.hepsi.get(en, ""))
            self._ara()

    # ---------- BILINMEYENLER ----------
    def _bilinmeyen(self, nb):
        t = ttk.Frame(nb, padding=14)
        nb.add(t, text="  Çevrilemeyenler  ")
        ttk.Label(t, text="Ekranda okunup sözlükte bulunamayan yazılar. Çift tıkla → Sözlük sekmesinde Türkçesini yazıp kaydet.",
                  foreground=FG2).pack(anchor="w")
        fr = ttk.Frame(t)
        fr.pack(fill="both", expand=True, pady=10)
        self.bv = ttk.Treeview(fr, columns=("m", "n"), show="headings", selectmode="browse")
        self.bv.heading("m", text="Okunan yazı")
        self.bv.heading("n", text="Görülme")
        self.bv.column("m", width=620)
        self.bv.column("n", width=80, stretch=False, anchor="center")
        sb = ttk.Scrollbar(fr, orient="vertical", command=self.bv.yview)
        self.bv.configure(yscrollcommand=sb.set)
        self.bv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.bv.bind("<Double-1>", self._bil_ekle)
        b = ttk.Frame(t)
        b.pack(fill="x")
        ttk.Button(b, text="Yenile", command=self._bil_doldur).pack(side="left")
        ttk.Button(b, text="Seçileni yok say", command=self._bil_yoksay).pack(side="left", padx=8)
        ttk.Button(b, text="Listeyi temizle", command=self._bil_temizle).pack(side="right")
        self._bil_doldur()

    def _bil_doldur(self):
        self.bv.delete(*self.bv.get_children())
        items = sorted(self.app.bilinmeyenler().items(), key=lambda kv: -kv[1])
        for i, (m, n) in enumerate(items[:2000]):
            self.bv.insert("", "end", iid=f"b{i}", values=(m, n))

    def _bil_secili(self):
        s = self.bv.selection()
        return self.bv.item(s[0], "values")[0] if s else None

    def _bil_ekle(self, _e=None):
        m = self._bil_secili()
        if m:
            self.v_en.set(m)
            self.v_tr.set("")
            self.nb.select(1)

    def _bil_yoksay(self):
        m = self._bil_secili()
        if m:
            self.app.bilinmeyen_sil(m, yoksay=True)
            self._bil_doldur()

    def _bil_temizle(self):
        self.app.bilinmeyen_sil(None)
        self._bil_doldur()

    # ---------- CANLI ----------
    def _canli(self, nb):
        t = ttk.Frame(nb, padding=14)
        nb.add(t, text="  Canlı Okuma  ")
        ttk.Label(t, text="Son taramada ekrandan okunan satırlar ve bulunan çevirileri.", foreground=FG2).pack(anchor="w")
        fr = ttk.Frame(t)
        fr.pack(fill="both", expand=True, pady=10)
        self.cv = ttk.Treeview(fr, columns=("o", "c"), show="headings")
        self.cv.heading("o", text="Okunan (İngilizce)")
        self.cv.heading("c", text="Çeviri")
        self.cv.column("o", width=360)
        self.cv.column("c", width=360)
        self.cv.tag_configure("yok", foreground=FG2)
        self.cv.pack(fill="both", expand=True)
        self._son_id = None

    # ---------- periyodik ----------
    def yenile(self):
        try:
            if self.w.winfo_viewable():
                w = self.app.worker
                acik = self.app.visible
                durum = w.durum if acik else "Kapalı"
                renk = GREEN if acik and w.durum == "Çalışıyor" else (RED if not acik else "#ffd479")
                self.k_durum.config(text=durum, foreground=renk)
                self.durum_lbl.config(text=("● ÇEVİRİ AÇIK" if acik else "● ÇEVİRİ KAPALI"), fg=GREEN if acik else RED)
                self.ac_btn.config(text="Çeviriyi kapat  (F8)" if acik else "Çeviriyi aç  (F8)")
                self.k_oran.config(text=f"{w.n_cevrilen} / {w.n_okunan}")
                self.k_hiz.config(text=f"{w.ocr_ms:.0f} ms" if w.n_ocr else "-")
                self.k_sayi.config(text=str(w.n_ocr))
                if w.son_id != self._son_id:
                    self._son_id = w.son_id
                    self.cv.delete(*self.cv.get_children())
                    for o, c in list(w.son):
                        self.cv.insert("", "end", values=(o, c or "—"), tags=() if c else ("yok",))
        finally:
            self.w.after(500, self.yenile)

    def hwnd(self):
        """Top-level window handle (what GetForegroundWindow returns for this panel)."""
        if not self._hwnd:
            try:
                self._hwnd = int(self.w.wm_frame(), 16)
            except Exception:
                pass
        return self._hwnd

    def gorunur(self):
        return self.w.state() in ("normal", "zoomed")

    def goster(self, ust=False):
        """ust=True: opened from inside the game, so stay above the (borderless fullscreen) game window."""
        self.oyun_ustunde, self.odaklandi = ust, False
        self.w.deiconify()
        self.w.attributes("-topmost", bool(ust))
        self.w.lift()
        self.w.update_idletasks()
        if self.hwnd():
            user32.SetForegroundWindow(self.hwnd())
        self.w.focus_force()
        self._bil_doldur()

    def gizle(self, oyuna_don=True):
        ust = self.oyun_ustunde
        self.oyun_ustunde = self.odaklandi = False
        self.w.withdraw()
        self.w.attributes("-topmost", False)
        if ust and oyuna_don:  # give the keyboard/mouse back to the game
            h = self.app.oyun_hwnd()
            if h:
                user32.SetForegroundWindow(h)
