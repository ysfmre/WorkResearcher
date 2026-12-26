"""Panel verisini parola ile şifreler. Tarayıcıdaki karşılığı site/store.js içindedir."""
import base64
import json
import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

ROUNDS = 600_000


def _key(password, salt, rounds):
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=rounds).derive(password.encode())


def encrypt(data, password):
    if len(password) < 12:
        raise ValueError("PANEL_PASSWORD en az 12 karakter olmalı")
    salt, iv = os.urandom(16), os.urandom(12)
    body = AESGCM(_key(password, salt, ROUNDS)).encrypt(iv, json.dumps(data, ensure_ascii=False).encode(), None)
    b = lambda x: base64.b64encode(x).decode()
    return {"v": 1, "rounds": ROUNDS, "salt": b(salt), "iv": b(iv), "body": b(body)}


def decrypt(box, password):
    d = base64.b64decode
    return json.loads(AESGCM(_key(password, d(box["salt"]), box["rounds"])).decrypt(d(box["iv"]), d(box["body"]), None))
