---
title: Auth and sessions pitfalls (OAuth, OTP, sessions)
kind: guide
status: current
created: 2026-12-07
updated: 2026-12-07
sources:
  - shinjuterasu/security/auth-and-sessions-pitfalls.md
tags: [auth, oauth, otp, sessions, authorization]
---

# Auth and sessions pitfalls (OAuth, OTP, sessions)

The failure modes that make sign-in features exploitable. Written while adding accounts (Google sign-in plus email code) to a data-backed app; applies to every app with accounts.

## Use a library, verify the edges

Use an auth library (Better Auth, Lucia, Auth.js or the platform's own). A library covers token exchange and session storage; the pitfalls below live at the edges you still configure yourself.

## OAuth (Google sign-in)

OAuth is the protocol that lets a user sign in to your app with an account held elsewhere.

- **Redirect URI validation:** register exact redirect URIs; never a wildcard or a path you don't control. An open redirect anywhere on your site + a loose redirect URI = token theft.
- **State parameter:** must be present and verified (library does this; don't disable it to "fix" a callback bug).
- **Account linking:** when a Google email matches an existing email-code account, require proof of the existing account (signed-in session or email confirmation) before linking. Auto-linking on email match lets anyone who once controlled that mailbox take the account.
- **Email verified flag:** trust `email_verified` from Google, not the email's mere presence.

## User-creation hooks must not write trust flags

Auth libraries let a "before create" hook return extra fields that are merged into the new user row (Better Auth: `databaseHooks.user.create.before`). The merge applies to **every** sign-up path, not only the one the hook was written for.

- **The trap:** a hook written when Google was the only provider returns a profile object that includes `emailVerified: true`. Later, email-and-password sign-up is enabled. The hook now marks those accounts verified at creation, so `requireEmailVerification` never blocks anyone, and an attacker can register a victim's address with their own password before the victim ever signs in. If that address later signs in with a trusted OAuth provider, the accounts link and the attacker's password still works.
- **The rule:** hooks may add *descriptive* fields (name, department, username). *Trust* fields (`emailVerified`, `role`, ban state) are set only by the code path that did the verifying or by an admin action. If a hook must set one, branch on the request path and default to the untrusted value.
- **Seen in:** a study of an open-source campus-management app (probable, read from source, not confirmed by running it).

## Email-code (OTP) sign-in

OTP is a one-time passcode sent to the user's address.

- **Rate limit on two axes:** per-email (stop someone brute-forcing one account's code) and per-IP (stop someone spraying many emails). A 6-digit code with no attempt cap falls in ~500k guesses.
- **Short expiry, single use:** 10 minutes or less; invalidate on use *and* on new-code issue.
- **No enumeration:** "If that address exists, we sent a code": same response either way, same timing where practical.
- **Code entropy:** from a CSPRNG (cryptographically secure random number generator); 6 digits is fine *only* with attempt caps (5 to 10 tries per code at most).

## Sessions

- **Rotate session ID at privilege change** (login, logout, linking); this prevents session fixation, where an attacker plants a session ID and waits for the victim to log in under it.
- **Server-side revocation:** logout must invalidate the server record, not just clear the cookie; provide logout-everywhere by revoking all of a user's sessions.
- **Cookie flags:** see [the web security baseline](web-security-baseline.md): `HttpOnly; Secure; SameSite=Lax`, host-only.
- **Absolute + idle expiry:** both, with re-auth required for sensitive operations (changing email, viewing recovery codes).

## Authorization is separate from authentication

Every API route that reads or writes user data filters by the session's user ID **on the server**, per query. Back it at the database layer too: a split between a read role and a write role (say `app_read` / `app_write`) limits what a compromised query can do. "The UI only shows your own data" is not authorization. The header-trust hole in [Trust boundaries and request identity](trust-boundaries-and-request-identity.md) is what skipping this layer looks like.

## Verification checklist

1. Forged/absent session → 401 on every `/api/` route (loop the route table in a test).
2. User A's session requesting user B's resource ID → 404/403, proven by test.
3. OTP: 11th wrong attempt rejected; expired code rejected; reused code rejected.
4. OAuth callback with tampered `state` → rejected.
5. Logout invalidates server-side; old cookie replay → 401.
6. Session ID differs before/after login (fixation check).
7. After an email-and-password sign-up, the stored user has `emailVerified = false` and sign-in is refused until the link or code is used, proven by test.
