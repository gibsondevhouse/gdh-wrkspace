---
name: supply-chain-safety-dissect
description: "Audits dependency lockfiles, package lifecycle scripts, CI/CD workflow permissions, OIDC vs static secrets, and container secret/user hygiene from cached pre-scans. USE FOR: inspecting postinstall/prepare hazards, --ignore-scripts pre-checks, GitHub Actions permissions/OIDC, Docker ARG/ENV leaks, and non-root runtime users. DO NOT USE FOR: multi-stage Dockerfile build optimization or Cloudflare/edge routing (use infra-deploy-dissect) or app-level auth/XSS (use security-auth-dissect)."
metadata:
  created: "2026-12-10"
  updated: "2026-12-10"
---

# Supply-chain safety dissect

Audits build, install, CI, and container supply-chain surfaces before any untrusted dependency installation or execution occurs.

## When to use

- `triggers.json` or `repos/<owner>__<repo>/plan.md` selects `supply-chain-safety-dissect`.
- Before moving a repo into `active-teardown/` for `install-audit`, or when dissecting `.github/workflows/`, `package.json`, `pyproject.toml`, `Dockerfile`, or lockfiles.

## Inputs and pre-flight

1. Read cached pre-scan artifacts first:
   - `_sandbox/scans/<owner>__<repo>/token_map.json` (locate manifests, CI workflows, Dockerfiles, and Skip List)
   - `_sandbox/scans/<owner>__<repo>/skeleton.txt`
   - `_sandbox/scans/<owner>__<repo>/hubs.json`
2. Pin `source_commit` from `plan.md` or `git -C <stage>/<owner>__<repo> rev-parse HEAD`.
3. Never run `npm install`, `pnpm install`, `pip install`, or `docker build` during this static audit.
4. Honor the Skip List for giant lockfile blobs where appropriate: inspect lockfile headers, registry URLs, and resolved git/tarball entries via targeted search rather than reading megabytes of lockfile lines.

## Target files and search cues

Locate these files in `skeleton.txt` and `hubs.json` before reading manifests or workflows:

- **Manifests & lockfiles:** `package.json`, `package-lock.json`, `pnpm-lock.yaml`, `yarn.lock`, `pyproject.toml`, `uv.lock`, `Cargo.lock`, `.npmrc`, `uv.toml`
- **Lifecycle & setup:** `preinstall`, `postinstall`, `prepare`, `setup.py`, `Makefile`, `scripts/install*`
- **CI & containers:** `.github/workflows/*.yml`, `permissions:`, `pull_request_target`, `id-token: write`, `Dockerfile*`, `docker-compose*.yml`, `ARG`, `ENV`, `USER`

## Inspection checklist

1. **Lockfile pinning and registry integrity:**
   - Check presence and freshness of lockfiles (`package-lock.json`, `pnpm-lock.yaml`, `yarn.lock`, `uv.lock`, `poetry.lock`, `Cargo.lock`, `go.sum`).
   - Inspect `.npmrc`, `pip.conf`, `uv.toml`, or `pyproject.toml` for custom registries, `git+https://` / unpinned branch deps, or disabled TLS/checksum checks.
2. **Lifecycle script hazards (`postinstall` / `prepare` / `setup.py`):**
   - Scan `package.json` (`preinstall`, `install`, `postinstall`, `prepare`), `pyproject.toml` build backends, and `Makefile`/setup scripts for network calls (`curl`/`wget`), binary downloads, or shell execution.
   - **Pre-install safety protocol:** Recommend `--ignore-scripts` (e.g., `npm ci --ignore-scripts`, `pnpm install --ignore-scripts`) as the default first pass, and document isolated `HOME` (`HOME=$(mktemp -d)`) or ephemeral container execution if scripts must run during `install-audit`.
3. **GitHub Actions permissions and OIDC vs. static keys:**
   - Inspect `.github/workflows/*.yml`: check top-level/job `permissions:` (least-privilege `contents: read` vs. missing/broad `write-all`).
   - Check third-party actions pinning (full 40-char commit SHA vs. mutable `@v4` / `@main` tags), `pull_request_target` checkout hazards, untrusted `${{ github.event.* }}` script injection, and `id-token: write` OIDC federation vs. long-lived `secrets.*` API keys.
4. **Docker `ARG` vs. runtime `ENV` secret leaks:**
   - Inspect `Dockerfile*` and `docker-compose*.yml` for secrets passed via `ARG` or `ENV` (baked into image layers/`docker history`), vs. BuildKit `--mount=type=secret` and runtime-injected env files.
   - Flag `.env` files copied into images (`COPY . .` without `.dockerignore` exclusions) as build-artifact secret leaks.
5. **Non-root runtime users:**
   - Verify whether final container stages declare a non-root `USER` (UID/GID) and drop unnecessary capabilities, or run as default `root`.
   - Check `docker-compose*.yml` for `privileged: true`, host `network_mode`, or sensitive host-socket mounts (`/var/run/docker.sock`).

## Judgment calls to look for

Record non-default supply-chain choices in `teardown.md` with their trade-offs and `file:line` citations:

- **Install reproducibility:** Committed lockfiles + `--frozen-lockfile` / `--ignore-scripts` CI gates vs. floating ranges.
- **CI trust boundary:** OIDC short-lived federation + SHA-pinned actions vs. static secrets and mutable `@v*` tags.
- **Container hardening:** Distroless/non-root runtime + BuildKit secret mounts vs. convenience root builders.

## Output

Append a cited `## Supply-Chain Safety` section to `repos/<owner>__<repo>/teardown.md`:

```markdown
## Supply-Chain Safety

- **Lockfiles & registries:** <pinning status, git/URL deps, custom registries + file:line>
- **Lifecycle scripts & pre-check:** <postinstall/prepare hazards, --ignore-scripts / isolated HOME guidance + file:line>
- **CI/CD permissions & OIDC:** <workflow permissions, SHA pinning, pull_request_target, OIDC vs static keys + file:line>
- **Docker ARG/ENV & runtime user:** <secret layer leaks, BuildKit secrets, non-root USER + file:line or n/a>
- **Skill & agent candidates:** <candidate name + rationale>
```

Surface repeatable supply-chain checks for `extract-skill-agent`, such as a GitHub Actions SHA-pinning auditor, a `postinstall` pre-install gate, or a Dockerfile secret-leak scanner.

## Gotchas

- Passing tokens via `ARG NPM_TOKEN` in a multi-stage `Dockerfile`: even if omitted from the final stage, `ARG` values in builder layers remain inspectable unless BuildKit `--mount=type=secret` is used.
- Checking `package.json` at repo root only: transitive dependencies inside lockfiles or workspace subpackages can still define `postinstall` hooks; always pair with `--ignore-scripts` on untrusted repos.
- Confusing `pull_request` (unprivileged fork token) with `pull_request_target` (runs in base repo context with secret access): checking out PR head code under `pull_request_target` is a critical RCE vector.
- Running `npm install` or `pip install` in `active-teardown/` without an isolated `HOME` or container risks mutating `~/.npmrc`, `~/.ssh`, or global caches via lifecycle scripts.
- Leaving GitHub Actions `permissions:` undeclared on older repositories defaults to overly broad read-write tokens; flag missing `permissions:` blocks explicitly.
- Treating `USER root` in a final `Dockerfile` stage as harmless when the container mounts host volumes or runs untrusted inputs.

## Verify

1. Confirm `_sandbox/scans/<owner>__<repo>/token_map.json` and Skip List were consulted first.
2. Confirm `repos/<owner>__<repo>/teardown.md` cites `file:line` evidence for lockfiles, lifecycle scripts (`--ignore-scripts` / isolation guidance), CI permissions/OIDC, Docker `ARG`/`ENV`, and non-root users (or `n/a`).
3. Confirm any `install-audit` handoff notes explicitly state whether `--ignore-scripts` and isolated `HOME`/container wrapping are required.
4. Confirm skill/agent candidates are listed and zero install commands were run.
