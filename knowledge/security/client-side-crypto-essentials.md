---
title: Client-side crypto essentials
kind: guide
status: current
created: 2026-12-07
updated: 2026-12-07
sources:
  - shinjuterasu/security/client-side-crypto-essentials.md
tags: [crypto, webcrypto, encryption, byok, keys]
---

# Client-side crypto essentials

What "encrypted client-side" actually buys, and the parameters that make or break it. Written for an app that stores user notes encrypted in the browser and lets users bring their own AI provider key (BYOK).

## What it protects, and what it doesn't

Client-side encryption with a user passphrase protects stored data **from the server and from a database leak**. It does **not** protect against: a compromised client bundle (malicious JS sees plaintext), a weak passphrase (offline brute force against leaked ciphertext), or lost keys (no recovery = data gone; that's the design, not a bug).

State this explicitly in the product's privacy page: the threat model is "the operator and anyone who steals the database cannot read notes," nothing stronger.

## The decision tree

1. Need crypto? Prefer **not storing the data** at all.
2. Storing it: use **platform primitives** (WebCrypto, the browser's built-in crypto API); never a hand-rolled cipher, never a novel construction.
3. Composing primitives (key derivation + AEAD) is the maximum acceptable creativity. Anything cleverer gets outside review before shipping.

## The parameters that matter (WebCrypto)

- **KDF (key derivation function, turns a passphrase into a key):** PBKDF2-SHA-256 at 600,000 iterations or more (OWASP 2023+ floor), or Argon2id via WASM where feasible. Iterations are a tunable you *raise* over time; store the iteration count alongside the ciphertext so old data can be re-wrapped.
- **Salt:** 16 random bytes per user from `crypto.getRandomValues`, stored with the record. Never a constant, never the email.
- **Cipher:** AES-GCM-256 (an AEAD cipher: it encrypts and authenticates in one step) with a fresh 12-byte random IV **per encryption**. GCM's catastrophic failure mode is IV reuse under one key: a counter or constant IV breaks confidentiality and integrity.
- **Key wrapping:** derive a *key-encryption key* (KEK) from the passphrase and wrap a random *data key*. Passphrase changes then re-wrap one small blob instead of re-encrypting every note.
- **Recovery code:** must carry real entropy: 128 bits or more from `getRandomValues`, displayed once (e.g. 8 groups of 4 base32 chars). A recovery code derived from anything guessable is a backdoor. It wraps the same data key as a second KEK.

## Handling keys in the browser

- Keep derived keys in memory (module scope), not `localStorage`, not cookies. Re-derive on unlock.
- BYOK API keys: store in `localStorage` only with the explicit documented trade-off that any XSS reads it, which is why a strict CSP is a hard dependency of the BYOK feature, not a nice-to-have. Never send the key to your own server, and say so in the UI.
- `postMessage`/iframe boundaries: never ship key material across origins.

## Verification checklist

1. IVs: grep for `new Uint8Array(12)` patterns; every encrypt call sources its IV from `getRandomValues`.
2. KDF iterations at or above the floor and stored per-record.
3. Recovery code entropy from the CSPRNG; shown once; wraps the data key.
4. Passphrase change re-wraps, doesn't re-encrypt; old-iteration records re-wrap on next unlock.
5. An end-to-end test proves the server/database copy is ciphertext (an `encryption.spec.ts` that writes a note and reads the raw row); keep it in CI.
6. Privacy page states the actual threat model.

## See also

- [Web security baseline](web-security-baseline.md): the strict CSP that BYOK depends on.
