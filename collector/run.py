"""İlanları toplar, eler, puanlar ve site/data/panel.enc.json dosyasına şifreli yazar.

Kullanım:
  PANEL_PASSWORD=... python -m collector.run --profile config/profile.json
"""
import argparse
import datetime as dt
import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from . import ai, crypto, rules, seal, sources as extra

API = "https://freehire.me/api/v1/jobs/search"
ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
KEEP_DAYS = 45
SKILLS = json.loads((ROOT / "site" / "beceri.json").read_text("utf-8"))["skills"]
AI_KEYS = ("ai", "by", "asks", "check", "letterBy", "parts", "why", "fits", "gaps", "block", "letter", "bullets", "talk")


def fetch(params, tries=4):
    url = API + "?" + urllib.parse.urlencode(params)
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "is-arama-paneli (kisisel kullanim)", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or n == tries - 1:
                raise
            time.sleep(float(e.headers.get("Retry-After") or 2 ** n * 3))
        except (urllib.error.URLError, TimeoutError):
            if n == tries - 1:
                raise
            time.sleep(2 ** n * 3)


def collect(searches, get=fetch, pause=0.6):
    """(bölge, ilan) listesini ve kaynak kaydını döndürür. Bir arama hata verirse diğerleri sürer."""
    found, failed, unread = {}, [], {}
    for s in searches:
        for q in s["queries"]:
            for page in range(s.get("pages", 1)):
                params = {"q": q, "sort": "posted_at", "order": "desc", "limit": 50, "offset": page * 50, **s["params"]}
                try:
                    res = get(params)
                except Exception as e:
                    failed.append(f"{q}: {type(e).__name__}")
                    break
                for job in res.get("data") or []:
                    if job.get("public_slug"):
                        found.setdefault(job["public_slug"], (s["region"], job))
                total = (res.get("meta") or {}).get("total", 0)
                time.sleep(pause)
                if total <= (page + 1) * 50:
                    break
            else:
                unread[s["region"]] = unread.get(s["region"], 0) + max(0, total - s.get("pages", 1) * 50)
    return found, failed, unread


def convert(slug, region, job, profile, today):
    text = rules.plain(job.get("description"))
    why = rules.reject(job, text, region, profile)
    if why:
        return None, why
    s = rules.score(job, text, region, profile)
    signs = rules.risk(job, text)
    if region == "vize":
        s["fits"].append("Metinde vize desteği geçiyor" if rules.VISA.search(text) else "Yalnız taşınma desteği geçiyor, vize sözü yok")
    y = s.pop("years")
    return {
        **s, "id": slug, "title": job.get("title", ""), "company": job.get("company", ""),
        "city": job.get("location") or ", ".join(job.get("cities") or []),
        "mode": {"remote": "uzaktan", "hybrid": "hibrit", "onsite": "ofis"}.get(job.get("work_mode"), ""),
        "exp": "Belirtilmemiş" if y is None else "Yeni mezuna açık" if y == 0 else f"En az {y:g} yıl",
        "why": (s["fits"] or s["gaps"] or [""])[0], "url": job.get("url") if job.get("url", "").startswith("https://") else f"https://freehire.me/jobs/{slug}",
        "posted": (job.get("posted_at") or "")[:10], "deadline": job.get("deadline") or extra.deadline(text), "source": job.get("source", ""), "region": region,
        "trust": rules.verdict(job, signs) if signs or region != "tr" else "",
        "risky": bool(signs), "text": text[:3000], "wants": rules.market(f"{job.get('title', '')} . {text}", SKILLS), "firstSeen": today, "lastSeen": today,
    }, None


def same(j):
    """Aynı ilanın farklı sitelerdeki kopyalarını yakalayan anahtar."""
    clean = lambda x: re.sub(r"\W+", " ", rules.fold(x)).strip()
    return clean(j["title"]), re.sub(r"\b(a ş|aş|ltd|şti|san|tic|ve|inc|gmbh|llc)\b", "", clean(j["company"])).split()[:2], j["region"]


def dedupe(jobs):
    """Kopyalardan en dolu olanı tutar. Şirketi gizli ilanlar birleştirilmez."""
    out, keys = [], {}
    for j in sorted(jobs, key=lambda x: -len(x["text"])):
        k = repr(same(j))
        if j["company"] and "gizli" not in rules.fold(j["company"]) and "confidential" not in rules.fold(j["company"]):
            if k in keys:
                continue
            keys[k] = 1
        out.append(j)
    return out


def merge(old, new, today):
    """Eski ilanların ilk görülme tarihini korur, uzun süredir görünmeyenleri atar."""
    limit = (dt.date.fromisoformat(today) - dt.timedelta(days=KEEP_DAYS)).isoformat()
    jobs = {j["id"]: j for j in old if j["lastSeen"] >= limit}
    fresh = 0
    for j in new:
        prev = jobs.get(j["id"])
        fresh += prev is None
        jobs[j["id"]] = {**j, "firstSeen": prev["firstSeen"], **{k: prev[k] for k in AI_KEYS if prev.get("ai") and k in prev}} if prev else j
    return list(jobs.values()), fresh


def stop(msg):
    """Hatayı GitHub'da görünür kılar. Mesaja parola veya profil içeriği yazılmaz."""
    print(f"::error title=Tarama durdu::{msg}")
    sys.exit(1)


def load_profile(path):
    raw = os.environ.get("PROFILE_JSON", "").strip() or pathlib.Path(path).read_text("utf-8")
    base = json.loads((ROOT / "config" / "profile.example.json").read_text("utf-8"))
    try:
        mine = json.loads(raw.lstrip("\ufeff").replace("\u00a0", " "))
    except ValueError as e:
        stop(f"PROFILE_JSON okunamadı (satır {e.lineno}, sütun {e.colno}). Dosyanın tamamını yeniden yapıştır; {{ ile başlayıp }} ile bitmeli.")
    if not isinstance(mine, dict):
        stop("PROFILE_JSON bir { } nesnesi olmalı.")
    return {**base, **mine}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default=str(ROOT / "config" / "profile.json"))
    ap.add_argument("--searches", default=str(ROOT / "config" / "searches.json"))
    ap.add_argument("--out", default="panel.enc.json")
    ap.add_argument("--suffix", default="", help="hata mesajlarında secret adının eki, ör. _2")
    ap.add_argument("--share", type=float, default=0.6, help="yapay zekâ payı")
    ap.add_argument("--only", default="", help="yalnız bu liste kaynakları")
    ap.add_argument("--no-details", action="store_true", help="kamu görevinin kayıtlarını ekleme")
    a = ap.parse_args()
    OUT = DATA / a.out
    password = os.environ.get("PANEL_PASSWORD", "")
    weak = len(password) < 12  # kaynaklar yine denenir, sonuç yazılmaz
    WEAK_MSG = (f"PANEL_PASSWORD{a.suffix} en az 12 karakter olmalı. GitHub'da bu değeri daha uzun bir parolayla güncelle.")
    profile = load_profile(a.profile)
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=3)))
    today = now.date().isoformat()
    profile = rules.phase(profile, today)
    try:
        old = crypto.decrypt(json.loads(OUT.read_text("utf-8")), password) if OUT.exists() and not weak else {"jobs": [], "runs": []}
    except Exception:
        print("::warning title=Yeni parola::Eski veri bu parolayla açılamadı, ilanlar yeni parolayla baştan toplanıyor.")
        old = {"jobs": [], "runs": []}
    known = {j["url"] for j in old["jobs"]}

    found, failed, unread = collect([s for s in json.loads(pathlib.Path(a.searches).read_text("utf-8")) if not (s.get("when") == "after" and profile.get("early_only"))])
    kept, dropped, sources, status = [], {}, {}, []
    if failed:
        status.append({"name": "freehire", "status": "Kısmen okundu" if found else "Açılmadı", "note": f"{len(failed)} arama başarısız ({failed[0].split(': ')[1]})"})
    conf = json.loads((ROOT / "config" / "sources.json").read_text("utf-8"))
    for src in [s for s in conf["listed"] if not a.only or s["name"] in a.only.split(",")]:
        try:
            more, seen, info = extra.listed(src, profile.get("list_words", conf["wanted"]), known)
            found.update(more)
            status.append({"name": src["name"], "status": "Okundu", "note": f"{seen} ilan listelendi, {len(more)} yeni ilanın ayrıntısı okundu" + (f"; {info}" if info else "")})
        except Exception as e:
            status.append({"name": src["name"], "status": "Açılmadı", "note": f"{type(e).__name__} {getattr(e, 'code', '')}".strip() if not isinstance(e, ValueError) else str(e)[:80]})
    public, feed_ok = [], False
    try:
        public, seen = extra.public_feed(conf["public"], profile, today)
        feed_ok = True
        status.append({"name": conf["public"]["name"], "status": "Okundu", "fit": len(public), "note": f"{seen} kamu ilanı tarandı"})
    except Exception as e:
        status.append({"name": conf["public"]["name"], "status": "Açılmadı", "note": f"{type(e).__name__} {getattr(e, 'code', '')}".strip()})
    try:
        if a.no_details:
            raise LookupError
        details = json.loads((ROOT / "config" / "kamu.json").read_text("utf-8"))
        public = extra.public_details(details, public, today, profile)
        status.append({"name": "Kamu görevi", "status": "Okundu", "fit": sum(bool(j.get("terms")) for j in public), "note": f"{sum(bool(j.get('terms')) for j in public)} ilanın şartları eklendi, son kayıt {str(details.get('at', ''))[:16]}"})
    except LookupError:
        pass
    except (OSError, ValueError, AttributeError, TypeError) as e:
        status.append({"name": "Kamu görevi", "status": "Açılmadı", "note": type(e).__name__})
    for x in status:
        print(f"::notice title={x['name']}::{x['status']}. {x['note']}")
    if not found and not public:
        stop("Hiçbir kaynaktan ilan okunamadı, eski veri korunuyor.")
    for slug, (region, job) in found.items():
        item, why = convert(slug, region, job, profile, today)
        src = sources.setdefault(job.get("source") or "bilinmiyor", {"seen": 0, "fit": 0})
        src["seen"] += 1
        if item:
            src["fit"] += 1
            kept.append(item)
        else:
            dropped[why] = dropped.get(why, 0) + 1
    kept = dedupe(kept)
    jobs, fresh = merge(old["jobs"], kept + public, today)
    jobs = [j for j in jobs if j.get("noscore") or not rules.NOISE.search(j["title"])]
    for j in jobs:
        if feed_ok and j["region"] == "kamu":  # akıştan düşen ilanın başvurusu bitmiştir
            j["gone"] = j["lastSeen"] != today
        ai.settle(j, profile)
    if not a.suffix and not weak:  # Claude görevinin seçtikleri birinci profile aittir
        try:
            chosen, bad = seal.arrivals(password, today)
            if chosen or bad:
                fresh += seal.blend(jobs, chosen, ai.VERSION)
                status.append({"name": "Claude görevi", "status": "Kısmen okundu" if bad else "Okundu", "fit": len(chosen), "note": f"{len(chosen)} ilan Claude'un puanı ve notlarıyla eklendi" + (f", {bad} dosya açılamadı" if bad else "")})
        except Exception as e:
            status.append({"name": "Claude görevi", "status": "Açılmadı", "note": type(e).__name__})
        if status[-1]["name"] == "Claude görevi":
            print(f"::notice title=Claude görevi::{status[-1]['status']}. {status[-1]['note']}")
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key and not weak:
        line = ai.improve(jobs, profile, key, limit=round(160 * a.share), letters=round(15 * a.share))
        status.append(line)
        print(f"::notice title={line['name']}::{line['status']}. {line['note']}")
    before = {j["id"] for j in old["jobs"]}
    top = [s for s in (min(sum(j["parts"].values()), 45) if j["block"] else sum(j["parts"].values()) for j in jobs if j["id"] not in before and not j.get("noscore")) if s >= 70]
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"strong={len(top)}\nbest={max(top, default=0)}\n")
    note = f"{len(found)} ilan okundu, {len(kept)} uygun, {fresh} yeni. Elenen: " + (", ".join(f"{k} {v}" for k, v in sorted(dropped.items())) or "yok") + "."
    unread = {k: v for k, v in unread.items() if v}
    if unread:
        note += " Okunmadan kalan: " + ", ".join(f"{k} {v}" for k, v in unread.items()) + "."
    if failed:
        note += f" {len(failed)} arama başarısız."
    run = {"id": now.strftime("%Y-%m-%d-%H%M"), "at": now.strftime("%Y-%m-%dT%H:%M"), "note": note,
           "sources": [{"name": k, "status": "Okundu", "fit": v["fit"], "note": f"{v['seen']} ilan tarandı"} for k, v in sorted(sources.items(), key=lambda x: -x[1]["fit"])] + status}
    print(f"::notice title=Tarama bitti::{note}")
    if weak:
        stop(WEAK_MSG)
    data = {"profile": {"skills": profile["skills"], "text": profile["summary"], "name": profile.get("name", ""), "kamu": profile.get("public_first", "bilişim alımları")}, "jobs": jobs, "runs": ([run] + old["runs"])[:20]}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(crypto.encrypt(data, password)), "utf-8")


if __name__ == "__main__":
    main()
