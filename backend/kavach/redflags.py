"""Rule-based red flags with character spans and weights.

Each rule has a weight in [0, 1]; the rule score is 1 - prod(1 - w) over distinct rules hit.
Rules with weight >= 0.5 are "strong": a request no honest sender makes.
"""
import re

RULES = [
    ("otp_request",
     r"(?:share|send|tell|reply with|forward|bhannus|bhanidinu|pathaunus|pathaidinus|भन्नुहोस्)\W+(?:\w+\W+){0,4}?"
     r"(?:otp|mpin|pin|code|verification code|कोड|digit)\b"
     r"|(?:otp|mpin|pin|code|कोड)\W+(?:\w+\W+){0,4}?(?:bhannus|bhanidinu|pathaunus|pathaidinus|भन्नुहोस्|share with|हामीलाई)",
     "Asks for your OTP, PIN or code. Real staff never ask for it.", 0.85),
    ("credentials", r"card number|expiry and pin|citizenship and mpin|entering mpin|\bmpin\b|pin ra otp|login details",
     "Asks for card or login details", 0.7),
    ("fee_first",
     r"processing fee|registration fee|form fee|joining fee|insurance fee|file charge|delivery charge|shipping|"
     r"clearance|customs|tax rs|advance|दर्ता शुल्क|बीमा शुल्क|शुल्क अग्रिम|अग्रिम|भन्सार|fee rs|join garna rs|first recharge|"
     r"visa stamping|legal fee|deposit rs",
     "Wants money paid before you get anything", 0.6),
    ("profit", r"guaranteed|double your money|double\b|\d+% (?:profit|नाफा|win rate)|daily \d+%|नाफा पक्का|पक्का|"
               r"roj rs|insider tip", "Promises guaranteed profit", 0.65),
    ("contacts_threat", r"contact list ka sabai|सबै सम्पर्कलाई|allow contacts|contacts? ko permission|post your photo",
     "Threatens you or wants your contacts", 0.7),
    ("legal_threat", r"arrest|warrant|mudda|मुद्दा|police le samatyo|case band|video viral|disconnected tonight|"
                     r"will be closed today|lagu padartha", "Threatens police, court or shame to scare you", 0.6),
    ("secrecy", r"don't tell|do not tell|kasailai nabhannu|call garna mildaina|गोप्य", "Asks you to keep it secret", 0.5),
    ("gift_card", r"gift card", "Asks for gift cards, which cannot be traced", 0.5),
    ("link", r"https?://\S+|\bwww\.\S+|\b(?:[a-z0-9-]+\.)+(?:com|net|info|xyz|online|app|co|ly|org|in|site|top|click|link|live)"
             r"(?:/[\w\-./]*)?", "Contains a link. Open official apps yourself instead.", 0.25),
    ("account_threat", r"blocked?|suspen\w*|freeze|deactivate|expire\w*|बन्द हुनेछ|block hudai|suspend hune|limited|"
                       r"रोक्का|निलम्बित|सिम बन्द", "Threatens to block your account", 0.35),
    ("urgency", r"urgent\w*|turuntai|aaja nai|24 hours|२४ घण्टा|ends today|seats? left|सीट सीमित|within \d+ (?:hours|days)|"
                r"तुरुन्तै|अहिले नै|ekdam urgent", "Creates urgency so you act without thinking", 0.25),
    ("prize", r"congratulations|lucky draw|winner|you won|jitnu bhayo|jityo|जित्यो|जित्नुभयो|पुरस्कार|prize|"
              r"भाग्यशाली|विजेता", "Says you won something you never entered", 0.35),
    ("personal_number", r"(?:\+?977[- ]?)?\b9[678]\d{8}\b", "Asks you to contact or pay a personal mobile number", 0.2),
    ("kyc", r"\bkyc\b", "Mentions KYC, a common scam hook", 0.2),
    ("too_easy", r"no interview|interview not needed|free visa|visa ready|0 cost visa|भिसा तयार|without documents|"
                 r"bina dhito|बिना धितो|no cib|salary slip not needed|guarantee", "Too-easy promise (no documents, ready visa)", 0.3),
    ("send_money",
     r"(?:rs\.?|रु\.?)\s?[\d,]+(?:\s?lakh|\s?लाख)?[^.!?\n]{0,40}?(?:pathaidinu|pathaidinus|pathaunus|pathau\b|halnu|halnus|"
     r"send|transfer|tirnus|पठाउनुहोस्|पठाइदेऊ|पठाइदिनुस्|तिर्नुहोस्)",
     "Asks you to send money", 0.4),
    ("new_number", r"naya number|new number|phone haraayo|नयाँ नम्बर", "Says they have a new number", 0.2),
]
REASONS_NE = {
    "otp_request": "OTP, PIN वा कोड माग्छ", "credentials": "कार्ड वा लगइन विवरण माग्छ",
    "fee_first": "पहिले नै पैसा तिर्न भन्छ", "profit": "पक्का नाफाको वाचा गर्छ",
    "contacts_threat": "धम्की दिन्छ वा सम्पर्क माग्छ", "legal_threat": "प्रहरी, अदालत वा बदनामीको डर देखाउँछ",
    "secrecy": "कसैलाई नभन्न भन्छ", "gift_card": "गिफ्ट कार्ड माग्छ", "link": "लिंक छ",
    "account_threat": "खाता बन्द गर्ने धम्की दिन्छ", "urgency": "हतार देखाउँछ",
    "prize": "भाग नलिएको कुरा जितेको भन्छ", "personal_number": "व्यक्तिगत नम्बरमा सम्पर्क वा भुक्तानी गर्न भन्छ",
    "kyc": "KYC को कुरा गर्छ", "too_easy": "अति सजिलो वाचा गर्छ", "send_money": "पैसा पठाउन भन्छ",
    "new_number": "नयाँ नम्बर भएको भन्छ",
}
COMPILED = [(key, re.compile(p, re.IGNORECASE), reason, w) for key, p, reason, w in RULES]
# Nepali negates with a verb prefix (nagarnus); a bare "na" is a softener ("pathaidinu na" = "please send")
NEGATION = re.compile(r"(?:\bnot|\bnever|n't|\bnagarnus|\bnadinus|नगर्नुहोस्|नदिनुहोस्)\s+$", re.IGNORECASE)


def find(text: str) -> list[dict]:
    hits = []
    for key, rx, reason, w in COMPILED:
        for m in rx.finditer(text):
            if NEGATION.search(text[max(0, m.start() - 12):m.start()]):
                continue  # "Do not share this code" is advice, not a request
            hits.append({"rule": key, "phrase": m.group(0), "start": m.start(), "end": m.end(),
                         "reason": reason, "weight": w, "strong": w >= 0.5})
    hits.sort(key=lambda h: (h["start"], -h["end"]))
    out, last_end = [], -1
    for h in hits:
        if h["start"] >= last_end:
            out.append(h)
            last_end = h["end"]
    return out


def score(flags: list[dict]) -> float:
    weights = {f["rule"]: f["weight"] for f in flags}
    p = 1.0
    for w in weights.values():
        p *= 1 - w
    return 1 - p
