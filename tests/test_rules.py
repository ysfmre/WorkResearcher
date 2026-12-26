import json
import pathlib

import pytest

from collector import crypto, rules, run

P = json.loads((pathlib.Path(__file__).parent.parent / "config" / "profile.example.json").read_text("utf-8"))


def job(**k):
    return {"title": "Veri Analisti", "company": "Örnek", "location": "İstanbul, Türkiye", "countries": ["tr"], "regions": ["mena"], "work_mode": "hybrid", "enrichment": {}, "reality": {}, "description": "", **k}


def conv(region="tr", **k):
    return run.convert("x", region, job(**k), P, "2026-12-27")


def test_deneyim_siniri():
    assert conv(enrichment={"experience_years_min": 3})[0]
    assert conv(enrichment={"experience_years_min": 4})[1] == "deneyim"
    assert conv(description="En az 5 yıl deneyim")[1] == "deneyim"
    assert conv(title="Kıdemli Veri Analisti")[1] == "deneyim"
    assert conv(title="Kıdemli Veri Analisti", enrichment={"experience_years_min": 2})[0]


def test_puan_aciklanabilir_ve_sinirli():
    good, _ = conv(description="YBS mezunu, Python, SQL ve Power BI bilen", enrichment={"experience_years_min": 0})
    weak, _ = conv(description="Tableau, SAP ve ERP bilen", enrichment={"experience_years_min": 3})
    total = lambda j: sum(j["parts"].values())
    assert total(good) > 85 > 60 > total(weak)
    for j in (good, weak):
        assert all(0 <= j["parts"][k] <= m for k, m in rules.MAX.items())


def test_sozcuk_siniri():
    assert not rules.has("sql", "NoSQL")
    assert rules.has("izmir", "İZMİR, Türkiye")


def test_askerlik_engeli():
    assert conv(description="Askerliğini tamamlamış veya muaf")[0]["block"]
    assert not conv(description="Askerlik durumu sorulmaz")[0]["block"]


def test_yurtdisi_kurallari():
    assert conv("uzak", countries=["us"], regions=["north_america"], work_mode="remote")[1] == "ülke şartı"
    assert conv("uzak", description="Must be legally authorized to work in the United States")[1] == "ülke şartı"
    assert conv("uzak", enrichment={"posting_language": "de"})[1] == "dil"
    assert conv("vize", countries=["de"], description="Great team")[1] == "destek metinde yok"
    assert conv("vize", countries=["de"], description="We do not offer visa sponsorship")[1] == "ülke şartı"
    assert conv("vize", countries=["de"], description="We offer visa sponsorship")[0]


def test_risk_isaretleri():
    j, _ = conv("uzak", description="Interview via Telegram. Pay a registration fee.", reality={"fake_freshness": True})
    assert j["risky"] and j["trust"].count(";") == 2


def test_birlestirme():
    a = {"id": "a", "firstSeen": "2026-12-20", "lastSeen": "2026-12-20"}
    old = {"id": "o", "firstSeen": "2026-10-01", "lastSeen": "2026-10-01"}
    jobs, fresh = run.merge([a, old], [{"id": "a", "firstSeen": "2026-12-27", "lastSeen": "2026-12-27"}, {"id": "b", "firstSeen": "2026-12-27", "lastSeen": "2026-12-27"}], "2026-12-27")
    d = {j["id"]: j for j in jobs}
    assert set(d) == {"a", "b"} and fresh == 1 and d["a"]["firstSeen"] == "2026-12-20" and d["a"]["lastSeen"] == "2026-12-27"


def test_bir_arama_bozulursa_digerleri_surer():
    def get(p):
        if p["q"] == "bozuk":
            raise TimeoutError
        return {"data": [job(public_slug="s1")], "meta": {"total": 120}}
    found, failed, unread = run.collect([{"region": "tr", "queries": ["bozuk", "veri"], "pages": 2, "params": {}}], get, 0)
    assert list(found) == ["s1"] and len(failed) == 1 and unread == 20


def test_sifreleme():
    box = crypto.encrypt({"a": "ığüşöç"}, "uzun-bir-parola-1")
    assert crypto.decrypt(box, "uzun-bir-parola-1") == {"a": "ığüşöç"}
    with pytest.raises(Exception):
        crypto.decrypt(box, "yanlis-bir-parola")
    with pytest.raises(ValueError):
        crypto.encrypt({}, "kisa")


def test_buyuk_i_harfi():
    j, _ = conv(description="Power BI ve SQL", location="Istanbul, Türkiye")
    assert "Power BI" in j["asks"] and j["parts"]["sehir"] == 10


def test_deneyim_araligi():
    assert conv(description="3-5 yıl deneyimli")[0]["exp"] == "En az 3 yıl"
    assert conv(description="5-7 years of experience")[1] == "deneyim"


def test_kopya_ilanlar():
    a = {"title": "İş Analisti", "company": "Securitas Güvenlik Hizmetleri A.Ş.", "region": "tr", "text": "uzun metin"}
    b = {**a, "company": "Securitas Güvenlik", "text": "kısa"}
    g = {**a, "company": "Firma gizli"}
    assert run.dedupe([b, a]) == [a] and len(run.dedupe([g, {**g}])) == 2
