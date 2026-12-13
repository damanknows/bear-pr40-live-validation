# Independent Live Integration Validation Report — BEAR PR #40 (`e6e322d`)

- **Upstream PR:** https://github.com/ossf/wg-bear/pull/40
- **Implementation Under Test:** Charan (`https://github.com/charantejguniganti/wg-bear`, branch `feature/depth-stratified-risk`)
- **Verified Commit SHA:** `e6e322d537c00ca1d0fdfc55d62ed509087bc4ba`
- **Validation Author:** Daman (`@damanknows`)
- **Validation Verdict:** **PASS**

---

## Executive Summary

Commit `e6e322d537c00ca1d0fdfc55d62ed509087bc4ba` was independently checked out into an isolated temporary clone and evaluated across its full offline test suite, live `https://api.osv.dev/v1/querybatch` requests, real 6-page OSV server-issued pagination, controlled continuation failure isolation (`HTTP 503` after real Page 1), and isolated PostgreSQL 16-backed GUAC `v1.1.0` ingestion, GraphQL read-back, and API-container recreation.

All **148** offline tests (`30` in `test_guac.py` + `118` in `test_pilot.py`), real 6-page OSV pagination (`5,849` unique advisories), continuation-failure isolation (`incomplete`, Page-1 provenance preserved on `evidence` and `advisory_evidence`), GUAC `v1.1.0` ingestion (`verified: true`, `2/2` `CertifyVuln` attestations), GraphQL provenance read-back (`documentRef`, `timeScanned`), and persistence across `graphql` container recreation passed. Non-blocking implementation and reproducibility observations are recorded below and in [LIMITATIONS.md](../LIMITATIONS.md).

---

## Validation Matrix

| Dimension | Outcome | Key Evidence |
|---|---|---|
| Target Commit & Isolation | **PASS** | `git rev-parse HEAD` verified `e6e322d537c00ca1d0fdfc55d62ed509087bc4ba` on `feature/depth-stratified-risk`. |
| Offline Suite & Static Checks | **PASS** | `148` tests (`30` `test_guac.py` + `118` `test_pilot.py`) passed in `0.152s`; `compileall` and `git diff --check` exited `0` ([offline-test-results.txt](offline-test-results.txt)). |
| Live OSV Basic API (`Section 3A`) | **PASS** | `4/4` `purl`-mode and `3/3` `package_keys`-mode queries returned `HTTP 200` (`status: "ok"`, `requests@2.25.0`: `8`, `lodash@4.17.15`: `5`, `express@4.17.1`: `2`, `jackson-databind@2.9.8`: `60`). |
| Live OSV Pagination (`Section 3B`) | **PASS** | `pkg:deb/debian/chromium@90.0.4430.212-1` + `pkg:pypi/requests@2.25.0` completed `6` `HTTP 200` rounds totaling `5,849` unique sorted advisories mapped to exact page SHA-256 digests ([osv-live-pagination-report.md](osv-live-pagination-report.md)). |
| Continuation Failure Isolation (`Section 3C`) | **PASS** | Real OSV Page 1 (`HTTP 200`, `46ec785a...`, `1000` advisories, real 271-char `next_page_token`) + test-only injected Page 2 `HTTP 503` (`a304e227...`) yielded `status: "incomplete"`, `evidence` and all `1000` `advisory_evidence` entries anchored to `46ec785a...`, sibling `requests` `ok` (`8` advisories), and terminal `503` recorded in `page_evidence[-1]` ([osv-continuation-failure-report.md](osv-continuation-failure-report.md)). |
| Live GUAC v1.1.0 + PostgreSQL Ingestion (`Section 4B`) | **PASS** | Unmodified `guac.py` + `guacone v1.1.0` ingested real `e6e322d`-produced `incomplete` OSV output for disposable `pkg:npm/bear-provenance-integ@1.0.0` (`2` advisories across real Page 1 & Page 2 + injected Page 3 `503`), `verification.json` `verified: true` ([guac-verification.json](evidence/guac-verification.json)). |
| GUAC GraphQL Provenance Read-Back (`Section 4C`) | **PASS** | Queried `CertifyVuln.metadata`: `debian-cve-2021-30521` returned Page 1 `timeScanned` (`2026-12-13T20:30:54.004217Z`) and `documentRef` (`sha256:46ec785a...`); `debian-cve-2024-6989` returned Page 2 `timeScanned` (`2026-12-13T20:31:00.067096Z`) and `documentRef` (`sha256:e2adfdbdea...`); failed Page 3 digest (`e3589d94...`) absent ([guac_readback_before_restart.json](evidence/guac_readback_before_restart.json)). |
| GUAC Persistence Across API Restart (`Section 4D`) | **PASS** | Recreated `guac-e6e322d-val-graphql-1` keeping `postgres:16` volume; GraphQL read-back matched pre-restart output byte-for-byte ([guac_readback_after_restart.json](evidence/guac_readback_after_restart.json)), and `psql` confirmed 2 matching rows in `certify_vulns` ([guac-persistence-report.md](guac-persistence-report.md)). |

---

## Code Review Observations (`Section 5`)

1. **`page_evidence` mixes successful and failed continuation responses (`pilot.py:1902, 1909–1918`):** On continuation failures, `_partial_osv_record()` appends the terminal failed `next_resp["evidence"]` to `page_evidence` instead of separating failures into a dedicated field (`continuation_error`). When `seen_ids` is empty (`status: "unknown"`, `pilot.py:1820–1826`), primary `evidence` remains on Page 1 `200` while the failure lives solely in `page_evidence[-1]`.
2. **Built-in `guac.py` verification omits `metadata` readback (`guac.py:635–636`):** `guac.py` checks `package` and `vulnerability` IDs on `CertifyVuln` without reading back `metadata { timeScanned documentRef }`. External GraphQL read-back in Section 4C closed this gap.
3. **`guac.py` ecosystem scope (`guac.py:440`):** `_valid_package_key()` restricts GUAC ingestion keys to `"PYPI"` and `"NPM"`, so Debian-origin real OSV evidence was tested through a synthetic `npm` coordinate (`pkg:npm/bear-provenance-integ@1.0.0`).
4. **Duplicate advisories across pages (`pilot.py:1922`):** `setdefault()` keeps first-seen successful page provenance deterministically.
5. **Stale checked-in `example/analysis.json` vs `analyze_dataset()` output:** `pilot.py analyze` on `example/dataset.json` emits expanded `coverage` and `source_mappings` metadata introduced in `9b0237c`, differing from checked-in `example/analysis.json`. Also, 4 mocked `HTTPError` tests in `test_pilot.py` emit non-fatal Python 3.14 `ResourceWarning`s.
