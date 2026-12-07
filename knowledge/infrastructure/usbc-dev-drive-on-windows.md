---
title: Using a Mac-formatted USB-C dev drive on Windows
kind: guide
status: current
created: 2026-12-05
updated: 2026-12-07
sources:
  - "shinjuterasu/infrastructure/usbc-dev-drive-on-windows.md"
tags: [drives, apfs, exfat, windows, macos, usb]
---

# Using a Mac-formatted USB-C dev drive on Windows

**Short answer: not as it is formatted.** A dev drive set up on a Mac is usually a single APFS volume, and Windows has no APFS support of its own. Windows sees the hardware, sees an unreadable partition, and offers to format it. Reading it on Windows requires either a third-party APFS driver or restructuring the drive.

**APFS** (Apple File System) is the filesystem macOS formats drives with by default. **exFAT** is the lowest-common-denominator filesystem both macOS and Windows read and write natively.

## What the drive actually is

Inspect it on the Mac first (`diskutil info /Volumes/<drive>`, `diskutil list diskN`). The shape you will typically find:

| Property | Typical value |
| --- | --- |
| Volume | one APFS volume, case-**insensitive** |
| Size | a 1 TB-class USB SSD, mostly free |
| Structure | one APFS container on one physical store, one volume inside it |
| Encryption | none (no FileVault, not sealed, not locked) |
| Bus / ownership | USB external, `Owners: Disabled` |
| Mac-only overhead | `Containers`, `Caches`, `.Spotlight-V100`, `.Trashes`, `.fseventsd`, `.DocumentRevisions-V100` |

Practical consequence: the whole drive is one filesystem. There is no second partition a Windows machine could already read.

## Why Windows cannot just open it

- **APFS is Apple-only.** Windows ships NTFS/FAT32/exFAT drivers; APFS is not among them. Disk Management shows the disk with an unknown / `Apple APFS` partition and no drive letter.
- **The "you need to format this disk" prompt is a trap.** Accepting it, or clicking *Initialize Disk*, destroys the volume. Decline it, every time.
- **`Owners: Disabled` and case-insensitivity are fine** in themselves; the blocker is purely the filesystem, not permissions or the connector. Any USB-C or USB-A (with adapter) Windows machine will recognise the hardware.

## The four realistic options

### 1. Keep APFS and mount it with a Windows driver (no restructuring)

Paid, read/write APFS drivers for Windows exist and are mature enough for normal Explorer use:

- **OWC MacDrive**: read/write for APFS, HFS+, encrypted APFS, Apple RAID. Trial available. Does **not** support ARM-based Windows.
- **Paragon APFS for Windows**: read/write for standard APFS volumes, trial available; now bundled into their "macOS File Systems for Windows" line.
- **Free/beta options** (`winapfs` on WinFsp, `FerryFS` public beta) exist, but do not point them at the only copy of your working tree; write support there is experimental.

Trade-offs: a per-machine licence, some overhead, and a kernel-level filesystem driver on a machine you may not control. Fine for occasional "pull a file off the drive" trips; weak as a daily workflow.

### 2. Add a second exFAT partition for shared files (recommended if Windows is recurring)

Keep the dev tree on APFS and carve out a shared slice both OSes read and write natively:

1. Back up first (tens of GB is about an hour over USB; `rsync` or `tar` to the Mac's internal disk or another drive).
2. Shrink the APFS container by the amount you want to share, for example 200 GB on a 1 TB drive:
   `diskutil apfs resizeContainer diskN 788g` (leave headroom; the container reports in bytes if you prefer).
3. In Disk Utility -> *Partition* on the **outer** disk, add an exFAT partition in the freed space.
4. Name it something like `shared`, and keep only portable payloads there: source without `node_modules`, documents, media, installers, archives.

This is the only arrangement where both machines get native read/write with nothing installed.

### 3. Reformat the whole drive to exFAT

Simplest to reason about, worst for the dev workload. You lose APFS snapshots and clones and any Time Machine use, exFAT has no journaling and no permissions, and a dirty unplug can take the directory with it. On a mostly empty 1 TB drive you would also be trading a good filesystem for a mediocre one across the whole disk. Only worth it if the drive's job changes to "shuttle files between machines".

### 4. Do not move the disk; move the code

The drive's purpose is usually to keep a small-SSD laptop from filling up. A Windows machine gets the same benefit without touching the format: push to a git remote and clone on the Windows side. `git`, Tailscale/SMB to the Mac, or a synced folder all beat a portable APFS volume for cross-OS work. See [Repo baseline](../process/repo-baseline.md) for what belongs in a repo versus what stays local.

## What breaks on Windows even if the filesystem is solved

These are OS-bound artifacts, not filesystem problems:

- **`node_modules` and `.pnpm-store`**: native binaries (`esbuild`, `rollup`, `sharp`, `better-sqlite3`) are per-platform. Delete and reinstall on the other OS; never copy them across.
- **`Containers` and `Caches`**: macOS / container-runtime state. Meaningless and unusable on Windows.
- **Model files**: fine to read if they are plain files, but any inference tooling around them is per-OS.
- **Executable bits and symlinks**: exFAT has neither. Git will report spurious mode changes; symlinks in `node_modules/.bin` become plain files.
- **Path length**: Windows still trips the 260-character limit by default. Deep `node_modules` trees under a long drive path will break builds unless `LongPathsEnabled` is set.
- **Case-insensitivity on the Mac side**: already the case on a default APFS volume, so git case-only renames need `git mv` through a temp name on either OS.

## Safety rules if you plug it into a Windows box

1. **Never accept "Format disk" or "Initialize disk".** Cancel, then open Disk Management only to look.
2. **Install the driver before plugging in the drive**, so Windows never gets a chance to offer to "fix" the volume.
3. **Eject / safely remove** on Windows before unplugging. APFS on a third-party driver has no crash-protection guarantee.
4. **Have a second copy of anything that matters** before the first Windows mount. A knowledge base or working repo whose only other copy is a git remote has no redundancy beyond that remote.
5. Do not enable BitLocker To Go or any Windows encryption feature on this disk.

## Quick reference

- **As formatted:** one APFS volume, no encryption -> **Windows cannot read it natively**.
- **Cheapest path to reading it:** MacDrive or Paragon APFS for Windows on the Windows machine.
- **Best long-term path:** keep APFS, add a 100 to 200 GB exFAT partition for cross-machine files, and move code via git rather than by carrying the disk.
- **Never:** let Windows format or initialize the disk.

## See also

- [Two-machine workspace discipline](two-machine-workspace-discipline.md)
