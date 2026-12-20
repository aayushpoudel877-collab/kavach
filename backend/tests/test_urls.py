import pytest

from kavach.urls import LinkModel, analyse, osa_distance, registered_domain


@pytest.fixture(scope="module")
def links():
    return LinkModel().fit()


def test_registered_domain_handles_nepal_second_level():
    assert registered_domain("www.esewa.com.np") == "esewa.com.np"
    assert registered_domain("khalti.com.np-secure.live") == "np-secure.live"
    assert registered_domain("ncell.axiata.com") == "ncell.axiata.com"


def test_osa_counts_a_swap_as_one():
    assert osa_distance("esewa", "eswea") == 1
    assert osa_distance("khalti", "khalti") == 0


@pytest.mark.parametrize("url", ["https://esewa.com.np/#/login", "www.nabilbank.com", "daraz.com.np", "onlinekhabar.com"])
def test_official_sites_are_low_risk(links, url):
    assert links.score(url)["risk"] < 0.1


@pytest.mark.parametrize("url,imitates", [
    ("esewa-kyc-update.com", "esewa.com.np"), ("khalti.com.np-secure.live", "khalti.com"),
    ("eswea.com", "esewa.com.np"), ("nabil-secure-login.com", "nabilbank.com"), ("ntc-lucky.click", "ntc.net.np"),
])
def test_lookalikes_are_caught(links, url, imitates):
    s = links.score(url)
    assert s["risk"] > 0.9 and s["imitates"] == imitates


def test_short_brand_names_do_not_match_inside_words():
    assert analyse("contact-us.com")["imitates"] is None  # contains "nta"
    assert analyse("santa.com")["imitates"] is None


def test_shorteners_are_risky(links):
    assert links.score("bit.ly/3xNpL0an")["risk"] > 0.8
