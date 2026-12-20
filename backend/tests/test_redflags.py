from kavach import redflags


def rules(text):
    return {f["rule"] for f in redflags.find(text)}


def test_otp_request_is_strong():
    flags = redflags.find("Galti le OTP gayo, tyo code pathaidinus na")
    assert any(f["rule"] == "otp_request" and f["strong"] for f in flags)


def test_advice_not_to_share_is_not_a_request():
    assert "otp_request" not in rules("Your OTP is 4821. Do not share this code with anyone.")
    assert "otp_request" not in rules("Never share your PIN or OTP")


def test_devanagari_rules():
    assert {"prize", "fee_first"} <= rules("तपाईंले पुरस्कार जित्नुभयो। दर्ता शुल्क पठाउनुहोस्")


def test_spans_point_at_the_phrase_and_do_not_overlap():
    text = "Account blocked! Update KYC at esewa-kyc.xyz"
    flags = redflags.find(text)
    assert all(text[f["start"]:f["end"]] == f["phrase"] for f in flags)
    assert all(a["end"] <= b["start"] for a, b in zip(flags, flags[1:]))


def test_score_grows_with_distinct_rules_only():
    one = redflags.score(redflags.find("urgent"))
    two = redflags.score(redflags.find("urgent, account blocked"))
    same = redflags.score(redflags.find("urgent urgent urgent"))
    assert 0 < one < two < 1 and same == one
    assert redflags.score([]) == 0


def test_nepali_softener_na_is_not_negation():
    assert {"send_money", "personal_number"} <= rules("Rs 20,000 eSewa ma pathaidinu na 9812345678")
