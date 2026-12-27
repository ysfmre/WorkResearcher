"use strict";
/* Piksel çizimler: her harf bir renk, her karakter bir piksel. */
const Pixel = {
  colors: { K: "#1b2450", S: "#f2b98b", H: "#4a2c24", Y: "#ffc93c", E: "#1b2450", M: "#b5533c", R: "#e4573d", D: "#b53c2c", P: "#3c5aa8", O: "#1b2450", L: "#8a5a34", T: "#5f3b20", W: "#ffffff", G: "#c9dbe8", N: "#f6e7b0", V: "#dcc77e", C: "#2f9c95", X: "#58c26a", U: "#7650b5", Z: "#5c3c94", Q: "#59627f", I: "currentColor", B: "currentColor" },
  svg(rows, u = 1, cls = "") {
    const w = Math.max(...rows.map(r => r.length)), h = rows.length; let s = "";
    rows.forEach((r, y) => { for (let x = 0; x < r.length;) { const c = r[x]; let n = 1; while (r[x + n] === c) n++; if (this.colors[c]) s += `<rect x="${x}" y="${y}" width="${n}" height="1" fill="${this.colors[c]}"/>`; x += n; } });
    return `<svg class="${cls}" width="${w * u}" height="${h * u}" viewBox="0 0 ${w} ${h}" shape-rendering="crispEdges" aria-hidden="true">${s}</svg>`;
  },
  head: ["....KKKK......", "..KKKKKKKK....", "KKKKKKKKKKKK..", "..HHHHHHHH.Y..", "..HSSSSSSH.Y..", "..SSESSESS.YY.", "..SSSSSSSS....", "...SSMMSS.....", "..UUUUUUUU....", ".UUUUWWUUUU...", ".UUUUUUUUSS...", ".SZUUUUUU.TT..", "..QQQQQQQLLLL.", "..QQQQQQQLTTL."],
  get man() { return [...this.head, "..QQQ.QQQLLLL.", "..OOO.OOO....."]; },
  get step() { return [...this.head, ".QQQ...QQLLLL.", ".OO....OOO...."]; },
  labHead: ["....HHHHH.....", "...HHHHHHH....", "..HHHHHHHHH...", "..HHSSSSSHH...", "..HSSSSSSSH...", "..HSESSSESH...", "..HSSSSSSSH...", "..HHSSMSSHH...", "..HWWCCCWWH...", "..WWWCCCWWW.G.", ".WWWWCCCWWWWG.", ".SGWWCCCWWSXXX", "..WWWGGGWW.XXX", "..WWWWWWWW...."],
  get lab() { return [...this.labHead, "...QQ..QQ.....", "...OO..OO....."]; },
  get labstep() { return [...this.labHead, "..QQ....QQ....", "..OO....OO...."]; },
  sun: ["...YYYYYY...", "..YYYYYYYY..", ".YYYYYYYYYY.", "YYYYYYYYYYYY", "YYYYYYYYYYYY", "YYYYYYYYYYYY", "YYYYYYYYYYYY", ".YYYYYYYYYY.", "..YYYYYYYY..", "...YYYYYY..."],
  moon: ["...NNNNNN...", "..NNNNNNNN..", ".NNVVNNNNNN.", "NNNVVNNNNNNN", "NNNNNNNNVNNN", "NNNNNNNNNNNN", "NNVNNNNNNNNN", ".NNNNNVVNNN.", "..NNNNVVNN..", "...NNNNNN..."],
  cloud: ["......WWWW........", "...WWWWWWWWW......", "..WWWWWWWWWWWWW...", ".WWWWWWWWWWWWWWWW.", "WWWWWWWWWWWWWWWWWW", ".GGGGGGGGGGGGGGGG."],
  case: ["...IIII...", "...I..I...", "IIIIIIIIII", "I........I", "IIII..IIII", "I..IIII..I", "I........I", "IIIIIIIIII"],
  form: [".IIIIIII..", ".I.....II.", ".I.III..I.", ".I......I.", ".I.IIII.I.", ".I......I.", ".I.III..I.", ".IIIIIIII."],
  chart: ["........II", "........II", "....II..II", "....II..II", "II..II..II", "II..II..II", "..........", "IIIIIIIIII"],
  dish: ["I...II...I", "I.I.II.I.I", "I.I.II.I.I", "I...II...I", "....II....", "....II....", "...IIII...", "..IIIIII.."],
  gov: ["......BB......", "....BBBBBB....", "..BBBBBBBBBB..", "BBBBBBBBBBBBBB", "..............", ".BB..BB..BB...", ".BB..BB..BB...", ".BB..BB..BB...", ".BB..BB..BB...", "..............", "BBBBBBBBBBBBBB"].map(r => r.replace("BB..BB..BB...", "BB..BB..BB.BB")),
  mail: ["KKKKKKKKKK", "KWKWWWWKWK", "KWWKWWKWWK", "KWWWKKWWWK", "KWWWWWWWWK", "KKKKKKKKKK"],
  stop: ["RRWWRRWWRR", "RWWRRWWRRW", "WWRRWWRRWW", ".KK....KK.", ".KK....KK.", ".KK....KK."],
  /* Bir puan aralığının binası: yanan her pencere bir ilan. */
  tower(lit, kind, u) {
    const floors = Math.max(1, Math.ceil(lit / 3)), h = floors * 3 + 5, wall = `var(--b${kind})`; let s = "";
    const r = (x, y, w, hh, f) => s += `<rect x="${x}" y="${y}" width="${w}" height="${hh}" fill="${f}"/>`;
    if (kind == 1) { r(2, 0, 1, 3, "var(--edge)"); r(1, 0, 3, 1, "var(--edge)"); } else if (kind == 2) { r(6, 0, 3, 3, "var(--b3)"); r(6, 0, 3, 1, "var(--edge)"); } else { r(3, 1, 4, 2, "var(--b1)"); }
    r(0, 3, 10, h - 3, wall); r(0, 3, 10, 1, "var(--edge)");
    for (let i = 0; i < floors * 3; i++) r(1 + i % 3 * 3, h - 4 - Math.floor(i / 3) * 3, 2, 2, i < lit ? "var(--lit)" : "var(--dark)");
    r(0, h - 1, 10, 1, "var(--edge)");
    return `<svg width="${10 * u}" height="${h * u}" viewBox="0 0 10 ${h}" shape-rendering="crispEdges" aria-hidden="true">${s}</svg>`;
  },
};
