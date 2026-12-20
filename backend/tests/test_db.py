from kavach.db import Store


def test_reports_count_once_per_person_per_day(tmp_path):
    s = Store(tmp_path / "t.db")
    ind = [{"kind": "phone", "value": "9812345678"}, {"kind": "url", "value": "esewa-kyc.xyz"}]
    assert s.report(ind, "wallet_kyc", "1.2.3.4") == 2
    assert s.report(ind, "wallet_kyc", "1.2.3.4") == 0
    assert s.report(ind[:1], "lottery_prize", "5.6.7.8") == 1
    assert s.counts(["9812345678", "esewa-kyc.xyz", "nothing"]) == {"9812345678": 2, "esewa-kyc.xyz": 1}
    look = s.lookup("9812345678")
    assert look["reports"] == 2 and look["types"] == {"wallet_kyc": 1, "lottery_prize": 1}


def test_reporter_is_hashed(tmp_path):
    s = Store(tmp_path / "t.db")
    s.report([{"kind": "phone", "value": "9812345678"}], None, "1.2.3.4")
    stored = s.con.execute("SELECT reporter FROM reports").fetchone()[0]
    assert "1.2.3.4" not in stored and len(stored) == 64


def test_feedback_and_export_keep_only_consented_text(tmp_path):
    s = Store(tmp_path / "t.db")
    s.feedback("safe", False, "wallet_kyc", "KYC update garnus link ma")
    s.feedback("likely_scam", True, "lottery_prize", None)
    n = s.export_community(tmp_path / "c.csv")
    assert n == 1 and "KYC update" in (tmp_path / "c.csv").read_text(encoding="utf-8")


def test_stats_shape(tmp_path):
    s = Store(tmp_path / "t.db")
    s.count_check("safe"), s.count_check("safe"), s.count_check("likely_scam")
    st = s.stats()
    assert len(st["last_30_days"]) == 30
    assert st["checks_30_days"] == {"safe": 2, "likely_scam": 1}
