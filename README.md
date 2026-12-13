# Independent Live Integration Validation of BEAR PR #40

This repository documents independently developed and executed live integration validation of the BEAR implementation in OSSF/wg-bear PR #40, targeting commit `e6e322d537c00ca1d0fdfc55d62ed509087bc4ba`. The work validates real OSV API pagination, continuation-failure behavior, advisory evidence provenance, and GUAC persistence.

---

## Attribution & Scope Statement

- **Implementation:** Charan's BEAR PR #40 ([`ossf/wg-bear#40`](https://github.com/ossf/wg-bear/pull/40), fork [`charantejguniganti/wg-bear`](https://github.com/charantejguniganti/wg-bear/tree/feature/depth-stratified-risk), commit [`e6e322d537c00ca1d0fdfc55d62ed509087bc4ba`](https://github.com/charantejguniganti/wg-bear/commit/e6e322d537c00ca1d0fdfc55d62ed509087bc4ba)).
- **Independent validation, test harness, evidence collection and reporting:** Daman ([@damanknows](https://github.com/damanknows)).

> This repository validates Charan's target commit `e6e322d537c00ca1d0fdfc55d62ed509087bc4ba` and does **not** claim authorship of that underlying BEAR implementation. No upstream source files from `ossf/wg-bear` were modified or bundled into this repository.

---

## Validation Architecture & Methodology

Validation ran against a clean detached clone of `e6e322d537c00ca1d0fdfc55d62ed509087bc4ba` across four progressive layers (see [VALIDATION-METHODOLOGY.md](VALIDATION-METHODOLOGY.md) for full details):

1. **Offline Regression & Static Suite:** Unmodified `unittest` discovery (`test_pilot.py`, `test_guac.py`), bytecode compilation (`compileall`), `git diff --check`, and `example/` analysis replay.
2. **Real OSV `/v1/querybatch` API & Live Pagination (`scripts/validate_e6e322d_osv.py`):** Live queries across PyPI, npm, Maven, and multi-page Debian coordinates using `pilot.HTTP` and `pilot.fetch_osv_batches()`.
3. **Real Page 1 + Controlled Continuation Failure (`scripts/validate_e6e322d_osv.py`):** Real Page 1 request returning server-issued advisories and a continuation token, paired with a test-only `HTTP 503` injected strictly on the continuation request.
4. **PostgreSQL-Backed GUAC `v1.1.0` Ingestion & Restart Persistence (`scripts/prepare_e6e322d_guac_run.py` + unmodified `guac.py`):** Official GUAC `v1.1.0` Docker Compose + PostgreSQL 16 stack with `guacone v1.1.0` ingestion, GraphQL `CertifyVuln.metadata` read-back, and `graphql` API container recreation preserving the PostgreSQL volume.

---

## Results Summary (`PASS`)

Machine-readable summary: [`reports/integration-results.json`](reports/integration-results.json)

| Check | Outcome | Observed Evidence | Report / Artifact |
|---|---|---|---|
| Offline Unit Suite & Static Checks | **PASS** | `148/148` passed (`30` `test_guac.py`, `118` `test_pilot.py`, `0.152s`); `compileall` and `git diff --check` exited `0` | [`reports/offline-test-results.txt`](reports/offline-test-results.txt) |
| Live OSV Smoke (`Section 3A`) | **PASS** | `4/4` `purl` queries (`HTTP 200`, `sha256: c9b3d125...`) & `3/3` `package_keys` queries (`HTTP 200`, `sha256: efc42eee...`) returned `status: "ok"` | [`reports/osv-live-pagination-report.md`](reports/osv-live-pagination-report.md) |
| Real Server-Issued OSV Pagination (`Section 3B`) | **PASS** | `pkg:deb/debian/chromium@90.0.4430.212-1` completed `6` HTTP `200` pages (`5,849` sorted unique advisories, `1000+1000+1000+1000+1000+849` mapped per page SHA-256); sibling `pkg:pypi/requests@2.25.0` finished on Round 1 | [`reports/osv-live-pagination-report.md`](reports/osv-live-pagination-report.md) |
| Continuation Failure Isolation (`Section 3C`) | **PASS** | Real Page 1 (`HTTP 200`, `46ec785a...`, `1,000` advisories) + injected Page 2 `HTTP 503` (`a304e227...`) yielded `status: "incomplete"`; `evidence` & all `1,000` `advisory_evidence` entries point only to `46ec785a...`; sibling `requests` `ok` (`8`) | [`reports/osv-continuation-failure-report.md`](reports/osv-continuation-failure-report.md) |
| GUAC `v1.1.0` + Postgres 16 Ingestion (`Section 4B`) | **PASS** | Unmodified `guac.py` + `guacone v1.1.0` ingested real Page 1 & Page 2 OSV metadata (`pkg:npm/bear-provenance-integ@1.0.0`, `2` advisories); `verification.json` `verified: true` | [`reports/guac-persistence-report.md`](reports/guac-persistence-report.md) |
| GraphQL Provenance Read-Back (`Section 4C`) | **PASS** | `CertifyVuln.metadata` persisted distinct `timeScanned` and `documentRef` per advisory (`46ec785a...` @ `20:30:54Z` vs `e2adfdbdea...` @ `20:31:00Z`), zero failed Page 3 (`e3589d94...`) attribution | [`reports/evidence/guac_readback_before_restart.json`](reports/evidence/guac_readback_before_restart.json) |
| Persistence Across API Container Recreation (`Section 4D`) | **PASS** | Pre/post `graphql` recreation JSON identical (`diff -u` exit `0`); `psql` confirmed `2` persisted rows in `certify_vulns` | [`reports/evidence/guac_readback_after_restart.json`](reports/evidence/guac_readback_after_restart.json) |

---

## Reports, Scripts & Evidence

- **Primary Reports:**
  - [`reports/validation-report.md`](reports/validation-report.md) — Executive summary, validation matrix, and Section 5 code review notes
  - [`reports/offline-test-results.txt`](reports/offline-test-results.txt) — Complete `unittest` (`148/148`), `compileall`, `git diff --check`, and `example/` replay logs
  - [`reports/osv-live-pagination-report.md`](reports/osv-live-pagination-report.md) — Live OSV smoke and 6-page pagination hashes & advisory distributions
  - [`reports/osv-continuation-failure-report.md`](reports/osv-continuation-failure-report.md) — Real Page 1 + injected continuation `HTTP 503` provenance findings
  - [`reports/guac-persistence-report.md`](reports/guac-persistence-report.md) — Isolated GUAC `v1.1.0` + PostgreSQL 16 ingestion, read-back, and restart verification
  - [`reports/integration-results.json`](reports/integration-results.json) — Structured verdict and status summary
  - [`reports/environment.txt`](reports/environment.txt) — OS, Python, Docker, Compose, pinned image tags, and executed commands
- **Evidence Harness Scripts (non-mocked integration runners, see [LIMITATIONS.md](LIMITATIONS.md)):**
  - [`scripts/validate_e6e322d_osv.py`](scripts/validate_e6e322d_osv.py)
  - [`scripts/prepare_e6e322d_guac_run.py`](scripts/prepare_e6e322d_guac_run.py)
- **Sanitized Evidence Artifacts & Checksums:**
  - [`reports/evidence/osv_live_capture.json`](reports/evidence/osv_live_capture.json)
  - [`reports/evidence/guac-verification.json`](reports/evidence/guac-verification.json)
  - [`reports/evidence/guac_readback_before_restart.json`](reports/evidence/guac_readback_before_restart.json)
  - [`reports/evidence/guac_readback_after_restart.json`](reports/evidence/guac_readback_after_restart.json)
  - [`reports/evidence/guac_graphql.log`](reports/evidence/guac_graphql.log)
  - [`SHA256SUMS`](SHA256SUMS) — SHA-256 verification manifest for all published reports, scripts, and evidence files

---

## Reproduction Instructions

> **Note:** No private API tokens or credentials are required. Live OSV vulnerability counts and `next_page_token` pagination boundaries evolve over time as advisories are added upstream, so `scripts/validate_e6e322d_osv.py` and `scripts/prepare_e6e322d_guac_run.py` are evidence-generation/integration harnesses rather than static offline regression tests.

### Environment Requirements
- Python `3.11+` (tested on `Python 3.14.10`, `Linux x86_64`) — standard library only
- Git
- Docker & Docker Compose (tested on Docker `29.10.1`, Compose `5.8.1`) + official GUAC `v1.1.0` release assets (`guac-postgres-compose.yaml`, `guacone-linux-amd64`, verified against `guac_checksums.txt`)
- Outbound HTTPS access to `https://api.osv.dev` and GitHub releases for live steps

### 1. Checkout Exact Target Commit & Verify Checksums
```bash
git clone --branch feature/depth-stratified-risk https://github.com/charantejguniganti/wg-bear.git ./wg-bear-target
git -C ./wg-bear-target checkout e6e322d537c00ca1d0fdfc55d62ed509087bc4ba
git -C ./wg-bear-target rev-parse HEAD  # must equal e6e322d537c00ca1d0fdfc55d62ed509087bc4ba

sha256sum -c SHA256SUMS
```

### 2. Rerun Offline Suite
```bash
cd ./wg-bear-target
python3 -m unittest discover -s research/inherited-risk -p "test_*.py" -v
python3 -m compileall -q research/inherited-risk
git diff --check
```

### 3. Rerun Live OSV Integration (`scripts/validate_e6e322d_osv.py`)
```bash
python3 scripts/validate_e6e322d_osv.py \
  --bear-repo ./wg-bear-target \
  --output-dir ./osv-out \
  --http-cache-dir ./osv-cache
```

### 4. Rerun Isolated GUAC `v1.1.0` + PostgreSQL 16 Test
```bash
# 1. Obtain official GUAC v1.1.0 release assets in an isolated directory:
mkdir -p ./guac-v1.1.0/blobstore ./guac-v1.1.0/postgres-data
cd ./guac-v1.1.0
gh release download v1.1.0 --repo guacsec/guac \
  --pattern guac-postgres-compose.yaml \
  --pattern guacone-linux-amd64 \
  --pattern guac_checksums.txt
grep -E 'guacone-linux-amd64$|guac-postgres-compose.yaml$' guac_checksums.txt | sha256sum -c -
chmod +x guacone-linux-amd64
docker compose -p guac-e6e322d-val -f guac-postgres-compose.yaml up -d

# 2. Generate disposable dataset from real OSV Page 1 & Page 2 + injected Page 3 503, then ingest:
python3 ../scripts/prepare_e6e322d_guac_run.py \
  --bear-repo ../wg-bear-target \
  --run-dir ./run \
  --http-cache-dir ../osv-cache/3b_pagination
python3 ../wg-bear-target/research/inherited-risk/guac.py \
  --run ./run \
  --endpoint http://127.0.0.1:8080/query \
  --guacone ./guacone-linux-amd64

# 3. Read back CertifyVuln metadata, recreate graphql container, and verify persistence:
curl -sS http://127.0.0.1:8080/query -H 'Content-Type: application/json' \
  --data '{"query":"{ CertifyVuln(certifyVulnSpec: {}) { id package { namespaces { names { versions { purl } } } } vulnerability { vulnerabilityIDs { vulnerabilityID } } metadata { timeScanned origin collector documentRef } } }"}' \
  > ./before.json
docker compose -p guac-e6e322d-val -f guac-postgres-compose.yaml up -d --force-recreate --no-deps --wait graphql
# Re-run curl into ./after.json, diff -u ./before.json ./after.json, then:
docker compose -p guac-e6e322d-val -f guac-postgres-compose.yaml down
```

---

## Known Limitations

Summary of documented constraints (full discussion in [LIMITATIONS.md](LIMITATIONS.md)):

1. **Synthetic `npm` Package Coordinate for GUAC Ingestion:** `guac.py` validates `"PYPI"` and `"NPM"` package keys, so real Debian-origin OSV Page 1 & Page 2 evidence (`pkg:deb/debian/chromium@90.0.4430.212-1`) was attached to synthetic `pkg:npm/bear-provenance-integ@1.0.0` rather than claiming native Debian ingestion.
2. **Failed Continuation Stored in `page_evidence`:** Target commit `e6e322d` records failed continuation response metadata at the end of `page_evidence` rather than using a separate `continuation_error` key.
3. **Example Replay Schema Difference:** Checked-in `research/inherited-risk/example/analysis.json` lacks newer `source_mappings` and expanded `coverage` fields added in `9b0237c`, causing `diff -u` differences on replay.
4. **Test-Only `HTTP 503` Fault Injection:** Continuation failure testing intercepted only the second request after a real server-issued OSV Page 1 + token response.
