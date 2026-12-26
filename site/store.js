"use strict";
/* Veri katmanı: şifreli dosyayı açar, durum ve notları tarayıcıda saklar. */
const Store = {
  demo: false,
  key(name) { return `panel:${this.demo ? "demo" : "ben"}:${name}`; },
  read(name, empty) { try { return JSON.parse(localStorage.getItem(this.key(name))) ?? empty; } catch { return empty; } },
  write(name, value) { try { localStorage.setItem(this.key(name), JSON.stringify(value)); return true; } catch { return false; } },
  state() { return this.read("durum", {}); },
  saveState(v) { return this.write("durum", v); },
  own() { return this.read("kendi", []); },
  saveOwn(v) { return this.write("kendi", v); },
  async box() {
    try { const r = await fetch("data/panel.enc.json", { cache: "no-cache" }); return r.ok ? await r.json() : null; } catch { return null; }
  },
  async open(box, password) {
    const bytes = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
    const base = await crypto.subtle.importKey("raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveKey"]);
    const key = await crypto.subtle.deriveKey({ name: "PBKDF2", hash: "SHA-256", salt: bytes(box.salt), iterations: box.rounds }, base, { name: "AES-GCM", length: 256 }, false, ["decrypt"]);
    return JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({ name: "AES-GCM", iv: bytes(box.iv) }, key, bytes(box.body))));
  },
};
