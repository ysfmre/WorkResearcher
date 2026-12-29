/* node --test tests/ ile çalışır */
const test = require("node:test"), eq = require("node:assert").deepStrictEqual, G = require("../site/gelistir.js");
G.load(require("../site/beceri.json"));
const ad = (n, title, text, x = {}) => Array.from({ length: n }, () => ({ title, text, asks: [], ...x }));
test("en az 10 ilan sınırı", () => {
  const r = G.run([...ad(10, "Veri Analisti", "SQL"), ...ad(9, "Veri Analisti", "Tableau")], () => false, () => 0);
  eq(r.gaps.map(s => s.name).includes("SQL"), true); eq(r.gaps.some(s => s.name == "Tableau"), false);
});
test("farklı yazımlar tek yetkinlik", () => {
  const r = G.run([...ad(5, "Uzman", "", { asks: ["İyi İngilizce"] }), ...ad(5, "Uzman", "", { asks: ["İngilizce"] })], () => false, () => 0);
  eq(r.gaps.map(s => [s.name, s.count]), [["İngilizce", 10]]);
});
test("sözcük sınırı ve ek", () => {
  eq(G.scan("NoSQL"), ["NoSQL"]); eq(G.scan("Excel'i ve SAP'yi bilen"), ["Excel", "SAP"]);
  eq(G.scan("You will excel at this"), []); eq(G.scan("Azure AI Foundry"), ["Azure AI Foundry"]); eq(G.scan("RAPORLAMAYI"), ["Raporlama"]);
  eq(G.names("YBS"), []);
});
test("tek eksik, hazırlık ve kapsam", () => {
  const r = G.run([...ad(10, "İş Analisti", "SQL, Jira"), ...ad(10, "ERP Uzmanı", "SQL, Jira, SAP"), ...ad(12, "Memur", "SAP", { region: "kamu" }), ...ad(12, "Eski", "SAP", { old: 1 })], a => a != "SAP", j => j.old ? 40 : 0);
  eq(r.total, 20); eq(r.first.map(s => [s.name, s.only]), [["SAP", 10]]); eq(r.full, 10);
  eq([...G.known(['Excel', 'Scikit-learn'], 'İngilizce B2')].sort(), ['Excel', 'MS Office', 'Makine öğrenmesi', 'Scikit-learn', 'İngilizce'].sort());
  eq(r.roles.map(x => x.name), ["İş ve süreç analizi", "ERP ve SAP"]); eq(r.roles[0].ready, 100);
});
