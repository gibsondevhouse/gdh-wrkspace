---
name: desktop-mobile-shell-dissect
description: "Dissects native desktop and mobile app shells (Tauri, Electron, SwiftUI/Xcode, Capacitor) for IPC contracts, capability sandboxing, local storage, sidecars, and signing. USE FOR: analyzing Electron main/preload/renderer boundaries, Tauri commands/capabilities, SwiftUI/Xcode targets, Capacitor bridges, sidecar binaries, and packaging/signing configs. DO NOT USE FOR: pure web frontend routing/state (use frontend-arch-dissect) or general supply-chain lockfiles (use supply-chain-safety-dissect)."
metadata:
  created: "2026-12-10"
  updated: "2026-12-10"
---

# Desktop and mobile shell dissect

Audits native host shells, IPC bridges, privilege boundaries, local persistence, sidecars, and signing/packaging pipelines from static sources.

## When to use

- `triggers.json` or `repos/<owner>__<repo>/plan.md` selects `desktop-mobile-shell-dissect`.
- A repository contains `src-tauri/`, `electron/`, `preload.*`, `capacitor.config.*`, `*.xcodeproj`, `Package.swift`, or `electron-builder` / `forge.config.*`.

## Inputs and pre-flight

1. Read cached pre-scan artifacts first:
   - `_sandbox/scans/<owner>__<repo>/token_map.json` (locate native host, preload, and webview directories; apply Skip List)
   - `_sandbox/scans/<owner>__<repo>/skeleton.txt`
   - `_sandbox/scans/<owner>__<repo>/hubs.json`
2. Pin `source_commit` from `plan.md` or `git -C <stage>/<owner>__<repo> rev-parse HEAD`.
3. Never build, run, or launch native binaries, Xcode projects, or sidecars during static dissection.
4. Honor the Skip List: skip compiled `.app`/`.dmg`/`.ipa` artifacts, `target/`, `DerivedData/`, and CocoaPods/Carthage build caches.

## Target files and search cues

Locate these files in `skeleton.txt` and `hubs.json` before reading host modules:

- **Tauri:** `src-tauri/tauri.conf.json`, `src-tauri/capabilities/*.json`, `src-tauri/Cargo.toml`, `#[tauri::command]`, `generate_handler!`, `externalBin`
- **Electron:** `electron/main.*`, `preload.*`, `BrowserWindow`, `contextBridge`, `ipcMain.handle`, `contextIsolation`, `nodeIntegration`, `electron-builder.*`
- **Capacitor / SwiftUI / Xcode:** `capacitor.config.*`, `Info.plist`, `*.entitlements`, `Package.swift`, `WKScriptMessageHandler`, `SecItemAdd`, `Keychain`

## Inspection checklist

1. **Shell topology and process model:**
   - Identify the host framework (Tauri v1/v2, Electron, Capacitor, SwiftUI/AppKit/UIKit) and map host process, preload scripts, and webview/UI targets.
   - Check multi-window management, deep-link handlers, and single-instance locks.
2. **IPC channel contracts:**
   - Catalog exposed commands/channels (`#[tauri::command]`, `ipcMain.handle`/`on`, `contextBridge.exposeInMainWorld`, Capacitor `@PluginMethod`, `WKScriptMessageHandler`).
   - Check whether payloads are schema-validated (Serde, Zod) on the privileged side and whether generic `exec`/`eval`/`fs` pass-through channels exist.
   - Verify whether renderer/webview origin checks guard privileged IPC handlers.
3. **`contextIsolation` and capability allowlists:**
   - **Electron:** Verify `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, `webSecurity: true`, and `will-navigate` / `setWindowOpenHandler` restrictions.
   - **Tauri:** Inspect `tauri.conf.json` / `capabilities/*.json` permissions and CSP; check for overly broad `fs:allow-*`, `http:allow-*`, or `shell:allow-execute` scopes.
   - **Mobile/Swift:** Inspect `Info.plist`, `.entitlements`, App Transport Security (`NSAllowsArbitraryLoads`), and URL scheme/universal link validation.
4. **Local FS, SQLite, and keychain access:**
   - Trace path canonicalization/traversal guards (`base_dir` / `canonicalize` checks), SQLite/WAL setup, and OS credential storage (macOS Keychain, `keytar`, `tauri-plugin-stronghold`, iOS Keychain) vs. plaintext JSON/SQLite config files.
5. **Sidecars and child processes:**
   - Inspect bundled binaries/daemons (`externalBin`, `extraResources`, `child_process.spawn`), argument escaping (array args vs. `shell: true`), stdio/localhost HTTP auth tokens, and cleanup on app quit.
6. **Packaging, updates, and signing:**
   - Inspect `electron-builder.yml`, `forge.config.*`, `tauri.conf.json` `bundle`, Fastlane/`xcodebuild` configs, code-signing/notarization hooks, and auto-updater signature verification (`pubkey`).

## Judgment calls to look for

Record non-default shell choices in `teardown.md` with their trade-offs and `file:line` citations:

- **IPC granularity:** Narrow typed domain commands vs. broad capability/bridge abstractions.
- **Sidecar vs. in-process:** Why heavy work runs in a bundled binary/localhost daemon vs. native FFI or main-process threads.
- **Storage boundary:** OS Keychain + SQLite WAL vs. encrypted app-data files.

## Output

Append a cited `## Desktop & Mobile Shell` section to `repos/<owner>__<repo>/teardown.md`:

```markdown
## Desktop & Mobile Shell

- **Shell topology:** <framework, host/webview targets, deep links + file:line>
- **IPC channel contracts:** <command/channel inventory, validation, wildcards + file:line>
- **Isolation & capabilities:** <contextIsolation/sandbox/Tauri ACLs/entitlements + file:line>
- **Local FS, SQLite & keychain:** <path guards, DB setup, credential storage + file:line>
- **Sidecars & child processes:** <externalBin/spawn, localhost auth, quit cleanup + file:line or n/a>
- **Packaging & signing:** <targets, notarization, updater signature checks + file:line or n/a>
- **Skill & agent candidates:** <candidate name + rationale>
```

Surface repeatable native-shell checks for `extract-skill-agent`, such as an IPC-surface reviewer, a Tauri capability auditor, or an Electron preload boundary checker.

## Gotchas

- Exposing `ipcRenderer` directly via `contextBridge` (e.g. `send: (ch, data) => ipcRenderer.send(ch, data)`) defeats channel allowlisting; flag wildcard wrappers as high-risk.
- Confusing Tauri v1 `allowlist` in `tauri.conf.json` with Tauri v2 `capabilities/*.json` ACLs: check `Cargo.toml` / `tauri.conf.json` version before judging missing allowlists.
- Missing path-traversal checks on user-supplied filenames passed to `fs` IPC commands, even when Tauri scope or Electron `contextIsolation` is enabled.
- Treating `Info.plist` or `.entitlements` keys as safe without checking `NSAllowsArbitraryLoads` or hardened-runtime exceptions.

## Verify

1. Confirm `_sandbox/scans/<owner>__<repo>/token_map.json` and Skip List were consulted first.
2. Confirm `repos/<owner>__<repo>/teardown.md` cites `file:line` evidence for IPC contracts, sandboxing/allowlists, FS/SQLite/keychain, sidecars, and packaging/signing (or `n/a`).
3. Confirm skill/agent candidates are recorded and zero repo code was executed.
