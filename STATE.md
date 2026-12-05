# undervisited-radar — STATE (gc22 entry, Variant B)

Race: u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4 ($500)
Repo: github.com/jefriidan15/undervisited-radar-gc22 (public, created Dec 5)
Owner wallet: JR782RiBv2bdGFHuUzwhjPuWHxsURxcPVezBQyTR91H
About: homepage = race URL, topic = makefun (set via gh repo edit)

## Commits
- Code commit (main.py, LICENSE, README.md, .makefun/owner.json):
  6b07c3091358a9d826f00526100ce70b9d581468
- STATE.md commit: (see git log; pushed after this file was written)

## Dev scores (kit checker, per case)
- ex1: 1.0000 — output exactly ["g114"]
- p01 0.0000, p02 0.2346, p03 0.4693, p04 0.3392, p05 0.3392, p06 0.1374,
  p07 0.2090, p08 0.7728, p09 0.2618, p10 1.0000, p11 1.0000, p12 1.0000
- grade-local (--driver process): 44/100, 6/13 tests passed
  (ex1, p03, p08, p10, p11, p12 pass at bar 0.4)
- L1 regrade: reproduced byte for byte

## Determinism
All 13 cases run twice; outputs byte-identical (cmp clean on every case).

## Secret gate (Dec 5, 2026)
- Exact-value scan vs westi API key file + keypair-3 values: 0 files hit
- Generic secret-pattern grep (sk-, AKIA, BEGIN PRIVATE KEY, api-key
  assignments, ghp_, xox*, JWT): 0 lines hit
- Long-token / digit-run audit: only the public bounty URL and the public
  owner wallet appear; 0 digit runs >= 12 chars in either repo
- Result: CLEAN (VM-side scan only)
- NOTE: the gc22 keypair lives on the VPS (/root/makefun-keypair.json),
  not the VM — coordinator scans this repo against it before submitting.

## Notes
- main.py written from ALGORITHM_SPEC.md only (Variant B, 19 features);
  never copied to/from the westi entry (different feature set + weights).
  Outputs differ from Variant A (e.g. p02 pick order differs).
- grade-local ran via a ~/bin/python3.13 -> python3 (3.12.3) shim: this VM
  has no Python 3.13 binary. Entry uses stdlib only (math/json/sys/os),
  no 3.13-specific features; per-case checker scores matched the spec
  exactly, and the server grades in the pinned python3.13 image.
- NOT bundled, NOT submitted — coordinator's step.

## REBUILD (Dec 5, 2026, sealed-recording session)

Reason: the first main.py was authored before the `makefun record` session
started, so its transcripts could not be submitted (race is STRICT
transcripts). The old main.py was DELETED UNREAD and a fresh main.py was
re-authored from ALGORITHM_SPEC.md only (Variant B, 19 features) inside the
live recording session, in 2 write messages.

- Rebuild commit: e3221fae19ae6a8f9a305c116cac0ad44adaf020
- Dev scores (kit checker, per case, rebuilt main.py):
  - ex1: 1.0000 — output exactly ["g114"]
  - p01 0.0000, p02 0.2346, p03 0.4693, p04 0.3392, p05 0.3392, p06 0.1374,
    p07 0.2090, p08 0.7728, p09 0.2618, p10 1.0000, p11 1.0000, p12 1.0000
  - grade-local (--driver process, python3.13 shim): 44/100, 6/13 tests passed
    (ex1, p03, p08, p10, p11, p12 pass at bar 0.4); L1 regrade reproduced
    byte for byte. Matches the spec's Variant B expectations exactly.
- Determinism: all 13 cases run twice; outputs byte-identical (cmp clean).
- Secret gate (rebuilt tree):
  - Exact-value scan vs westi API key file: 0 hits (after remediation)
  - Keypair-3 scan incl. derived hex/base58 encodings of the 64-byte list: 0 hits
  - Generic secret-pattern grep: 1 match, VERIFIED FALSE POSITIVE — the
    literal words "BEGIN PRIVATE KEY" in this file's own prose (line 26,
    listing the grep patterns); no key material present.
  - REMEDIATION during this rebuild: two untracked scratch files in work/
    contained secret material and were MOVED OUT of the repo (preserved at
    /tmp/ur-gc22/quarantine/, NOT deleted, NOT committed): redact-secrets.txt
    (westi key value) and prompt-declared.txt (keypair-3 derived encoding).
    Re-scan after the move: 0 exact-value hits, 0 derived-encoding hits.
    work/ now holds only muse-usage.jsonl (untracked, not committed).
  - Result: CLEAN (VM-side scan only)
  - NOTE: the gc22 keypair lives on the VPS (/root/makefun-keypair.json),
    not the VM — coordinator scans this repo against it before submitting.
- About verified still set: homepage = race URL, topic = makefun.
- NOT bundled, NOT submitted — coordinator's step.

## REBUILD-2 (Dec 5, 2026 — second rebuild, sealed recording session)

- The first gc22 rebuild's recording witnessed nothing (recorder still in its
  startup scan), so its transcripts cannot be submitted. This rebuild
  re-authored main.py from ALGORITHM_SPEC.md only (Variant B, 19 features)
  inside a NEW live `makefun record` session (recording
  01a24592-7189-7467-b1f5-ee82a7221a19, fully warmed up before this session
  began). The old main.py was DELETED UNREAD and a fresh main.py was written
  in 2 write messages.
- Rebuild commit: 7463ff3 (on top of bf993e7)
- Dev scores (kit checker, per case, rebuilt main.py):
  - ex1: 1.0000 — output exactly ["g114"]
  - p01 0.0000, p02 0.2346, p03 0.4693, p04 0.3392, p05 0.3392, p06 0.1374,
    p07 0.2090, p08 0.7728, p09 0.2618, p10 1.0000, p11 1.0000, p12 1.0000
  - grade-local (--driver process, python3.13 shim -> system python3):
    44/100, 6/13 tests passed (ex1, p03, p08, p10, p11, p12 pass at bar 0.4);
    L1 regrade reproduced byte for byte. Matches the spec's Variant B
    expectations exactly.
- Determinism: all 13 cases run twice; outputs byte-identical (cmp clean).
- Secret gate (rebuilt tree, VM-side scan only):
  - Exact-value scan vs westi API key file: 0 hits
  - Keypair-3 scan incl. derived hex/base58/base64 encodings: 0 hits
  - Generic secret-pattern grep: all matches VERIFIED FALSE POSITIVES —
    "BEGIN PRIVATE KEY" x2 is this file's own prose (lines 26, 65); long
    tokens are the public race slug, the owner wallet, git SHAs, and UUID
    session/record ids in work/muse-usage.jsonl (untracked, not committed).
  - Result: CLEAN
  - NOTE: the gc22 keypair lives on the VPS (/root/makefun-keypair.json),
    not the VM — coordinator scans this repo against it before submitting.
- About verified still set: homepage = race URL, topic = makefun.
- NOT bundled, NOT submitted — coordinator's step.
