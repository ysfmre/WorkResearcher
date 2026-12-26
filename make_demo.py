"""Kurgu ilanlardan site/data/demo.json üretir. Gerçek veri içermez."""
import json
import pathlib

from collector import run

ROOT = pathlib.Path(__file__).parent
P = json.loads((ROOT / "config" / "profile.example.json").read_text("utf-8"))
S = [
    ("tr", "Junior Veri Analisti", "Örnek Perakende", "İstanbul", "hybrid", 0, "Yönetim bilişim sistemleri mezunu. SQL, Python, Power BI ve Excel."),
    ("tr", "İş Analisti Uzman Yardımcısı", "Kurgu Sigorta", "Ankara", "onsite", 1, "YBS veya işletme. SQL, Jira. ERP bilgisi tercih sebebi."),
    ("tr", "ERP Danışmanı", "Deneme Yazılım", "Bursa", "hybrid", 2, "YBS mezunu. SAP ve ERP, SQL."),
    ("tr", "Raporlama Uzmanı", "Taslak Lojistik", "Kocaeli", "onsite", 2, "Excel, Tableau, veri ambarı. Askerliğini tamamlamış."),
    ("tr", "Veri Mühendisi", "Model Banka", "İstanbul", "hybrid", 3, "Bilgisayar mühendisliği. Python, SQL, AWS, veri ambarı."),
    ("uzak", "Automation Analyst", "Sample Labs", "Worldwide", "remote", 1, "Remote worldwide. n8n, Python, SQL. Related field."),
    ("uzak", "Data Analyst", "Placeholder Inc", "Worldwide", "remote", None, "SQL and Tableau. Contact us on Telegram for the interview."),
    ("vize", "Junior BI Analyst", "Beispiel GmbH", "Berlin, Germany", "hybrid", 1, "Power BI, SQL, Azure. We offer visa sponsorship and relocation support."),
]
jobs = []
for i, (region, title, company, city, mode, years, text) in enumerate(S):
    raw = {"title": title, "company": company, "location": city, "work_mode": mode, "description": text, "source": "örnek", "posted_at": "2026-12-26",
           "countries": ["tr"] if region == "tr" else ["de"], "regions": ["global"] if region == "uzak" else [], "enrichment": {} if years is None else {"experience_years_min": years}}
    j, why = run.convert(f"demo-{i}", region, raw, P, "2026-12-27")
    assert j, (title, why)
    jobs.append({**j, "url": ""})
data = {"profile": {"skills": P["skills"], "text": P["summary"]}, "jobs": jobs,
        "runs": [{"id": "demo", "at": "2026-12-27T08:10", "note": "Kurgu tarama kaydı.", "sources": [{"name": "Örnek kaynak", "status": "Okundu", "fit": len(jobs), "note": "Kurgu veri"}]}]}
(ROOT / "site" / "data" / "demo.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")
print([(j["title"], sum(j["parts"].values())) for j in jobs])
