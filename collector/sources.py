"""freehire dışındaki kaynaklar. Her kaynak kendi hatasını yutmaz, run.py'ye bildirir."""
import datetime as dt
import email.utils
import html
import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from . import rules

UA = "is-arama-paneli/1.0 (kisisel kullanim; +https://github.com/ysfmre/WorkResearcher)"
MONTHS = {m: i for i, m in enumerate("ocak şubat mart nisan mayıs haziran temmuz ağustos eylül ekim kasım aralık".split(), 1)}


def get_text(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "tr"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read(6_000_000).decode("utf-8", "replace")


def json_ld(page):
    """Sayfadaki schema.org JobPosting kaydını döndürür."""
    for raw in re.findall(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", page, re.S | re.I):
        try:
            data = json.loads(raw.strip(), strict=False)
        except ValueError:
            continue
        stack = [data]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack += x
            elif isinstance(x, dict):
                if "JobPosting" in str(x.get("@type")):
                    return x
                stack += x.get("@graph") or []
    return None


def deadline(text):
    """Metindeki son başvuru tarihini YYYY-AA-GG olarak okur, bulamazsa boş döner."""
    m = re.search(r"(?:son başvuru|başvuru(?:lar)?(?:ın)? (?:son|bitiş)|application deadline|apply by)[^\d]{0,40}(\d{1,2})[./ ](\d{1,2}|[A-Za-zçğıöşüÇĞİÖŞÜ]+)[./ ](\d{4})", text or "", re.I)
    if not m:
        return ""
    month = int(m[2]) if m[2].isdigit() else next((n for k, n in MONTHS.items() if rules.fold(k) == rules.fold(m[2])), 0)
    try:
        return dt.date(int(m[3]), month, int(m[1])).isoformat()
    except ValueError:
        return ""


def from_ld(ld, url, name):
    org, loc = ld.get("hiringOrganization") or {}, ld.get("jobLocation") or {}
    loc = loc[0] if isinstance(loc, list) and loc else loc
    addr = (loc.get("address") if isinstance(loc, dict) else None) or {}
    city = addr if isinstance(addr, str) else ", ".join(str(addr[k]) for k in ("addressLocality", "addressRegion") if isinstance(addr.get(k), str) and addr[k])
    iso = lambda v: v[:10] if re.match(r"\d{4}-\d\d-\d\d", str(v or "")) else ""
    remote = "TELECOMMUTE" in str(ld.get("jobLocationType"))
    return {"title": html.unescape(ld.get("title") or ""), "company": html.unescape(org.get("name") or "") if isinstance(org, dict) else str(org),
            "location": city, "description": html.unescape(ld.get("description") or ""), "posted_at": iso(ld.get("datePosted")), "deadline": iso(ld.get("validThrough")),
            "work_mode": "remote" if remote else "", "countries": ["tr"], "source": name, "url": url, "enrichment": {}}


def from_page(page, url, name):
    """schema.org kaydı olmayan sayfada başlığı ve görünen metni kullanır."""
    h = re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S | re.I)
    og = re.search(r'property="og:title"\s+content="([^"]+)"', page)
    title = rules.plain(h[1]) if h else html.unescape(og[1]) if og else ""
    body = rules.plain(re.sub(r"<(script|style|noscript|header|footer|nav)\b.*?</\1>", " ", page, flags=re.S | re.I))
    if not title or len(body) < 20:
        return None
    return {"title": title[:140], "company": "", "location": "", "description": body[:12000], "posted_at": "", "work_mode": "", "countries": ["tr"], "source": name, "url": url, "enrichment": {}}


def listed(src, wanted, known, get=get_text, pause=1.0):
    """Liste sayfalarındaki ilanlardan başlığı uygun olanların ayrıntısını okur."""
    links, seen, notes = {}, 0, []
    for n in range(src["pages"]):
        page = get(src["list"].format(n=n + src.get("first", 0)))
        new = 0
        for href in re.findall(src["link"], page):
            url = urllib.parse.urljoin(src["list"], html.unescape(href))
            if url not in links:
                links[url] = 1
                new += 1
        time.sleep(pause)
        if not new:
            break
    out, bare = {}, 0
    for url in links:
        seen += 1
        slug = rules.fold(urllib.parse.unquote(url)).replace("-", " ")
        if url in known or not any(rules.fold(w) in slug for w in wanted):
            continue
        if len(out) >= src.get("max_details", 40):
            notes.append("ayrıntı sınırına ulaşıldı")
            break
        try:
            page = get(url)
            ld = json_ld(page)
            raw = from_ld(ld, url, src["name"]) if ld else from_page(page, url, src["name"])
        except OSError:
            raw = None
        time.sleep(pause)
        if raw:
            out[src["name"].lower() + "-" + re.sub(r"\W+", "-", url.rstrip("/").split("/")[-1])] = ("tr", raw)
        else:
            bare += 1
    if bare:
        notes.append(f"{bare} ilanın ayrıntısı okunamadı")
    if not links:
        raise ValueError("listede ilan bağlantısı bulunamadı")
    return out, seen, "; ".join(notes)


KINDS = [  # (unvanda aranan, etiket, öncelik)
    (re.compile(r"bilişim|bilgi işlem|bilgisayar|yazılım|veri |programcı|çözümleyici", re.I), "Bilişim", 3),
    (re.compile(r"(uzman|müfettiş|denetçi|denetmen|kontrolör)\w* yardımcı|stajyer.{0,30}(kontrolör|denetçi)|kalkınma ajansı", re.I), "Kariyer mesleği", 2),
]


def kind(title):
    """Kamu ilanını türüne göre etiketler: bilişim önce, kariyer meslekleri sonra, kalanı genel alım."""
    return next(((name, rank) for rx, name, rank in KINDS if rx.search(title)), ("Genel alım", 1))


def public_feed(src, profile, today, get=get_text):
    """Kariyer Kapısı RSS akışı. Şartlar akışta olmadığı için puan verilmez."""
    out, seen = [], 0
    limit = (dt.date.fromisoformat(today) - dt.timedelta(days=14)).isoformat()
    for it in ET.fromstring(get(src["feed"]).lstrip("\ufeff \r\n").encode()).iter("item"):
        seen += 1
        t = lambda k: (it.findtext(k) or "").strip()
        when = email.utils.parsedate_tz(t("pubDate"))
        date = dt.date(*when[:3]).isoformat() if when else today
        title, link = html.unescape(t("title")), t("link")
        blob = title + " " + rules.plain(t("description"))
        if date < limit or not link.startswith("https://") or any(rules.has(w, title) for w in profile.get("public_exclude", src["exclude"])):
            continue
        name, rank = kind(title)
        out.append({"kind": name, "rank": rank, "starts": date if date > today else "", "id": "kamu-" + re.sub(r"\W+", "-", link.split("//")[1])[-60:], "title": title, "company": "Kamu", "city": "", "mode": "", "exp": "", "parts": {}, "noscore": True,
                    "why": {3: "Bilişim alımı, bölüm şartında YBS geçiyor mu bak.", 2: "Dört yıllık mezunlara açık kariyer sınavı olabilir, bölüm listesini kontrol et."}.get(rank, "Birden çok kadro içerebilir. Bölümüne açık kadro var mı ilandan bak."), "fits": [], "gaps": [], "asks": [], "block": "", "url": link, "posted": date, "deadline": deadline(blob),
                    "source": src["name"], "region": "kamu", "trust": "", "risky": False, "text": blob[:1500], "firstSeen": today, "lastSeen": today})
    return out, seen
