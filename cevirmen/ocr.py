"""Windows built-in OCR (Windows.Media.Ocr) wrapper. Reads pixels only; touches nothing in the game."""
import asyncio
from PIL import Image
from winrt.windows.media.ocr import OcrEngine
from winrt.windows.globalization import Language
from winrt.windows.graphics.imaging import SoftwareBitmap, BitmapPixelFormat, BitmapAlphaMode
from winrt.windows.storage.streams import DataWriter


def make_engine():
    for tag in ("en-US", "en"):
        try:
            lang = Language(tag)
            if OcrEngine.is_language_supported(lang):
                return OcrEngine.try_create_from_language(lang)
        except Exception:
            pass
    return OcrEngine.try_create_from_user_profile_languages()


ENGINE = make_engine()


def _to_bitmap(img: Image.Image):
    img = img.convert("RGBA")
    b, g, r, a = img.split()[2], img.split()[1], img.split()[0], img.split()[3]
    bgra = Image.merge("RGBA", (b, g, r, a)).tobytes()
    w = DataWriter()
    w.write_bytes(bgra)
    buf = w.detach_buffer()
    return SoftwareBitmap.create_copy_from_buffer(buf, BitmapPixelFormat.BGRA8, img.width, img.height, BitmapAlphaMode.PREMULTIPLIED)


async def _recognize(img):
    return await ENGINE.recognize_async(_to_bitmap(img))


def ocr_lines(img: Image.Image, scale: float = 1.0):
    """Return list of dicts: text, x, y, w, h (in original image pixels)."""
    src = img
    if scale != 1.0:
        src = img.resize((int(img.width * scale), int(img.height * scale)), Image.LANCZOS)
    res = asyncio.run(_recognize(src))
    out = []
    for line in res.lines:
        words = list(line.words)
        if not words:
            continue
        xs = [w.bounding_rect.x for w in words]
        ys = [w.bounding_rect.y for w in words]
        x2 = [w.bounding_rect.x + w.bounding_rect.width for w in words]
        y2 = [w.bounding_rect.y + w.bounding_rect.height for w in words]
        out.append({
            "text": line.text,
            "x": min(xs) / scale, "y": min(ys) / scale,
            "w": (max(x2) - min(xs)) / scale, "h": (max(y2) - min(ys)) / scale,
        })
    return out


if __name__ == "__main__":
    import sys, time
    sys.stdout.reconfigure(encoding="utf-8")
    im = Image.open(sys.argv[1])
    t = time.time()
    lines = ocr_lines(im, float(sys.argv[2]) if len(sys.argv) > 2 else 1.0)
    print("ocr ms", int((time.time() - t) * 1000), "engine lang", ENGINE.recognizer_language.language_tag)
    for l in lines:
        print(int(l["x"]), int(l["y"]), int(l["h"]), "|", l["text"])
