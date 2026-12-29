"""İlanı eleme, puanlama ve risk kuralları. Ağ erişimi yok, hepsi test edilebilir saf fonksiyonlar."""
import html
import re

MAX = {"bolum": 25, "beceri": 30, "deneyim": 25, "sehir": 10, "dil": 10}

NO_VISA = re.compile(r"no (visa )?sponsor|not (be )?(able|eligible)[^.]{0,40}sponsor|without (visa )?sponsor|cannot sponsor|"
                     r"legally authori[sz]ed to work|(us|u\.s\.) citizen|security clearance|do(es)? not (offer|provide)[^.]{0,30}sponsor", re.I)
VISA = re.compile(r"visa (sponsorship|support)|sponsor(s|ing)? (your |a )?(work )?(visa|permit)|immigration sponsorship", re.I)
RELOCATION = re.compile(r"relocation (assistance|support|package|budget)", re.I)
MILITARY = re.compile(r"askerli[kğ][^.;<]{0,60}(tamamla|yapmış|yapmis|muaf|ilişi[kğ]i|yükümlülü[kğ]ü (bulunma|olma))", re.I)
ENGINEER_ONLY = re.compile(r"mühendisli[kğ][^.;]{0,40}(diploması|mezunu olmak) (şart|zorunlu)", re.I)
RED_FLAGS = {
    "Görüşme yalnız Telegram veya WhatsApp üzerinden olabilir": re.compile(r"(contact|text|message|interview|apply)[^.]{0,40}(telegram|whatsapp)", re.I),
    "Adaydan para istiyor olabilir": re.compile(r"(registration|training|processing|application) fee|deposit (is )?required|purchase your own equipment upfront", re.I),
    "Kişisel e-posta adresi kullanıyor": re.compile(r"[\w.+-]+@(gmail|yahoo|hotmail|outlook)\.com", re.I),
}

# İş ilanı olmayan veya hedefin dışında kalan unvanlar
NOISE = re.compile(r"online facilitation|facilitator|data entry|veri giriş|data contributor|script editor|webinar|bootcamp|yön verin|"
                   r"yazılımcı yetiştirme|co-?founder|praktikum|stage a lungo", re.I)
STUDENT = re.compile(r"zorunlu staj|compulsory intern|mandatory intern|pflichtpraktikum|(3|4|son)\.? ?(ve 4\. ?)?sınıf|halen öğrenci|aktif öğrenci|öğrenciliği|öğrencisi ol|"
                     r"öğrenimine devam|currently (enrolled|pursuing|studying)|(enrolled|pursuing|studying) (in|at|for|towards) an? |must be a student", re.I)
GRADUATE = re.compile(r"mezun|graduates?\b|graduated", re.I)


EARLY = re.compile(r"\bstaj|\binterns?(hip)?\b|öğrenci|\bstudents?\b|part.?time|yarı zamanlı|genç yetenek|mezun olacak|trainee", re.I)


EARLY_TYPES = {"internship", "part_time", "fellowship", "freelance"}
EARLY_TITLE = re.compile(r"\bstaj|\binterns?(hip)?\b|öğrenci|\bstudents?\b|part.?time|yarı zamanlı|bursiyer|genç yetenek|dönemsel|freelance", re.I)
EARLY_TEXT = re.compile(r"uzun dönem(li)? staj|stajyer(i|ler)? (arıyoruz|aranmakta|arayış)|part.?time|yarı zamanlı|haftada (en az )?[2-4] ?(-|–|veya|ya da)? ?[2-4]? ?(tam )?gün|bursiyer", re.I)


def early(job, text):
    """Staj, yarı zamanlı veya öğrenciye açık iş mi? Etiket yanlış olabildiği için başlık ve metne de bakar."""
    kinds = {job.get("employment_type"), (job.get("enrichment") or {}).get("employment_type")}
    title = job.get("title", "")
    return bool(kinds & EARLY_TYPES or EARLY_TITLE.search(title) or EARLY_TEXT.search(text) or student_only(title, text))


def phase(profile, today):
    """Mezuniyet tarihi gelince profilin "after" bölümünü uygular: staj süzgeci kalkar, tam zamanlı işler gelir."""
    until = profile.get("early_until")
    return {**profile, "early_only": today < until, **(profile.get("after", {}) if today >= until else {})} if until else profile


def student_only(title, text):
    """Yalnız öğrenciye açık ilanı bulur. Aynı cümle mezunu da kabul ediyorsa saymaz."""
    if re.search(r"zorunlu staj|compulsory|mandatory", title, re.I):
        return True
    return any(STUDENT.search(x) and not GRADUATE.search(x) and not NEGATED.search(x) for x in re.split(r"(?<=[.;!?•·*])\s+|\n+", text))


def plain(text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


def fold(s):
    """Türkçe ve İngilizce I/İ/ı/i harflerini eşitler: 'Istanbul', 'İstanbul' ve 'BI' doğru eşleşir."""
    return (s or "").replace("İ", "i").replace("I", "i").replace("ı", "i").lower()


def has(term, text):
    """Terimi tam sözcük olarak arar: 'sql' terimi 'nosql' içinde sayılmaz."""
    return re.search(rf"(?<!\w){re.escape(fold(term))}(?!\w)", fold(text)) is not None


def market(text, skills):
    """Sitedeki "Geliştir +" için ilanın tam metninde geçen yetkinlikler. Eşleme site/gelistir.js ile aynıdır."""
    norm = lambda s: fold(s).replace("â", "a").replace("î", "i")
    find = lambda words, t: re.compile("|".join(rf"(?<!\w){re.escape(norm(w.rstrip('*')))}" + ("" if w.endswith("*") else r"(?!\w)") for w in words)).sub(" ", t)
    t = norm(text)
    return [s["name"] for s in skills if (c := find(s["not"], t) if s.get("not") else t) != find(s["words"], c)]


NEGATED = re.compile(r"(şart|zorunlu|gerekli) değil|gerekmez|gerekmiyor|aranmaz|aranmamaktadır|not (required|necessary)|no [\w ]{0,20}(required|needed)", re.I)
PREFERRED = re.compile(r"tercih|artı|avantaj|preferred|nice to have|a plus|bonus|ideally", re.I)


def asked(words, sentences):
    """Beceri isteniyorsa 1, yalnız tercihse 0.5, istenmiyorsa 0 döndürür."""
    hit = [s for s in sentences if any(has(w, s) for w in words) and not NEGATED.search(s)]
    return 0 if not hit else 0.5 if all(PREFERRED.search(s) for s in hit) else 1


NEW_GRAD = re.compile(r"yeni mezun|deneyimsiz|yetiştirilmek üzere|deneyim (şartı )?(aranma|gerekme|şart değil)|new grad|recent graduate|no (prior )?experience (is )?(required|needed)", re.I)


def experience(job, text):
    years = (job.get("enrichment") or {}).get("experience_years_min")
    if isinstance(years, (int, float)):
        return years
    m = re.search(r"(\d{1,2})\s*(?:-|–|ila|to)\s*\d{1,2}\s*\+?\s*(?:yıl|years?)", text, re.I) or \
        re.search(r"(?:en az|minimum|min\.?|at least)\s*(\d{1,2})\s*(?:\+)?\s*(?:yıl|years?)", text, re.I) or \
        re.search(r"(\d{1,2})\s*\+\s*(?:yıl|years?)", text, re.I)
    return int(m.group(1)) if m else 0 if NEW_GRAD.search(f"{job.get('title', '')} {text}") else None


def reject(job, text, region, profile):
    """Elenecekse nedenini, elenmeyecekse None döndürür."""
    title = job.get("title", "")
    if job.get("closed_at"):
        return "kapanmış"
    if NOISE.search(title):
        return "alan dışı"
    for word in profile["exclude_titles"]:
        if has(word, title):
            return "alan dışı"
    plus = any(has(w, title + " " + text) for w in profile.get("bonus_words", []))  # ör. Farsça isteyen iş, alan dışı da olsa gelsin
    project = plus and job.get("work_mode") == "remote" and "contract" in (job.get("employment_type"), (job.get("enrichment") or {}).get("employment_type"))
    if profile.get("early_only") and not (project or early(job, text)):
        return "tam zamanlı"
    if not plus and profile.get("wanted_titles") and not any(re.search(rf"(?<!\w){re.escape(fold(w))}", fold(title)) for w in profile["wanted_titles"]):
        return "alakasız unvan"
    if any(has(w, title + " " + text) for w in profile.get("exclude_text", [])):
        return "alan dışı"
    if not plus and profile.get("required_text") and not any(re.search(rf"(?<!\w){re.escape(fold(w))}", fold(f"{title} {job.get('company', '')} {text}")) for w in profile["required_text"]):
        return "alakasız sektör"
    years = experience(job, text)
    if years is not None and years >= profile["max_experience_years"]:
        return "deneyim"
    if years is None and any(has(w, title) for w in profile["senior_words"]):
        return "deneyim"
    if region != "tr":
        lang = (job.get("enrichment") or {}).get("posting_language")
        if lang and lang not in profile["languages"]:
            return "dil"
        if NO_VISA.search(text):
            return "ülke şartı"
    if region == "uzak" and "tr" not in (job.get("countries") or []) and "global" not in (job.get("regions") or []):
        return "ülke şartı"
    if region == "vize" and not (VISA.search(text) or RELOCATION.search(text)):
        return "destek metinde yok"
    return None


def monthly_pay(job, text):
    """İlanda yazan aylık TL ücretin üst sınırı. Yazmıyorsa None."""
    if str(job.get("salary_currency") or "").upper() == "TRY" and str(job.get("salary_period") or "month").startswith("month"):
        top = job.get("salary_max") or job.get("salary_min")
        if top and 15_000 <= float(top) <= 1_000_000:
            return int(float(top))
    found = []
    for m in re.finditer(r"(?<![\d.,])(\d{2,3})[. ]?(\d{3})(?:,\d{2})?\s*(?:₺|TL\b|TRY\b)", text):
        if re.search(r"maaş|ücret|salary|net\b", text[max(0, m.start() - 60):m.end() + 20], re.I):
            found.append(int(m[1] + m[2]))
    found = [x for x in found if 15_000 <= x <= 1_000_000]
    return max(found, default=None)


def score(job, text, region, profile):
    """Her parçanın puanını, uyan ve eksik maddeleri açıklamasıyla döndürür."""
    fits, gaps, parts = [], [], {}

    clean = fold(text)
    for d in profile.get("not_degrees", []):  # "moleküler biyoloji" içindeki "biyoloji" tam eşleşme sayılmasın
        clean = clean.replace(fold(d), " ")
    if any(has(d, clean) for d in profile["degrees"]):
        parts["bolum"] = 25
        fits.append("Bölümün ilanda açıkça yazıyor")
    elif any(has(d, text) for d in profile["related_degrees"]):
        parts["bolum"] = 17
        fits.append("Yakın bölümleri kabul ediyor")
    else:
        parts["bolum"] = 14

    sentences = [job.get("title", "")] + re.split(r"(?<=[.;!?•·])\s+|\n+", text)
    weight = {name: asked(words, sentences) for name, words in profile["skill_words"].items()}
    asks = [name for name, w in weight.items() if w]
    own = [a for a in asks if a in profile["skills"]]
    missing = [a + (" (tercih)" if weight[a] < 1 else "") for a in asks if a not in profile["skills"]]
    parts["beceri"] = round(8 + 22 * sum(weight[a] for a in own) / sum(weight[a] for a in asks)) if asks else 12
    if own:
        fits.append("Sende olan beceriler: " + ", ".join(own))
    if missing:
        gaps.append("Sende görünmeyenler: " + ", ".join(missing))

    years = experience(job, text)
    parts["deneyim"] = 17 if years is None else {0: 25, 1: 21, 2: 14, 3: 8}.get(int(years), 0)
    if years and years >= 2:
        gaps.append(f"En az {years:g} yıl deneyim istiyor")

    pay, goal = monthly_pay(job, text), profile.get("min_salary")
    if pay and goal and profile.get("early_only"):  # hedef tam zamanlı iş içindir, stajla karşılaştırılmaz
        fits.append(f"İlanda yazan ücret {pay:,} TL".replace(",", "."))
    elif pay and goal:
        money = f"{pay:,}".replace(",", ".")
        (fits if pay >= goal else gaps).append(f"İlanda yazan ücret {money} TL" + ("" if pay >= goal else ", hedefinin altında"))
    if profile.get("student"):
        if profile.get("early_only") or EARLY.search(f"{job.get('title', '')} {text}"):
            parts["deneyim"] = max(parts["deneyim"], 21) if years is None else parts["deneyim"]
        else:
            parts["deneyim"] = min(parts["deneyim"], 8)
            gaps.append(f"Mezuniyet şartı olabilir, sen {profile.get('graduates', 'sonra')} mezun oluyorsun")

    place = " ".join([job.get("location") or "", *(job.get("cities") or [])])
    remote = job.get("work_mode") == "remote" or job.get("remote")
    parts["sehir"] = 10 if remote or any(has(c, place) for c in profile["cities"]) else 5 if region == "vize" else 3

    if re.search(r"\bC1\b|\bC2\b|fluent|native|ileri (düzeyde |seviye )?ingilizce|çok iyi (derecede )?ingilizce", text, re.I):
        parts["dil"] = 4
        gaps.append("İleri düzey İngilizce istiyor")
    elif profile.get("weak_interview") and (job.get("enrichment") or {}).get("posting_language") == "en":
        parts["dil"] = 6
        gaps.append("İlan İngilizce, mülakat da İngilizce olabilir")
    else:
        parts["dil"] = 8

    block = ""
    if not profile["military_done"] and MILITARY.search(text):
        block = "İlan askerlik yükümlülüğü bulunmayan aday istiyor olabilir. Metni kontrol et."
    elif ENGINEER_ONLY.search(text):
        block = "Mühendislik diploması şart olabilir. Metni kontrol et."
    elif parts["bolum"] == 14 and re.search(r"eczacılık (fakülte|bölüm)", text, re.I):
        block = "Eczacılık öğrencisi veya mezunu arıyor. Senin bölümünü kabul ediyorlar mı, başvurmadan önce sor."
    elif not profile.get("student") and student_only(job.get("title", ""), text):
        block = "Halen öğrenci olan aday arıyor, sen mezunsun."
    return {"parts": parts, "fits": fits, "gaps": gaps, "asks": asks, "block": block, "years": years}


def verdict(job, signs):
    """Yurt dışı ilanı için kısa karar. Resmî başvuru sistemi en güçlü işarettir, kesin kanıt değildir."""
    if signs:
        return "Riskli olabilir. " + "; ".join(signs) + "."
    if job.get("source_type") in ("ats", "company"):
        return f"İyi işaret: ilan şirketin kendi başvuru sisteminden geliyor ({job.get('source')}). Yine de şirketi kendin ara."
    return "Kontrol et: ilan bir toplayıcı siteden geliyor. Şirketin kendi kariyer sayfasında da durduğunu doğrula."


def risk(job, text):
    """Sahte veya hayalet ilan işaretleri. Boş liste ilanın gerçek olduğunu kanıtlamaz."""
    signs = [name for name, rx in RED_FLAGS.items() if rx.search(text)]
    real = job.get("reality") or {}
    if real.get("fake_freshness"):
        signs.append("Eski ilan yeni gibi gösterilmiş olabilir")
    if (real.get("repost_count") or 0) >= 4:
        signs.append(f"{real['repost_count']} kez yeniden yayımlanmış")
    if job.get("source") == "telegram":
        signs.append("Yalnız Telegram kaynağından geliyor")
    return signs
