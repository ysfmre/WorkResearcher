/* Google girişi ve cihazlar arası eşitleme. Ayar yoksa site eskisi gibi yalnız parolayla açılır. */
const text = await (await fetch("firebase/ayar.txt", { cache: "no-cache" })).text();
const cfg = Object.fromEntries([...text.matchAll(/["']?(\w+)["']?\s*:\s*["']([^"']+)["']/g)].map(m => [m[1], m[2]]));
export const ready = !!(cfg.apiKey && cfg.projectId && cfg.authDomain);
let auth, db, A, F;
if (ready) {
  const app = (await import("./firebase/firebase-app.js")).initializeApp(cfg);
  [A, F] = await Promise.all([import("./firebase/firebase-auth.js"), import("./firebase/firebase-firestore-lite.js")]);
  auth = A.getAuth(app); auth.languageCode = "tr"; db = F.getFirestore(app);
}
const ref = p => F.doc(db, "users", auth.currentUser.uid, "panel", String(p));
export const watch = cb => A.onAuthStateChanged(auth, u => cb(u ? { mail: u.email || "", name: u.displayName || "" } : null));
export const login = () => { const g = new A.GoogleAuthProvider(); g.setCustomParameters({ prompt: "select_account" }); return A.signInWithPopup(auth, g); };
export const logout = () => A.signOut(auth);
export async function load(p) { const d = await F.getDoc(ref(p)); return d.exists() ? d.data() : null; }
export const setKey = (p, key) => F.setDoc(ref(p), { key }, { merge: true });
/* Okuma ve yazma tek işlemdir: iki cihaz aynı anda yazarsa hiçbirinin değişikliği kaybolmaz. */
export const sync = (p, mix) => F.runTransaction(db, async t => {
  const d = await t.get(ref(p)), old = d.exists() ? d.data() : {}, was = { state: JSON.parse(old.state || "{}"), own: JSON.parse(old.own || "[]"), name: old.name || "" };
  const now = mix(was), body = { state: JSON.stringify(now.state), own: JSON.stringify(now.own), name: now.name };
  if (body.state != (old.state || "{}") || body.own != (old.own || "[]") || body.name != was.name) t.set(ref(p), body, { merge: true });
  return now;
});
