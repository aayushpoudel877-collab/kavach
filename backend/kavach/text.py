"""Text helpers: Devanagari → Roman transliteration and indicator extraction."""
import re

_CONS = {"क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng", "च": "ch", "छ": "chh", "ज": "j", "झ": "jh",
         "ञ": "n", "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n", "त": "t", "थ": "th", "द": "d",
         "ध": "dh", "न": "n", "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m", "य": "y", "र": "r",
         "ल": "l", "व": "w", "श": "sh", "ष": "sh", "स": "s", "ह": "h"}
_VOW = {"अ": "a", "आ": "aa", "इ": "i", "ई": "i", "उ": "u", "ऊ": "u", "ऋ": "ri", "ए": "e", "ऐ": "ai",
        "ओ": "o", "औ": "au"}
# Romanized Nepali usually writes ा as plain "a" (tapai, khata), so we do too.
_MATRA = {"ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u", "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au"}
_OTHER = {"ं": "n", "ँ": "n", "ः": "h", "।": ".", "़": ""}
_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
HALANT = "्"


def devanagari_digits(text: str) -> str:
    return text.translate(_DIGITS)


def transliterate(text: str) -> str:
    """Rough Devanagari → romanized Nepali, the way people type it on phones."""
    out, chars = [], devanagari_digits(text)
    for i, ch in enumerate(chars):
        nxt = chars[i + 1] if i + 1 < len(chars) else ""
        if ch in _CONS:
            out.append(_CONS[ch])
            if nxt in _MATRA or nxt == HALANT:
                continue
            # inherent "a", dropped at the end of a word (schwa deletion): गर्नुस् → garnus, घर → ghar
            # but kept after a conjunct (भित्र → bhitra), on छ (छ → chha) and on one-letter words (म → ma)
            word_end = not nxt or not (nxt in _CONS or nxt in _OTHER and nxt != "।")
            prev = chars[i - 1] if i else ""
            if not word_end or prev == HALANT or ch == "छ" or not (prev in _CONS or prev in _MATRA or prev in _VOW):
                out.append("a")
        elif ch in _VOW:
            out.append(_VOW[ch])
        elif ch in _MATRA:
            out.append(_MATRA[ch])
        elif ch in _OTHER:
            out.append(_OTHER[ch])
        elif ch != HALANT:
            out.append(ch)
    return "".join(out)


URL_RE = re.compile(
    r"(?:https?://|www\.)[^\s<>\"']+"
    r"|\b(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+(?:com\.np|gov\.np|org\.np|edu\.np|np|com|net|org|info|xyz|online|"
    r"app|co|ly|in|site|top|click|link|live|shop|me|io|cc|tk)\b(?:/[^\s<>\"']*)?",
    re.IGNORECASE)
PHONE_RE = re.compile(r"(?<!\d)(?:\+?977[- ]?)?(9[678]\d{8})(?!\d)")
WALLETS = re.compile(r"esewa|khalti|ime ?pay|fonepay|इसेवा|खल्ती", re.IGNORECASE)


def indicators(text: str) -> list[dict]:
    """Links, phone numbers and wallet IDs in the message, each once, in order."""
    norm = devanagari_digits(text)
    found = []
    for m in URL_RE.finditer(norm):
        found.append({"kind": "url", "value": m.group(0).rstrip(".,!?;:)").lower(), "start": m.start()})
    for m in PHONE_RE.finditer(norm):
        # A number right after a wallet name is the scammer's wallet ID (eSewa/Khalti IDs are phone numbers).
        kind = "wallet" if WALLETS.search(norm[max(0, m.start() - 25):m.start()]) else "phone"
        found.append({"kind": kind, "value": m.group(1), "start": m.start()})
    seen, out = set(), []
    for f in sorted(found, key=lambda f: f["start"]):
        if f["value"] not in seen:
            seen.add(f["value"])
            out.append({"kind": f["kind"], "value": f["value"]})
    return out


def classify_query(q: str) -> dict | None:
    """Normalise a lookup query to one indicator, or None."""
    found = indicators(q.strip())
    return found[0] if found else None
