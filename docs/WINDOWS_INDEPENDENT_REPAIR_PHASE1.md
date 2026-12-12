# Independent recovery: phase 1 candidate

Scope: owner-controlled offline fixture only. A fresh trusted worker can use its
`repair` command with the exact active version profile, original package, and
independently trusted manifest SHA-256. Requires explicit confirmation and an
isolated smoke adapter. Use the existing signed-package trust and review gates;
this command is not an additional authenticity provider.

The existing update engine stages and verifies the original package in an
independent temporary managed root. Only known missing/changed files can be
restored; the intact original receipt must exactly match the staged receipt.
Unknown paths, links, wrong version, different package, pending transaction,
missing receipt and incompatible identity are rejected. No state/high-water
rewrite; previous versions and user data remain untouched. File replacement is
atomic individually; interrupted repairs can be retried with the same package.
This is not a whole-tree atomic transaction or power-loss guarantee.

CI candidate: unit regression and two compiled fixture apps. Still required:
external signed Setup integration, registered install root and launcher/worker
repair, Japanese maintenance UI, independent uninstall, pointer/receipt recovery,
legacy migration and per-app real user acceptance. No Basic sync, new license
grant, real app changes, online trust fallback or production release.
