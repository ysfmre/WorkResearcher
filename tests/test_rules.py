import json
import pathlib

import pytest

from collector import ai, crypto, rules, run, sources as extra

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
    assert list(found) == ["s1"] and len(failed) == 1 and unread == {"tr": 20}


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


def test_istenmeyen_ve_tercih_edilen_beceri():
    j, _ = conv(description="Python bilen. SAP bilgisi şart değil. Tableau tercih sebebidir.")
    assert "SAP" not in j["asks"] and "Python" in j["asks"] and any("Tableau (tercih)" in g for g in j["gaps"])


def test_son_basvuru_tarihi():
    assert extra.deadline("Son başvuru tarihi: 23.01.2027") == "2027-01-23"
    assert extra.deadline("Başvuru bitiş tarihi 5 Şubat 2027") == "2027-02-05"
    assert extra.deadline("Kuruluş tarihi 01.01.1990") == ""


LD = '<script type="application/ld+json">{"@graph":[{"@type":"JobPosting","title":"Veri Analisti","hiringOrganization":{"name":"Örnek"},"jobLocation":{"address":{"addressLocality":"İzmir"}},"description":"&lt;p&gt;SQL&lt;/p&gt;","datePosted":"2026-12-26","validThrough":"2027-01-20T00:00"}]}</script>'


def test_liste_kaynagi():
    src = {"name": "Örnek", "list": "https://x.test/jobs?p={n}", "pages": 5, "link": r'href="(/jobs/detail/[^"?#]+)'}
    page = '<a href="/jobs/detail/veri-analisti-1">a</a><a href="/jobs/detail/garson-2">b</a>'
    asked = []
    get = lambda u: asked.append(u) or (LD if "detail" in u else page)
    out, seen, _ = extra.listed(src, ["veri"], set(), get, 0)
    (region, raw), = out.values()
    j, _ = run.convert("örnek-1", region, raw, P, "2026-12-27")
    assert seen == 2 and j["deadline"] == "2027-01-20" and j["city"] == "İzmir" and j["url"].endswith("analisti-1") and "SQL" in j["asks"]
    assert len(asked) == 3
    with pytest.raises(ValueError):
        extra.listed(src, ["veri"], set(), lambda u: "<html></html>", 0)


def test_kamu_akisi():
    rss = "<rss><channel>" + "".join(f"<item><title>{t}</title><link>https://k.test/{i}</link><pubDate>Sat, 26 Dec 2026 10:00:00 +0300</pubDate></item>" for i, t in enumerate(["Uzman Yardımcısı Alımı", "Avukat Alımı"])) + "</channel></rss>"
    out, seen = extra.public_feed({"name": "K", "feed": "x", "exclude": ["avukat"]}, P, "2026-12-27", lambda u: rss)
    assert seen == 2 and [j["title"] for j in out] == ["Uzman Yardımcısı Alımı"] and out[0]["posted"] == "2026-12-26"


def test_resmi_kaynak_karari():
    assert "İyi işaret" in rules.verdict({"source_type": "ats", "source": "lever"}, [])
    assert "Kontrol et" in rules.verdict({"source_type": "aggregator"}, [])


def test_alakasiz_unvan():
    assert conv(title="Muhasebe Uzmanı", description="Excel")[1] == "alakasız unvan"
    assert conv(title="Verimlilik ve Süreç Uzmanı")[0]


def test_ld_olmayan_ayrinti():
    page = '<title>x</title><meta property="og:title" content="Veri Analisti - Örnek A.Ş."><body><script>var a=1</script><h1>Veri Analisti</h1><p>SQL bilen</p></body>'
    j = extra.from_page(page, "https://x.test/1", "Örnek")
    assert j["title"] == "Veri Analisti" and "SQL bilen" in j["description"] and "var a" not in j["description"]


def answer(**k):
    return json.dumps({"parts": {"bolum": 25, "beceri": 99, "deneyim": 21, "sehir": 10, "dil": 8}, "why": "w", "fits": ["a"], "gaps": [], "block": "", "letter": "Merhaba", "bullets": ["b"], "talk": "t", **k})


def test_yapay_zeka_katmani():
    mk = lambda i, **k: {**conv(description="YBS, SQL, Python")[0], "id": i, **k}
    jobs = [mk("a"), mk("b"), mk("c"), mk("kamu", noscore=True)]
    replies = iter([answer(), "bozuk", "bozuk", answer(block="Mühendislik şart")])
    prompts = []
    line = ai.improve(jobs, {**P, "summary": "Aday, ali@x.com, +90 500 000 00 00"}, "k", ask=lambda p, *_: prompts.append(p) or next(replies), pause=0)
    a, b, c, k = jobs
    assert a["ai"] and a["parts"]["beceri"] == 30 and a["letter"] and not b.get("ai") and "letter" not in c and not k.get("ai")
    assert "2 ilan" in line["note"] and "1 yanıt" in line["note"] and not any("ali@" in p or "500 000" in p for p in prompts)
    again, _ = run.merge([a], [mk("a", parts={"bolum": 0})], "2026-12-28")
    assert again[0]["parts"]["beceri"] == 30 and again[0]["letter"]


def test_yapay_zeka_siniri():
    import urllib.error
    def ask(*_):
        raise urllib.error.HTTPError("u", 429, "", {}, None)
    j = conv(description="YBS, SQL, Python")[0]
    line = ai.improve([j], P, "k", ask=ask, pause=0)
    assert line["status"] == "Durdu" and not j.get("ai")
