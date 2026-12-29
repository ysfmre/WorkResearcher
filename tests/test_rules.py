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
    return json.dumps({"parts": {"bolum": 25, "beceri": 99, "deneyim": 25, "dil": 10}, "why": "w", "fits": ["a"], "gaps": [], "block": "", **k})


def letter(text):
    return json.dumps({"letter": text + " kelime" * 120, "bullets": ["b"], "talk": "t"})


def test_yapay_zeka_katmani():
    mk = lambda i, d="YBS, SQL, Python. Yeni mezun", **k: {**conv(description=d, enrichment={"experience_years_min": 0})[0], "id": i, **k}
    jobs = [mk("a"), mk("b"), mk("c", "YBS, SQL, Python. Yeni mezun. Geçerli YDS belgesi sunmak zorunludur"), mk("kamu", noscore=True), mk("d", ai=True, letter="As a senior student")]
    prompts = []
    def ask(p, key, model):
        prompts.append(p)
        if p.startswith("Aday için"):
            return letter("Haziran 2026 mezunuyum." if len([x for x in prompts if x.startswith("Aday için")]) != 2 else "As a senior student who graduated,")
        n = len([x for x in prompts if x.startswith("Sen seçici")])
        return ["", answer(), "bozuk", "bozuk", answer(block="YDS şart", block_kind="belge", block_quote="Geçerli YDS belgesi sunmak zorunludur"), answer()][n]
    for j in jobs:
        ai.settle(j, P)
    assert "letter" not in jobs[4]
    line = ai.improve(jobs, {**P, "summary": "Aday, Haziran 2026 mezunu, ali@x.com, +90 500 000 00 00"}, "k", ask=ask, pause=0)
    a, b, c, k, d = jobs
    assert a["ai"] == ai.VERSION and a["parts"]["bolum"] == 25 and a["letter"] and a["letterBy"] == ai.LETTER_MODEL
    assert not b.get("ai") and "letter" not in c and c["block"] and not k.get("ai") and d["letter"].startswith("Haziran")
    assert "3 ilan" in line["note"] and "2 ön yazı" in line["note"] and not any("ali@" in p or "500 000" in p for p in prompts)
    again, _ = run.merge([a], [mk("a", parts={"bolum": 0})], "2026-12-28")
    assert again[0]["letter"] and again[0]["parts"] == a["parts"]


def test_puan_sisirme_ve_ogrenci():
    beymen = conv(title="Microsoft Fabric Data Engineer", description="Microsoft Fabric, SAP, data warehouse and Power BI.")[0]
    beymen.update(ai=1, parts={"bolum": 25, "beceri": 28, "deneyim": 25, "sehir": 10, "dil": 10})
    ai.settle(beymen, P)
    assert beymen["parts"]["bolum"] == 14 and beymen["parts"]["deneyim"] == 17 and ai.total(beymen) < 75
    assert conv(title="AI Engineer (Compulsory Internship)")[0]["block"] and conv(title="Data Intern", description="You are currently enrolled in a university program.")[0]["block"]
    assert not conv(title="Data Stajyer", description="4. sınıf öğrencisi veya yeni mezun")[0]["block"] and not conv(title="Data Stajyer", description="Zorunlu staj şartı aranmamaktadır.")[0]["block"]
    assert conv(title="Data Analyst Professional - Online Facilitation")[1] == "alan dışı"


def test_on_yazi_denetimi():
    facts = "Haziran 2026 mezunu, 30 günlük işi 1 güne indirdi"
    assert ai.clean_letter(letter("2026 mezunuyum, 30 günü 1 güne indirdim."), facts)["letter"]
    for bad in ("Son sınıf öğrencisiyim, 2026 mezunu olacağım.", "2026 mezunuyum, 5 yıl deneyimim var.", "Merhaba,"):
        try:
            ai.clean_letter(letter(bad), facts)
        except ValueError:
            continue
        raise AssertionError(bad)


def test_yapay_zeka_siniri():
    import urllib.error
    def ask(*_):
        raise urllib.error.HTTPError("u", 429, "", {}, None)
    j = conv(description="YBS, SQL, Python")[0]
    line = ai.improve([j], P, "k", ask=ask, pause=0)
    assert line["status"] == "Durdu" and not j.get("ai")


def test_kamu_turleri():
    assert extra.kind("Adalet Bakanlığı 22 Sözleşmeli Bilişim Personeli Alımı") == ("Bilişim", 3)
    assert extra.kind("Hazine ve Maliye Bakanlığı Müfettiş Yardımcılığı Giriş Sınavı")[1] == 2 and extra.kind("Stajyer Muhasebe Kontrolörlüğü")[1] == 2
    assert extra.kind("Balıkesir Üniversitesi Sözleşmeli Personel Alımı")[1] == 1


def test_kamu_ayrintilari():
    feed = [{"id": "kamu-a", "url": "https://kariyerkapisi.gov.tr/IlanDetay?i=77", "title": "Alım", "posted": "2026-12-20", "firstSeen": "2026-12-27", "lastSeen": "2026-12-27", "region": "kamu", "noscore": True}]
    data = {"at": "2026-12-27T16:05", "items": [
        {"title": "Bakanlık Bilişim Personeli", "url": "https://kariyerkapisi.gov.tr/IlanDetay?i=77", "degrees": "YBS", "score": "P3 en az 70", "deadline": "2027-01-05", "verified": "resmî metin"},
        {"title": "Geçmiş", "url": "https://x.gov.tr/1", "deadline": "2026-12-01"}, {"title": "Bozuk", "url": "javascript:1"}, {"title": "Kurum Uzman Yardımcılığı", "url": "https://x.gov.tr/2"}]}
    out = extra.public_details(data, feed, "2026-12-27")
    assert [j["id"] for j in out] == ["kamu-a", "kamu-x-gov-tr-2"] and out[0]["terms"][0] == ["Bölüm", "YBS"] and out[0]["posted"] == "2026-12-20" and out[0]["rank"] == 6
    assert len(extra.public_details({**data, "at": "2026-12-01"}, feed, "2026-12-27")) == 1


LAB = {**P, "student": True, "graduates": "2027'de", "degrees": ["biyoloji", "biology"], "not_degrees": ["moleküler biyoloji"], "related_degrees": ["moleküler biyoloji", "fen bilimleri"],
       "required_text": ["ilaç", "biyotek", "gmp"], "exclude_text": ["gıda sektörü"], "wanted_titles": ["kalite", "staj"]}


def lab(title, text):
    return run.convert("l", "tr", job(title=title, description=text), LAB, "2026-12-27")


def test_ikinci_profil_ogrenci():
    staj = lab("Kalite Kontrol Stajyeri", "İlaç firmasında, Biyoloji 4. sınıf öğrencisi. Zorunlu staj")[0]
    tam = lab("Kalite Kontrol Uzmanı", "İlaç, GMP. Moleküler Biyoloji mezunu")[0]
    assert not staj["block"] and staj["parts"]["bolum"] == 25 and staj["parts"]["deneyim"] >= 21
    assert tam["parts"]["bolum"] == 17 and tam["parts"]["deneyim"] == 8 and "2027" in " ".join(tam["gaps"])
    assert lab("Kalite Kontrol Uzmanı", "Demiryolu projesi")[1] == "alakasız sektör" and lab("Kalite Uzmanı", "Gıda sektörü ve ilaç")[1] == "alan dışı"
    assert "ÖĞRENCİSİ" in ai.prompt(ai.SCORE, LAB) and "MEZUN oldu" in ai.prompt(ai.LETTER, P) and "%" not in ai.prompt(ai.LETTER, LAB).replace("%100", "")
    try:
        ai.clean_letter(letter("Biyoloji bölümünden mezun oldum."), "", True)
        raise AssertionError
    except ValueError:
        pass


def test_maas():
    pay = rules.monthly_pay
    assert pay({}, "Maaş: 55.000 - 72.500 TL net") == 72500 and pay({}, "Ciromuz 90.000 TL") is None and pay({}, "Ücret 2.500.000 TL") is None
    assert pay({"salary_currency": "TRY", "salary_max": 60000, "salary_period": "month"}, "") == 60000 and pay({}, "maaş yazmıyor") is None
    kind = {**LAB, "min_salary": 70000}
    low = rules.score({"title": "Kalite Stajyeri"}, "İlaç stajı, net ücret 40.000 TL", "tr", kind)
    high = rules.score({"title": "Kalite Uzmanı"}, "İlaç, maaş 75.000 TL", "tr", kind)
    assert "hedefinin altında" in " ".join(low["gaps"]) and "75.000" in " ".join(high["fits"])


def test_mezuniyete_kadar_staj_ve_yari_zamanli():
    base = {**LAB, "early_until": "2027-06-01", "min_salary": 50000, "bonus_words": ["farsça"], "after": {"student": False, "graduated": "Mayıs 2027'de"}}
    now, later = rules.phase(base, "2027-05-31"), rules.phase(base, "2027-06-01")
    go = lambda p, title, text="İlaç, GMP", **k: run.convert("l", "tr", job(title=title, description=text, **k), p, "2026-12-27")
    assert go(now, "Kalite Uzmanı")[1] == "tam zamanlı" and go(later, "Kalite Uzmanı")[0]
    assert go(now, "Kalite Uzmanı", "İlaç, GMP. Daha önce staj yapmış olmak tercih sebebidir")[1] == "tam zamanlı"
    assert go(now, "Kalite Stajyeri", employment_type="full_time")[0] and go(now, "Kalite Asistanı", employment_type="part_time")[0]
    assert go(now, "Kalite Destek", "İlaç firması. Haftada en az 3 gün çalışabilecek")[0]
    pay = go(now, "Kalite Stajyeri", "İlaç. Net ücret 30.000 TL")[0]
    assert "30.000 TL" in " ".join(pay["fits"]) and "altında" not in " ".join(pay["gaps"])
    assert go(now, "Tercüman", "Farsça bilen, yarı zamanlı")[0] and go(now, "Tercüman", "Rusça, yarı zamanlı")[1] == "alakasız unvan"
    assert not now["early_only"] is False and later["early_only"] is False and "Mayıs 2027'de MEZUN" in ai.prompt(ai.LETTER, later)
    assert rules.phase(P, "2027-06-01") is P


def test_eczacilik_isteyen_ilan_isaretlenir():
    assert "Eczacılık" in lab("Kalite Stajyeri", "İlaç. Eczacılık Fakültelerinde okuyan")[0]["block"]
    assert not lab("Kalite Stajyeri", "İlaç. Eczacılık Fakültesi veya Biyoloji okuyan")[0]["block"]


def test_yeni_mezun_ifadesi_deneyim_sayilir():
    exp = rules.experience
    assert exp({"title": "Yeni Mezun (İşletme)"}, "tercihen en fazla 1 yıl") == 0 and exp({}, "Deneyimli veya deneyimsiz adaylara açık") == 0
    assert exp({}, "En az 3 yıl deneyim. Yeni mezun değil") == 3 and exp({}, "Raporlama yapacak") is None
    j = {**conv(description="Yeni mezun adaylar başvurabilir, SQL")[0], "ai": ai.VERSION}
    j["parts"] = {**j["parts"], "deneyim": 17}
    ai.settle(j, P)
    assert j["parts"]["deneyim"] == 25


def test_engel_ilandaki_cumleyle_kanitlanir():
    ok = lambda text, prof=P, **k: bool(ai.clean(answer(block="x", **k), text, prof)["block"])
    toyota = "Bachelor's degree in Engineering or Social Sciences. Location is Sakarya"
    assert not ok(toyota, block_kind="diploma", block_quote="Bachelor's degree in Engineering or Social Sciences")
    assert not ok(toyota, block_kind="şehir", block_quote="Location is Sakarya") and not ok(toyota)
    assert not ok("SQL bilen", block_kind="belge", block_quote="Geçerli YDS belgesi zorunlu")
    assert not ok("Tercihen Almanca bilen", block_kind="dil", block_quote="Tercihen Almanca bilen")
    assert ok("Fluent Japanese is required.", block_kind="dil", block_quote="Fluent Japanese is required")
    assert ok("Endüstri Mühendisliği mezunu olmak", block_kind="diploma", block_quote="Endüstri Mühendisliği mezunu olmak")
    assert ok("Biyoloji mezunu olmak", LAB, block_kind="diploma", block_quote="Biyoloji mezunu olmak")


def test_eski_surum_puani_silinir():
    j = {**conv(description="YBS, SQL, Python. Yeni mezun")[0], "ai": ai.VERSION - 1, "block": "Şehir uymuyor", "letter": "x"}
    ai.settle(j, P)
    assert not j["block"] and "ai" not in j and "letter" not in j and sum(j["parts"].values()) > 60


def test_kamu_uymayan_sart():
    m = lambda **k: extra.misfit(k, P)
    assert "5 yıl" in m(experience="En az 5 yıl") and "P48" in m(score="P48, en az 80", degrees="İktisat")
    assert not m(degrees="Tüm lisans bölümleri", score="P3, en az 70") and "bölümün" in m(degrees="İktisat, Maliye", score="P3")
    assert not m(degrees="Yönetim Bilişim Sistemleri, İşletme", score="P3") and not m(degrees="İİBF ilgili bölümleri") and not m()


def test_kamu_akista_duran_eski_ilan_kalir():
    rss = "<rss><channel><item><title>Müfettiş Yardımcısı Alımı</title><link>https://k.test/1</link><pubDate>Tue, 01 Dec 2026 10:00:00 +0300</pubDate></item></channel></rss>"
    assert len(extra.public_feed({"name": "K", "feed": "x", "exclude": []}, P, "2026-12-28", lambda u: rss)[0]) == 1


def test_kamu_bolum_karari_gorevden():
    assert "bölümün" in extra.misfit({"ybs": "hayır", "degrees": "ilgili bölümler"}, P) and not extra.misfit({"ybs": "evet", "degrees": "İktisat"}, P)


def test_claude_kutusu(tmp_path):
    from collector import seal
    box, pw = seal.new_box("uzun-bir-parola-1"), "uzun-bir-parola-1"
    (tmp_path / "k").write_text(json.dumps(box))
    x = {"title": "CRM Uzmanı", "company": "Örnek", "url": "https://freehire.me/jobs/crm-uzmani-x1?utm=1", "parts": {"bolum": 25, "beceri": 99, "deneyim": 17, "sehir": 10, "dil": 8}, "why": "Uyuyor", "letter": "Merhaba", "posted": "2026-12-23", "gaps": ["SAP"]}
    sealed = json.dumps(seal.close({"items": [x, {**x, "url": "javascript:1"}, {"title": "Eksik"}]}, box["public"]))
    assert "CRM" not in sealed and "Merhaba" not in sealed
    (tmp_path / "2026-12-28-1610.json").write_text(sealed)
    (tmp_path / "2026-12-28-1700.json").write_text("bozuk")
    got, bad = seal.arrivals(pw, "2026-12-28", tmp_path / "k", tmp_path)
    assert bad == 1 and [j["id"] for j in got] == ["crm-uzmani-x1"] and got[0]["parts"]["beceri"] == rules.MAX["beceri"]
    jobs = [{**conv(description="SQL")[0], "id": "crm-uzmani-x1", "text": "SQL bilen", "block": "Yanlış engel", "ai": ai.VERSION}]
    assert seal.blend(jobs, got, ai.VERSION) == 0 and jobs[0]["by"] == "claude" and not jobs[0]["block"] and jobs[0]["text"] == "SQL bilen"
    ai.settle(jobs[0], P)
    assert jobs[0]["parts"]["bolum"] == 25 and jobs[0]["letter"] == "Merhaba"
    again, _ = run.merge(jobs, [{**conv(description="SQL")[0], "id": "crm-uzmani-x1"}], "2026-12-29")
    assert again[0]["by"] == "claude" and again[0]["why"] == "Uyuyor"
    empty = []
    assert seal.blend(empty, got, ai.VERSION) == 1 and seal.blend(empty, got, ai.VERSION) == 0 and len(empty) == 1
    with pytest.raises(Exception):
        seal.arrivals("baska-bir-parola", "2026-12-28", tmp_path / "k", tmp_path)


def test_yetkinlikler_tam_metinden():
    j, _ = conv(description="Genel tanıtım. " * 300 + "Tableau ve SAP'yi bilen, NoSQL kullanan, RAPORLAMAYI seven")
    assert "Tableau" not in j["text"] and {"Tableau", "SAP", "NoSQL", "Raporlama"} <= set(j["wants"]) and "SQL" not in j["wants"]
