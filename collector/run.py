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

from . import crypto, rules

API = "https://freehire.me/api/v1/jobs/search"
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "data" / "panel.enc.json"
KEEP_DAYS = 45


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
    found, failed, unread = {}, [], 0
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
                unread += max(0, total - s.get("pages", 1) * 50)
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
        "why": (s["fits"] or s["gaps"] or [""])[0], "url": f"https://freehire.me/jobs/{slug}",
        "posted": (job.get("posted_at") or "")[:10], "deadline": "", "source": job.get("source", ""), "region": region,
        "trust": "; ".join(signs) or ("Otomatik işaret bulunmadı. Şirketi ve ilanı kendi sitesinden doğrula." if region != "tr" else ""),
        "risky": bool(signs), "text": text[:3000], "firstSeen": today, "lastSeen": today,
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
        jobs[j["id"]] = {**j, "firstSeen": prev["firstSeen"]} if prev else j
    return list(jobs.values()), fresh


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default=str(ROOT / "config" / "profile.json"))
    ap.add_argument("--searches", default=str(ROOT / "config" / "searches.json"))
    a = ap.parse_args()
    password = os.environ.get("PANEL_PASSWORD", "")
    if len(password) < 12:
        sys.exit("PANEL_PASSWORD ortam değişkeni en az 12 karakter olmalı.")
    profile = json.loads(os.environ.get("PROFILE_JSON") or pathlib.Path(a.profile).read_text("utf-8"))
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=3)))
    today = now.date().isoformat()
    old = crypto.decrypt(json.loads(OUT.read_text("utf-8")), password) if OUT.exists() else {"jobs": [], "runs": []}

    found, failed, unread = collect(json.loads(pathlib.Path(a.searches).read_text("utf-8")))
    if not found:
        sys.exit("Hiç ilan okunamadı, eski veri korunuyor. " + "; ".join(failed[:5]))
    kept, dropped, sources = [], {}, {}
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
    jobs, fresh = merge(old["jobs"], kept, today)
    note = f"{len(found)} ilan okundu, {len(kept)} uygun, {fresh} yeni. Elenen: " + (", ".join(f"{k} {v}" for k, v in sorted(dropped.items())) or "yok") + "."
    if unread:
        note += f" {unread} sonuç okunmadan kaldı."
    if failed:
        note += f" {len(failed)} arama başarısız."
    run = {"id": now.strftime("%Y-%m-%d-%H%M"), "at": now.strftime("%Y-%m-%dT%H:%M"), "note": note,
           "sources": [{"name": k, "status": "Okundu", "fit": v["fit"], "note": f"{v['seen']} ilan tarandı"} for k, v in sorted(sources.items(), key=lambda x: -x[1]["fit"])]}
    data = {"profile": {"skills": profile["skills"], "text": profile["summary"]}, "jobs": jobs, "runs": ([run] + old["runs"])[:20]}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(crypto.encrypt(data, password)), "utf-8")
    print(note)


if __name__ == "__main__":
    main()
