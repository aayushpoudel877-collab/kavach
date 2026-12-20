from kavach.text import classify_query, indicators, transliterate


def test_transliterate_reads_like_typed_nepali():
    assert transliterate("घर") == "ghar"
    assert transliterate("बधाई छ") == "badhai chha"
    assert transliterate("खाता २४ घण्टाभित्र बन्द हुनेछ।") == "khata 24 ghantabhitra banda hunechha."


def test_indicators_find_links_numbers_and_wallets():
    found = indicators("eSewa 9812345678 ma pathaunus, call ९८४९०१२३४५, visit https://esewa-kyc.xyz/login. or nabil.com.np")
    assert {"kind": "wallet", "value": "9812345678"} in found
    assert {"kind": "phone", "value": "9849012345"} in found  # Devanagari digits normalised
    assert {"kind": "url", "value": "https://esewa-kyc.xyz/login"} in found
    assert {"kind": "url", "value": "nabil.com.np"} in found


def test_indicators_ignore_amounts_and_dedupe():
    assert indicators("Rs 1,00,000 and 25,000.50") == []
    assert len(indicators("9812345678 9812345678")) == 1
    assert classify_query("  +977-9812345678 ")["value"] == "9812345678"
    assert classify_query("hello") is None
