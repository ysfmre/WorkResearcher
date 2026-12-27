"use strict";
/* Veri katmanı: şifreli dosyayı açar, durum ve notları tarayıcıda saklar. */
const Store = {
  p: 1, /* açık profil: her profilin verisi, notları ve parolası ayrıdır */
  key(name) { return `panel:${this.p == 1 ? "ben" : "p" + this.p}:${name}`; },
  file(p = this.p) { return `data/panel${p == 1 ? "" : p}.enc.json`; },
  read(name, empty) { try { return JSON.parse(localStorage.getItem(this.key(name))) ?? empty; } catch { return empty; } },
  write(name, value) { try { localStorage.setItem(this.key(name), JSON.stringify(value)); return true; } catch { return false; } },
  state() { return this.read("durum", {}); },
  saveState(v) { return this.write("durum", v); },
  own() { return this.read("kendi", []); },
  saveOwn(v) { return this.write("kendi", v); },
  async box() {
    try { const r = await fetch(this.file(), { cache: "no-cache" }); return r.ok ? await r.json() : null; } catch { return null; }
  },
  async open(box, password) {
    const bytes = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
    const base = await crypto.subtle.importKey("raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveKey"]);
    const key = await crypto.subtle.deriveKey({ name: "PBKDF2", hash: "SHA-256", salt: bytes(box.salt), iterations: box.rounds }, base, { name: "AES-GCM", length: 256 }, false, ["decrypt"]);
    return JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({ name: "AES-GCM", iv: bytes(box.iv) }, key, bytes(box.body))));
  },
};

/* İsteğe bağlı eşitleme: durum ve notları panel parolasıyla şifreleyip depodaki "durum" dalına yazar. */
const Sync = {
  repo: "ysfmre/WorkResearcher", branch: "durum", get path() { return `durum${Store.p == 1 ? "" : Store.p}.enc.json`; }, password: "", token: "", sha: null,
  b64: b => { let s = ""; for (const x of new Uint8Array(b)) s += String.fromCharCode(x); return btoa(s); },
  async seal(data) {
    const salt = crypto.getRandomValues(new Uint8Array(16)), iv = crypto.getRandomValues(new Uint8Array(12)), rounds = 600000;
    const base = await crypto.subtle.importKey("raw", new TextEncoder().encode(this.password), "PBKDF2", false, ["deriveKey"]);
    const key = await crypto.subtle.deriveKey({ name: "PBKDF2", hash: "SHA-256", salt, iterations: rounds }, base, { name: "AES-GCM", length: 256 }, false, ["encrypt"]);
    return { v: 1, rounds, salt: this.b64(salt), iv: this.b64(iv), body: this.b64(await crypto.subtle.encrypt({ name: "AES-GCM", iv }, key, new TextEncoder().encode(JSON.stringify(data)))) };
  },
  async start(password) {
    this.password = password; this.token = "";
    const box = Store.read("anahtar", null);
    if (box) try { this.token = (await Store.open(box, password)).t; } catch { /* parola değişmiş */ }
    return !!this.token;
  },
  async connect(token) { this.token = token; await this.api("GET", `/branches/${this.branch}`, null, true); Store.write("anahtar", await this.seal({ t: token })); },
  forget() { this.token = ""; try { localStorage.removeItem(Store.key("anahtar")); } catch { /* yok */ } },
  async api(method, path, body, missingOk) {
    const r = await fetch(`https://api.github.com/repos/${this.repo}${path}`, { method, cache: "no-store", headers: { Authorization: `Bearer ${this.token}`, Accept: "application/vnd.github+json" }, body: body && JSON.stringify(body) });
    if (r.status === 404 && missingOk) return null;
    if (!r.ok) throw Object.assign(new Error("github"), { status: r.status });
    return r.json();
  },
  async pull() {
    const f = await this.api("GET", `/contents/${this.path}?ref=${this.branch}`, null, true);
    this.sha = f ? f.sha : null;
    return f ? Store.open(JSON.parse(atob(f.content.replace(/\s/g, ""))), this.password) : null;
  },
  async push(data) {
    if (!(await this.api("GET", `/branches/${this.branch}`, null, true))) {
      const main = await this.api("GET", "/git/ref/heads/main");
      await this.api("POST", "/git/refs", { ref: `refs/heads/${this.branch}`, sha: main.object.sha });
    }
    const r = await this.api("PUT", `/contents/${this.path}`, { message: "Durum eşitleme", branch: this.branch, content: btoa(JSON.stringify(await this.seal(data))), ...(this.sha ? { sha: this.sha } : {}) });
    this.sha = r.content.sha;
  },
  /* Aynı ilan iki cihazda değiştiyse en son kaydedilen kazanır. */
  merge(a, b) { const o = { ...a }; for (const k in b) if (!o[k] || (b[k].ts || 0) > (o[k].ts || 0)) o[k] = b[k]; return o; },
};
