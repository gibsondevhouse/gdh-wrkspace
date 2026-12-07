# knowledge/infrastructure/

Hosting, DNS, SSL, CI, drives and machines: the physical and hosted layer.

## Belongs here

- DNS, subdomains, SSL and proxy behavior.
- Pre-launch isolation and coming-soon patterns.
- Working from a USB drive across operating systems.
- Local model runtimes sharing weights.
- CI and deployment plumbing.

## Does not belong here

- Anything naming one of your own projects, a client, or a private host. Pattern here, instance in `private/projects/`.
- Notes about a person. Those go in `private/people/`.

## Documents

- [Subdomains, wildcards and Cloudflare SSL](subdomains-and-cloudflare-ssl.md) — What subdomains are called, how many you get, and why free Universal SSL covers one level only.
- [Coming-soon page and subdomains](coming-soon-page-and-subdomains.md) — Launch a placeholder on the root domain today and cut over to the real site in seconds without touching subdomains or email.
- [Using a Mac-formatted USB-C dev drive on Windows](usbc-dev-drive-on-windows.md) — Why Windows cannot read an APFS drive, the four realistic options, and what breaks even when the filesystem is solved.
- [Two-machine workspace discipline](two-machine-workspace-discipline.md) — The pull-write-push habits and exFAT/Windows fixes that keep two clones of one repo byte-identical.

## Adding a document

```
python tools/new.py guide infrastructure "<Title>"
```

Kinds: `guide`, `standard`, `checklist`, `runbook`, `reference`. See `docs/conventions.md`.
