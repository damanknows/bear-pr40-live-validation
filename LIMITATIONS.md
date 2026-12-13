# Known Limitations & Scope Boundaries

This document transparently records methodological boundaries, implementation caveats, and reproducibility observations identified while validating `ossf/wg-bear` PR #40 at commit `e6e322d537c00ca1d0fdfc55d62ed509087bc4ba`.

---

## 1. Synthetic `npm` Coordinate Used for GUAC Ingestion (Debian Not Natively Supported in `guac.py`)

- `_valid_package_key()` in `research/inherited-risk/guac.py` (`line 440`) restricts accepted package ecosystems to `"PYPI"` and `"NPM"` (`guac_package_input()` maps only `PYPI` and `NPM`).
- Because multi-page server pagination in Section 3B came from `pkg:deb/debian/chromium@90.0.4430.212-1`, end-to-end GUAC `v1.1.0` persistence testing attached the real Page 1 & Page 2 OSV response digests, timestamps, and advisory IDs (`DEBIAN-CVE-2021-30521`, `DEBIAN-CVE-2024-6989`) produced by `e6e322d`'s `fetch_osv_batches()` onto a synthetic npm coordinate (`pkg:npm/bear-provenance-integ@1.0.0`).
- This choice both satisfied `guac.py`'s key validator and prevented Compose's background `osv-certifier` from querying or mutating a real npm package during the persistence check. Native Debian package ingestion in GUAC is **not** claimed validated.

## 2. Failed Continuation Metadata Stored Inside `page_evidence` (`pilot.py`)

- In commit `e6e322d`, `_partial_osv_record()` (`pilot.py:1810–1826`) and `fetch_osv_batches()` (`pilot.py:1902, 1909–1918`) preserve successful primary evidence (`evidence = last_ok_evidence`) and per-advisory valid page attribution (`advisory_evidence`), **while appending the terminal failed continuation response directly to `page_evidence`**.
- Commit `e6e322d` does **not** use a separate `continuation_error` field (unlike earlier work in `damanknows/wg-bear#4` / `a357bb6`). Consequently:
  - `page_evidence` in `e6e322d` represents *attempted* OSV pages (`[Page 1 200, ..., terminal Page N error]`) rather than strictly *successful* pages.
  - When Page 1 returns empty `vulns` + `next_page_token` and Page 2 fails (`status: "unknown"`, `pilot.py:1820–1826`), primary `evidence` still points to Page 1 (`HTTP 200`) and the failure telemetry resides exclusively in `page_evidence[-1]`.
  - Downstream `guac.py` uses `advisory_evidence[advisory]` (not `page_evidence`) when `"advisory_evidence" in osv or "page_evidence" in osv`, failing closed on missing keys, so failed continuation metadata in `page_evidence[-1]` was not attributed to `CertifyVuln` records.

## 3. Reproducibility Divergence on Checked-In `example/analysis.json`

- Re-running `python3 research/inherited-risk/pilot.py analyze --run <copy of research/inherited-risk/example>` on commit `e6e322d` exited `0`, but `diff -u` against checked-in `research/inherited-risk/example/analysis.json` showed differences (recorded in [`reports/offline-test-results.txt`](reports/offline-test-results.txt)).
- Specifically, `analyze_dataset()` in `e6e322d` emits newer `source_mappings` and expanded `coverage` structures introduced in commit `9b0237c`, while checked-in `example/analysis.json` still reflects an older output schema.

## 4. Test-Only Fault Injection for Continuation Failure (`HTTP 503`)

- Live OSV endpoints were healthy throughout validation on `2026-12-13` and returned `HTTP 200` across all 6 real pages.
- To deterministically test continuation failure isolation with a real server-issued `next_page_token` (`Section 3C` and Page 3 of `Section 4B`), the test wrapper injected a synthetic `HTTP 503` response strictly on the continuation request carrying `page_token`, without touching or faking the real `HTTP 200` first-page response(s).

## 5. Additional Code-Level & Operational Caveats

- **Built-in `guac.py` post-ingest check (`guac.py:635–636`):** `guac.py` verifies persisted `(package, vulnerabilityID)` pairs on `CertifyVuln` via GraphQL without itself reading back `metadata { timeScanned documentRef }`. Those metadata fields were verified externally in Section 4C/4D.
- **Unittest `ResourceWarning`s:** `test_pilot.py` emits 4 non-fatal `ResourceWarning`s (`Implicitly cleaning up <HTTPError ...>`) under Python 3.14; all `148` assertions still pass cleanly.
- **Live API drift & script purpose:** Live OSV vulnerability counts and token boundaries change over time as advisories are updated upstream. `scripts/validate_e6e322d_osv.py` and `scripts/prepare_e6e322d_guac_run.py` are non-mocked integration/evidence-generation scripts rather than static deterministic unit tests.
