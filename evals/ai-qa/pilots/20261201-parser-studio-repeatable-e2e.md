# Parser Studio repeatable real-browser pilot — 2026-12-01

Product: isoc-labs/parser-studio, exact remote main and disposable checkout
`f43e9109d15de64edd35cf045c0bdd25fa9d32ac`.
Product source and existing CI unchanged. Synthetic source logs only.
Developer host dev-dratlas, unprivileged repository owner, independent
temporary checkout, Node 24.21.0, Playwright 1.64.0.
Frontend/backend locked dependency installation and actual backend build
exited 0. No existing service, customer data, permission, production or
release mutation.

## Actual local repeatability

Native spec `tests/first-time-complete-auto-journey-20261023.spec.ts`.
Same-HEAD real local HTTP backend and Multi-Pass, fresh browser and distinct
loopback ports/output directories. Product's own authored scenario was not
modified. It performs input, analysis, review, mapping, draft generation,
download of Python sender, CONF, Ruby and ZIP, new/restore local source and
checks browser errors. It is one selected mission, not the complete gate.

| Run | Native Playwright result | Wall seconds | JSON reporter duration | Download validation |
| --- | --- | ---: | ---: | --- |
| 1 | 1 expected / 0 skipped / 0 unexpected / 0 flaky; child exit 0 | 21 | 19.384 s | PASS, 6 expanded artifacts, 0 failures |
| 2 | 1 expected / 0 skipped / 0 unexpected / 0 flaky; child and outer exit 0 | 18 | 15.629 s | PASS, 6 expanded artifacts, 0 failures |

Run 1 outer managed command reported exit 1 despite explicit native child
exit 0 and full JSON PASS; a separate readback confirmed the actual spec
`ok=true`, report, downloaded files, clean checkout and no listening ports.
Do not represent the outer invocation as a clean shell PASS.
Run 2 was independently executed on distinct ports 5770–5772 and output.
Both real downloaded artifact directories passed the existing
`validate-downloaded-artifacts.ts` tool, including two pairs per report
(one duplicate pair from the ZIP, one unique fragment), no synthetic pairs.
The tool explicitly reports structure/offline checks, not Stellar import or
Syslog indexing. Cleanup readback found no listening fixture ports on
5760–5762 or 5770–5772. Git tracked state remained clean.

Reporter digests:
- run 1: 4b1c2a520d2053a911a4cf870e4bdf26d36eff67a08c079f896bcc8adf8b523f
- run 2: ef8b7bca7b6f536daee09d2498b97c4f1e86e978b8ab498a75f85b343f476d6f

## Existing current-main CI (read back, not rerun)

[Quality run 46168044575](https://github.com/isoc-labs/parser-studio/actions/runs/46168044575)
completed SUCCESS at the same exact product SHA. Actual job/step API readback:
six Chromium catalogue shards SUCCESS, web-quality SUCCESS,
native-isolated-synthetic SUCCESS, ruby24-fluentd-udp-reception SUCCESS
(real UDP 6801 through Fluentd 1.7.4 on Ruby 2.4.9),
release-eligibility SUCCESS (mandatory browser journey census, downloaded
Ruby/CONF offline target structure and golden vendor logs with downloaded Ruby
executed on Ruby 2.4.9). All ten jobs succeeded. The UDP job verifies its own
fixed synthetic fixture; it does not prove these two local browser downloads
were ingested into Stellar Cyber. No live Stellar target import or fresh
Fluentd execution on the local host claimed.

## Scope and next step

This independently verifies that a substantial deterministic native pipeline
already exists. Avoid replacing or repeating it. Use its existing CI evidence
and review scope/expectations, coverage and genuine target integration
separately. The reusable report checker is only for products lacking
equivalent native inventory checks. No formal Full User E2E, Surface
Reconciliation, real external ChatGPT provider, or release PASS is claimed
under current policy. This is not a benchmark versus AI_DIRECT; no speedup or
defect yield improvement claimed from these two executions.
