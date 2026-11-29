"""Saatin yanindaki simge (sistem tepsisi). Komutlari kuyruga atar, Tk tarafi isler."""
import os
import threading
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))


def simge_resmi(n=64):
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((1, 1, n - 2, n - 2), fill=(227, 10, 23, 255))
    # hilal + yildiz
    d.ellipse((n * .18, n * .22, n * .70, n * .78), fill=(255, 255, 255, 255))
    d.ellipse((n * .30, n * .28, n * .74, n * .72), fill=(227, 10, 23, 255))
    cx, cy, r = n * .70, n * .5, n * .11
    import math
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * .42
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=(255, 255, 255, 255))
    return im


def ico_yaz():
    from yollar import kaynak, veri
    p = kaynak("simge.ico")
    if os.path.exists(p):
        return p
    p = veri("simge.ico")
    if not os.path.exists(p):
        simge_resmi(256).save(p, sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return p


def baslat(komut):
    """komut(str) cagrilir: 'panel', 'toggle', 'cikis'. Tray yoksa sessizce gecer."""
    try:
        import pystray
    except Exception:
        return None
    menu = pystray.Menu(
        pystray.MenuItem("Paneli aç", lambda: komut("panel"), default=True),
        pystray.MenuItem("Çeviriyi aç / kapat  (F8)", lambda: komut("toggle")),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Çıkış", lambda: komut("cikis")),
    )
    icon = pystray.Icon("robrun_tr", simge_resmi(), "ROB RUN Türkçe Çevirmen", menu)
    threading.Thread(target=icon.run, daemon=True).start()
    return icon
