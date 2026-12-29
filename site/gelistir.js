"use strict";
/* "Geliştir +" hesabı: ilan metinlerinden yetkinlik sayar. Sayfaya dokunmaz, tests/gelistir.test.js ile denenir.
   Sözlük beceri.json: sonu * olan sözcük ek alabilir ("raporla*" raporlama, raporlamayı), diğerleri tam eşleşir. */
const Gelistir = {
  MIN: 10, /* bir yetkinliğin veya alanın gösterilmesi için gereken ilan sayısı */
  DAYS: 30,
  fold: s => String(s ?? "").replace(/[İIı]/g, "i").toLowerCase().replace(/â/g, "a").replace(/î/g, "i"),
  rx(words) {
    const one = w => { const p = w.endsWith("*"), t = this.fold(p ? w.slice(0, -1) : w).replace(/[.*+?^${}()|[\]\\/]/g, "\\$&"); return t + (p ? "" : "(?![\\p{L}\\p{N}_])"); };
    return new RegExp(`(?<![\\p{L}\\p{N}_])(?:${words.map(one).join("|")})`, "u");
  },
  load(d) {
    const prep = x => ({ name: x.name, from: x.from || [], rx: this.rx(x.words), not: x.not ? new RegExp(this.rx(x.not).source, "gu") : null });
    this.skills = d.skills.map(prep); this.roles = d.roles.map(prep); this.memo = new Map();
  },
  scan(text) { const t = this.fold(text); return this.skills.filter(s => s.rx.test(s.not ? t.replace(s.not, " ") : t)).map(s => s.name); },
  /* Farklı yazımları tek ada indirir: "İyi İngilizce" ve "İngilizce" aynı yetkinliktir. */
  names(label) {
    if (!this.memo.has(label)) {
      const f = this.fold(label), same = this.skills.find(s => this.fold(s.name) == f), hit = same ? [same.name] : this.scan(label);
      /* Bölüm, askerlik ve ehliyet geliştirilecek yetkinlik değil */
      this.memo.set(label, hit.length ? hit : /ybs|yönetim bilişim|askerli|diploma|ehliyet|mezun/.test(f) ? [] : [label]);
    }
    return this.memo.get(label);
  },
  wants(j) { return new Set([...(j.asks || []).flatMap(a => this.names(a)), ...(j.wants || []), ...this.scan(`${j.title || ""} . ${j.text || ""}`)]); },
  /* Profildeki adlardan ve özet metinden bilinenler. Excel bilen MS Office'i de bilir (from). */
  known(list, text) {
    const k = new Set([...list.flatMap(x => [x, ...this.names(x)]), ...this.scan(text)]);
    this.skills.forEach(s => s.from.some(f => k.has(f)) && k.add(s.name));
    return k;
  },
  role(title) { const t = this.fold(title); return this.roles.find(r => r.rx.test(t))?.name || ""; },
  /* jobs: ilanlar, has: yetkinlik adı sende var mı, age: ilanın kaç gün önce geldiği */
  run(jobs, has, age) {
    const pool = jobs.filter(j => !j.manual && !j.noscore && j.region != "kamu" && age(j) < this.DAYS && ((j.asks || []).length || j.text)).map(j => ({ j, w: [...this.wants(j)] }));
    const n = new Map(); pool.forEach(x => x.w.forEach(a => n.set(a, (n.get(a) || 0) + 1)));
    const all = [...n].map(([name, count]) => ({ name, count, has: has(name), only: 0, worth: 0 })).sort((a, b) => b.count - a.count || a.name.localeCompare(b.name, "tr"));
    const shown = all.filter(s => s.count >= this.MIN), by = new Map(shown.map(s => [s.name, s]));
    let full = 0, rated = 0; const roles = {};
    for (const { j, w } of pool) {
      const seen = w.filter(a => by.has(a)); if (!seen.length) continue;
      const miss = seen.filter(a => !by.get(a).has), r = roles[this.role(j.title)] ||= { count: 0, sum: 0, miss: {} };
      rated++; if (!miss.length) full++; if (miss.length == 1) by.get(miss[0]).only++;
      miss.forEach(a => by.get(a).worth += 1 / miss.length); /* eksiği az olan ilan daha çok ağırlık verir */
      r.count++; r.sum += 1 - miss.length / seen.length; miss.forEach(a => r.miss[a] = (r.miss[a] || 0) + 1);
    }
    return {
      total: pool.length, rated, full, hidden: all.length - shown.length, own: shown.filter(s => s.has), gaps: shown.filter(s => !s.has),
      first: shown.filter(s => !s.has).sort((a, b) => b.worth - a.worth || b.count - a.count).slice(0, 5),
      roles: Object.entries(roles).filter(([k, r]) => k && r.count >= this.MIN).map(([name, r]) => ({ name, count: r.count, ready: Math.round(r.sum / r.count * 100), miss: Object.entries(r.miss).sort((a, b) => b[1] - a[1]).slice(0, 2) })).sort((a, b) => b.ready - a.ready),
    };
  },
};
if (typeof module != "undefined") module.exports = Gelistir;
