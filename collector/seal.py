"""Claude görevinin bulduğu ilanları siteye şifreli taşır.

Görev yalnız açık anahtarı bilir: kapatabilir, açamaz. Gizli anahtar panel parolasıyla şifrelidir, taramada açılır.
  python -m collector.seal bulunanlar.json   ilanları denetler, kapatıp config/gelen/ altına yazar
  python -m collector.seal --anahtar         anahtar çiftini üretir (GitHub Actions çalıştırır)
"""
import base64
import datetime as dt
import hashlib
import json
import os
import pathlib
import re
import sys

from cryptography.hazmat.primitives import hashes, serialization as ser
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from . import crypto, rules

ROOT = pathlib.Path(__file__).resolve().parent.parent
BOX, INBOX, DAYS = ROOT / "site" / "data" / "kutu.enc.json", ROOT / "config" / "gelen", 14
OAEP = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)
b64, un64 = lambda x: base64.b64encode(x).decode(), base64.b64decode


def new_box(password):
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    pem = key.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption()).decode()
    pub = key.public_key().public_bytes(ser.Encoding.PEM, ser.PublicFormat.SubjectPublicKeyInfo).decode()
    return {"public": pub, "private": crypto.encrypt(pem, password)}


def private_key(box, password):
    return ser.load_pem_private_key(crypto.decrypt(box["private"], password).encode(), None)


def close(data, public_pem):
    key, iv = AESGCM.generate_key(256), os.urandom(12)
    body = AESGCM(key).encrypt(iv, json.dumps(data, ensure_ascii=False).encode(), None)
    return {"v": 1, "key": b64(ser.load_pem_public_key(public_pem.encode()).encrypt(key, OAEP)), "iv": b64(iv), "body": b64(body)}


def open_(sealed, key):
    return json.loads(AESGCM(key.decrypt(un64(sealed["key"]), OAEP)).decrypt(un64(sealed["iv"]), un64(sealed["body"]), None))


def tidy(x, today):
    """Görevin kaydını site biçimine çevirir. Eksik veya bozuk kayıtta None döner."""
    v = lambda k, n: str(x.get(k) or "").strip()[:n]
    many = lambda k: [str(i).strip()[:200] for i in x.get(k) or [] if str(i).strip()][:8] if isinstance(x.get(k), list) else []
    day = lambda k: v(k, 10) if re.fullmatch(r"\d{4}-\d\d-\d\d", v(k, 10)) else ""
    url, parts = v("url", 500), x.get("parts")
    if not v("title", 200) or not url.startswith("https://") or not isinstance(parts, dict):
        return None
    try:
        parts = {k: max(0, min(m, round(float(parts.get(k, 0))))) for k, m in rules.MAX.items()}
    except (TypeError, ValueError):
        return None
    m = re.match(r"https://freehire\.me/jobs/([\w-]+)", url)
    region = v("region", 5) if v("region", 5) in ("tr", "uzak", "vize") else "tr"
    return {"id": m[1] if m else "claude-" + hashlib.sha256(url.encode()).hexdigest()[:16], "title": v("title", 200), "company": v("company", 120), "city": v("city", 120), "mode": v("mode", 20), "exp": v("exp", 80),
            "parts": parts, "why": v("why", 300), "asks": many("asks"), "fits": many("fits"), "gaps": many("gaps"), "block": v("block", 300), "check": v("check", 300), "url": url, "posted": day("posted"), "deadline": day("deadline"),
            "source": v("source", 60), "region": region, "trust": v("trust", 300), "risky": False, "text": "", "letter": v("letter", 3000), "bullets": many("bullets"), "talk": v("talk", 600), "by": "claude", "firstSeen": day("firstSeen") or today, "lastSeen": today}


KEEP = ("parts", "why", "asks", "fits", "gaps", "block", "check", "deadline", "letter", "bullets", "talk", "trust")


def arrivals(password, today, box=BOX, inbox=INBOX):
    """Gelen kutularını açar. (ilanlar, açılamayan dosya sayısı) döndürür."""
    out, bad, files = {}, 0, sorted(inbox.glob("*.json")) if inbox.exists() else []
    if not files:
        return [], 0
    key = private_key(json.loads(box.read_text("utf-8")), password)
    for f in files:
        try:
            for x in open_(json.loads(f.read_text("utf-8")), key)["items"]:
                j = tidy(x, today)
                if j:
                    out[j["id"]] = j
        except Exception:
            bad += 1
    return list(out.values()), bad


def blend(jobs, extra, version):
    """Aynı ilan taramada da varsa Claude'un değerlendirmesi üstte kalır, yoksa ilan eklenir."""
    site = {j["id"]: j for j in jobs}
    urls = {j["url"].split("?")[0]: j for j in jobs}
    same = lambda j: (rules.fold(j["title"]), rules.fold(j.get("company", ""))[:12])
    names = {same(j): j for j in jobs if j.get("company")}
    fresh = 0
    for x in extra:
        old = site.get(x["id"]) or urls.get(x["url"].split("?")[0]) or names.get(same(x))
        if old:
            old.update({k: x[k] for k in KEEP if x[k] or k in ("parts", "block")}, by="claude", ai=version)
        else:
            jobs.append({**x, "ai": version})
            fresh += 1
    return fresh


def main(argv):
    if argv[:1] == ["--anahtar"]:
        password = os.environ.get("PANEL_PASSWORD", "")
        try:
            private_key(json.loads(BOX.read_text("utf-8")), password)
            print("Anahtar geçerli")
        except Exception:
            BOX.write_text(json.dumps(new_box(password)), "utf-8")
            print("Anahtar üretildi")
        return
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=3)))
    items = json.loads(pathlib.Path(argv[0]).read_text("utf-8"))
    items = items["items"] if isinstance(items, dict) else items
    good = [x for x in items if tidy(x, now.date().isoformat())]
    INBOX.mkdir(exist_ok=True)
    for f in INBOX.glob("*.json"):
        if f.stem[:10] < (now.date() - dt.timedelta(days=DAYS)).isoformat():
            f.unlink()
    out = INBOX / f"{now:%Y-%m-%d-%H%M}.json"
    out.write_text(json.dumps(close({"items": good}, json.loads(BOX.read_text("utf-8"))["public"])), "utf-8")
    print(f"{len(good)} ilan şifrelendi, {len(items) - len(good)} bozuk kayıt atlandı: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main(sys.argv[1:])
