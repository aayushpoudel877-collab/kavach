"""Link risk: official-domain registry, lexical features and a gradient-boosted model."""
import random
import re
from pathlib import Path
from urllib.parse import urlsplit

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier

from .labels import MODEL_DIR

# Official domains of the brands scammers copy most. brand token -> official registered domain.
OFFICIAL = {
    "esewa": "esewa.com.np", "khalti": "khalti.com", "imepay": "imepay.com.np", "fonepay": "fonepay.com",
    "mypay": "mypay.com.np", "nabil": "nabilbank.com", "nicasia": "nicasiabank.com",
    "globalime": "globalimebank.com", "everest": "everestbankltd.com", "nmb": "nmb.com.np",
    "himalayan": "himalayanbank.com", "rbb": "rbb.com.np", "siddhartha": "siddharthabank.com",
    "kumari": "kumaribank.com", "prabhu": "prabhubank.com", "sanima": "sanimabank.com",
    "nrb": "nrb.org.np", "ntc": "ntc.net.np", "ncell": "ncell.axiata.com", "police": "nepalpolice.gov.np",
    "dofe": "dofe.gov.np", "nta": "nta.gov.np", "daraz": "daraz.com.np", "pathao": "pathao.com",
}
OFFICIAL_DOMAINS = set(OFFICIAL.values())
OTHER_SAFE = ["google.com", "facebook.com", "youtube.com", "onlinekhabar.com", "ekantipur.com", "setopati.com",
              "wikipedia.org", "gov.np", "nepal.gov.np", "tu.edu.np", "ku.edu.np", "hamropatro.com", "github.com",
              "instagram.com", "tiktok.com", "viber.com", "microsoft.com", "linkedin.com", "worldbank.org"]
SHORTENERS = {"bit.ly", "tinyurl.com", "t.co", "goo.gl", "is.gd", "cutt.ly", "rb.gy", "shorturl.at", "tiny.cc", "ow.ly"}
RISKY_TLDS = {"xyz", "online", "site", "top", "click", "link", "live", "info", "shop", "tk", "cc", "app", "co", "me", "io"}
KEYWORDS = ["kyc", "verify", "login", "secure", "update", "prize", "gift", "lucky", "bonus", "claim", "reward",
            "account", "wallet", "free", "win", "loan", "job", "visa", "support", "help", "confirm", "otp"]
SECOND_LEVEL = {"com", "gov", "org", "edu", "net", "mil", "co"}


def registered_domain(host: str) -> str:
    parts = host.lower().strip(".").split(".")
    if len(parts) >= 3 and parts[-1] == "np" and parts[-2] in SECOND_LEVEL:
        return ".".join(parts[-3:])
    if len(parts) >= 3 and ".".join(parts[-3:]) in OFFICIAL_DOMAINS:
        return ".".join(parts[-3:])  # ncell.axiata.com
    return ".".join(parts[-2:])


def osa_distance(a: str, b: str) -> int:
    """Damerau-Levenshtein (optimal string alignment): catches swaps like 'esewa' -> 'eswea'."""
    d = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        d[i][0] = i
    for j in range(len(b) + 1):
        d[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            cost = a[i - 1] != b[j - 1]
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[-1][-1]


REASONS = {
    "official": "Official or well-known domain",
    "brand": "Uses the name '{0}' but is not {1}",
    "lookalike": "Looks like {0} with letters changed",
    "shortener": "Short link hides the real address",
    "tld": "Ending .{0} is common in scam links",
    "subdomains": "Many sub-parts in the address, a common disguise",
    "keywords": "Contains words like verify, login or prize",
}
HOMOGLYPHS = str.maketrans({"0": "o", "1": "l", "3": "e", "5": "s", "@": "a", "4": "a"})


def parse(url: str):
    u = url if re.match(r"^[a-z]+://", url, re.I) else "http://" + url
    s = urlsplit(u)
    return s.scheme, (s.hostname or "").lower(), s.path + ("?" + s.query if s.query else "")


def analyse(url: str) -> dict:
    """Features plus human-readable reasons for one URL."""
    scheme, host, path = parse(url)
    reg = registered_domain(host)
    label = reg.split(".")[0]
    flat = re.sub(r"[^a-z0-9]", "", host.translate(HOMOGLYPHS))
    tokens = set(re.split(r"[^a-z0-9]+", host.translate(HOMOGLYPHS)))
    # long brand names match anywhere (esewakyc); short ones (ntc, nta, nmb) only as a whole part, or "contact" hits "nta"
    brands_in_host = [b for b in OFFICIAL if (b in flat if len(b) > 4 else b in tokens)]
    brand = brands_in_host[0] if brands_in_host else None
    near = min(OFFICIAL, key=lambda b: osa_distance(label.translate(HOMOGLYPHS), b))
    near_d = osa_distance(label.translate(HOMOGLYPHS), near)
    official = reg in OFFICIAL_DOMAINS or reg in OTHER_SAFE
    imitates = None
    codes = []  # machine-readable, so the page can show them in Nepali
    if official:
        codes.append(("official",))
    else:
        if brand:
            imitates = OFFICIAL[brand]
            codes.append(("brand", brand, OFFICIAL[brand]))
        elif 0 < near_d <= max(1, len(near) // 4):
            imitates = OFFICIAL[near]
            codes.append(("lookalike", OFFICIAL[near]))
        if reg in SHORTENERS:
            codes.append(("shortener",))
        if reg.split(".")[-1] in RISKY_TLDS:
            codes.append(("tld", reg.split(".")[-1]))
        if host.count(".") >= 3:
            codes.append(("subdomains",))
    kw = sum(k in (host + path).lower() for k in KEYWORDS)
    if kw and not official:
        codes.append(("keywords",))
    reasons = [REASONS[c[0]].format(*c[1:]) for c in codes]
    feats = [len(url), len(host), host.count("."), host.count("-"), sum(c.isdigit() for c in host),
             int(scheme == "https"), int(reg in SHORTENERS), int(reg.split(".")[-1] in RISKY_TLDS),
             int(host.endswith(".np")), int(official), int(brand is not None and not official),
             near_d, kw, len(path), int(bool(re.match(r"^\d+\.\d+\.\d+\.\d+$", host)))]
    return {"features": feats, "imitates": imitates, "reasons": reasons, "codes": [list(c) for c in codes],
            "official": official, "domain": reg}


def _gen_urls(n=4000, seed=1):
    """Generated training URLs: official/known (0) vs phishing patterns (1)."""
    rng = random.Random(seed)
    paths = ["", "/", "/login", "/#/home", "/en/personal", "/offers", "/news/2026/12/story", "/about-us", "/contact"]
    out = []
    for _ in range(n // 2):
        d = rng.choice(list(OFFICIAL_DOMAINS) + OTHER_SAFE)
        out.append((rng.choice(["https://", "https://www.", "", "www."]) + d + rng.choice(paths), 0))
    for _ in range(n // 2):
        b = rng.choice(list(OFFICIAL))
        kw = rng.choice(KEYWORDS)
        tld = rng.choice(sorted(RISKY_TLDS) + ["com", "net", "org", "com.np"])
        typo = list(b)
        if len(typo) > 3:
            i = rng.randrange(len(typo) - 1)
            op = rng.choice(["swap", "drop", "dup", "glyph"])
            if op == "swap":
                typo[i], typo[i + 1] = typo[i + 1], typo[i]
            elif op == "drop":
                del typo[i]
            elif op == "dup":
                typo.insert(i, typo[i])
            else:
                typo[i] = {"o": "0", "l": "1", "e": "3", "s": "5", "a": "4"}.get(typo[i], typo[i])
        host = rng.choice([
            f"{b}-{kw}.{tld}", f"{kw}-{b}.{tld}", f"{b}{kw}.{tld}", "".join(typo) + f".{tld}",
            f"{b}.{OFFICIAL[b].split('.')[-1]}-{kw}.{tld}", f"{OFFICIAL[b]}.{kw}-{rng.randint(1, 99)}.{tld}",
            f"{kw}{rng.randint(10, 999)}.{tld}", rng.choice(sorted(SHORTENERS)),
        ])
        out.append((rng.choice(["http://", "https://", ""]) + host + rng.choice(["/", "/kyc", "/login", f"/{kw}", "/x7Gh2"]), 1))
    return out


class LinkModel:
    label = "Link risk model (gradient boosting)"

    def __init__(self, clf=None):
        self.clf = clf

    def fit(self):
        data = _gen_urls()
        X = np.array([analyse(u)["features"] for u, _ in data])
        y = np.array([lbl for _, lbl in data])
        self.clf = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.1).fit(X, y)
        return self

    def score(self, url: str) -> dict:
        a = analyse(url)
        risk = 0.02 if a["official"] else float(self.clf.predict_proba([a["features"]])[0, 1])
        return {"risk": round(risk, 3), "imitates": a["imitates"], "reasons": a["reasons"], "codes": a["codes"], "domain": a["domain"]}

    def save(self, d=MODEL_DIR):
        joblib.dump(self.clf, Path(d) / "links.joblib")

    @classmethod
    def load(cls, d=MODEL_DIR):
        return cls(joblib.load(Path(d) / "links.joblib"))
