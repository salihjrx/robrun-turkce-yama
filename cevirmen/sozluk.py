"""English -> Turkish lookup with fuzzy matching for OCR'd text."""
import json, re, os
from rapidfuzz import process, fuzz

TAG = re.compile(r"</?[A-Za-z][^<>]*>")  # real rich-text tags only: "{1:<0?|...}" format code is not a tag
PH = re.compile(r"\{[^{}]*(\{[^{}]*\}[^{}]*)*\}")  # {0}, {0:cond:...{x}...}
ESC = re.compile(r"\\u[0-9a-fA-F]{4}")


def norm(s: str) -> str:
    s = s.lower().replace("’", "'").replace("ı", "i").replace("İ", "i")
    s = re.sub(r"[^a-z0-9çöüşğ%$+'\- ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


OCR_FIX = str.maketrans({"0": "o", "1": "i", "5": "s", "6": "g", "8": "b"})


def compress(s: str) -> str:
    """Spacing- and I-insensitive form. The game drops capital I under a Turkish Windows locale
    ("SETT NGS"), and OCR often glues words or reads O as 0 / G as 6."""
    s = norm(s).translate(OCR_FIX)
    return re.sub(r"[\s'\-iı]", "", s)


def nodigits(s: str) -> str:
    """Normalized text without numbers/symbols: 'bribe 500' and 'bribe' (from 'Bribe {0}') meet here."""
    return re.sub(r"\s+", " ", re.sub(r"[\d$%+\-.,:/]+", " ", s)).strip()


def tr_title(s: str) -> str:
    """'2. SEVİYE BÖLGE' -> '2. Seviye Bölge' with Turkish i/ı rules."""
    low = s.replace("I", "ı").replace("İ", "i").lower()
    return " ".join(w[:1].replace("i", "İ").replace("ı", "I").upper() + w[1:] for w in low.split(" "))


def clean_display(tr: str) -> str:
    tr = ESC.sub(" ", TAG.sub("", tr)).replace("\\n", "\n")
    tr = re.sub(r"…+", "…", tr)  # several unfilled placeholders in a row read as one
    return re.sub(r"[ \t]+", " ", tr).strip()


class Sozluk:
    def __init__(self, path, ek=None):
        data = json.load(open(path, encoding="utf-8"))
        ek = ek or os.path.join(os.path.dirname(path), "ek_sozluk.json")  # player's own words, win over the game file
        if os.path.exists(ek):
            data.update(json.load(open(ek, encoding="utf-8")))
        self.keys, self.vals, self.tpl = [], [], []
        seen = set()
        for en, tr in data.items():
            en_plain = ESC.sub(" ", TAG.sub("", en))
            has_ph = bool(PH.search(en_plain))
            k = norm(PH.sub(" ", en_plain))
            # a plain entry and a template can share a key ("Take All" / "Take All ({0})"): keep both
            if len(k) < 2 or (k, has_ph) in seen or not re.search(r"[a-z]{2}", k):
                continue
            seen.add((k, has_ph))
            self.keys.append(k)
            self.vals.append(tr)
            self.tpl.append(en_plain if has_ph else None)
        self.exact, self.tpl_exact = {}, {}
        for plain in (True, False):  # exact text match prefers the plain entry
            for i, k in enumerate(self.keys):
                if (self.tpl[i] is None) == plain:
                    self.exact.setdefault(k, i)
        for i, k in enumerate(self.keys):
            if self.tpl[i]:
                self.tpl_exact.setdefault(nodigits(k), i)
        self.ckeys = [compress(k) for k in self.keys]
        self.cexact = {}
        for i, k in enumerate(self.ckeys):
            self.cexact.setdefault(k, i)
        # Long entries are wrapped over several lines in-game; OCR often sees only part of them.
        self.long_idx = [i for i, k in enumerate(self.keys) if len(k) >= 40 and not self.tpl[i]]
        self.long_keys = [self.keys[i] for i in self.long_idx]

    def paragraf(self, raw: str):
        """Match a piece of a long wrapped text (one or more of its lines) to the full entry.
        Returns (turkish, score, english_len, key_index) or None."""
        q = norm(raw)
        if len(q) < 24 or len(q.split()) < 4:
            return None
        cutoff = 92 if len(q) < 40 else 88
        r = process.extractOne(q, self.long_keys, scorer=fuzz.partial_ratio, score_cutoff=cutoff)
        if not r:
            return None
        _, score, j = r
        i = self.long_idx[j]
        if len(q) > len(self.keys[i]) * 1.3:
            return None  # the OCR text is much longer than the entry: not this one
        return clean_display(self.vals[i]), score, len(self.keys[i]), i

    def _fill(self, i, raw):
        """If the English entry has placeholders, pull the values out of the OCR text and put them in the Turkish one."""
        tr = self.vals[i]
        tpl = self.tpl[i]
        if not tpl:
            return clean_display(tr)
        parts, idx = [], []
        pos = 0
        for m in PH.finditer(tpl):
            parts.append(re.escape(norm(tpl[pos:m.start()])))
            n = re.match(r"\{(\w*)", m.group(0)).group(1)
            idx.append(n)
            pos = m.end()
        parts.append(re.escape(norm(tpl[pos:])))
        rx = r"\s*(.+?)\s*".join(p for p in parts)
        vals = {}
        mm = re.fullmatch(rx.strip(), norm(raw)) if idx else None
        if mm:
            # take each value with its on-screen spelling (EU-05670, not eu-05670); values sit after
            # the text before them, so search backwards from the end
            low, end = raw.lower(), len(raw)
            pairs = list(zip(idx, mm.groups()))
            orig = [v for _, v in pairs]
            for j in range(len(pairs) - 1, -1, -1):
                v = pairs[j][1]
                k = low.rfind(v, 0, end)
                if k >= 0 and len(low) == len(raw):
                    orig[j], end = raw[k:k + len(v)], k
            for (n, _), v in zip(pairs, orig):
                vals.setdefault(n, v.upper() if raw.isupper() else v)

        def rep(m):
            body = m.group(0)[1:-1]
            n, _, fmt = body.partition(":")
            v = vals.get(n)
            if fmt.startswith("plural:"):  # {0:plural:yıl|yıl|yıl} -> the word, not the number again
                form = fmt[len("plural:"):].split("|")[0]
                return form.replace("{}", v or "").strip()
            return v if v is not None else "…"
        return clean_display(PH.sub(rep, ESC.sub(" ", TAG.sub("", tr))))

    def bul(self, raw: str):
        """Return (turkish, score) or None."""
        q = norm(raw)
        if len(q) < 2 or not re.search(r"[a-z]{2}", q):
            return None
        c = compress(raw)
        i, score = self.exact.get(q), 100.0
        if i is None and len(c) >= 4:
            i = self.cexact.get(c)
        if i is None:  # "Bribe 500", "Page 3": numbers on screen, placeholder in the dictionary
            qn = nodigits(q)
            if qn != q and len(qn) >= 3:
                i = self.tpl_exact.get(qn)
        if i is None:
            cutoff = 100 if len(q) <= 5 else (88 if len(q) < 15 else 82)
            r = process.extractOne(q, self.keys, scorer=fuzz.ratio, score_cutoff=cutoff)
            if not r and len(c) >= 7:
                r = process.extractOne(c, self.ckeys, scorer=fuzz.ratio, score_cutoff=88 if len(c) < 15 else 84)
            if not r:
                return None
            _, score, i = r
        tr = self._fill(i, raw)
        if raw.isupper():
            tr = tr.replace("i", "İ").upper()
        elif tr.isupper() and len(tr) > 4 and sum(ch.islower() for ch in raw) > 2:
            tr = tr_title(tr)  # dictionary has the CAPS variant, the screen shows normal case
        return tr, score
