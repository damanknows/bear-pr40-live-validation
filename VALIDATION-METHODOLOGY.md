# Validation Methodology

This document records the methodology used to independently validate `ossf/wg-bear` PR #40 at exact commit `e6e322d537c00ca1d0fdfc55d62ed509087bc4ba` without modifying upstream code or existing working trees.

## 1. Source Isolation & Verification

1. Cloned `https://github.com/charantejguniganti/wg-bear.git` (`feature/depth-stratified-risk`) into a dedicated temporary directory separate from any existing repository or working branch.
2. Verified `git rev-parse HEAD` returned `e6e322d537c00ca1d0fdfc55d62ed509087bc4ba` identically before and after all tests.
3. Left all checked-in source and fixture files unmodified (`git status --short` clean).

## 2. Offline Verification

Executed directly in the isolated checkout:
- `python3 -m unittest discover -s research/inherited-risk -p "test_*.py" -v`
- `python3 -m compileall -q research/inherited-risk`
- `git diff --check`
- Deterministic `pilot.py analyze` execution against a temporary copy of `research/inherited-risk/example`, followed by `diff -u` inspection against checked-in `example/analysis.json` and `example/report.txt`.

## 3. Live OSV Integration (`scripts/validate_e6e322d_osv.py`)

Validation exercised unmodified `pilot.HTTP` and `pilot.fetch_osv_batches()` against `https://api.osv.dev/v1/querybatch`:

- **Section 3A (Basic live queries):** Sent both pURL queries (`package_keys=None`, 4 packages across PyPI, npm, Maven) and ecosystem/name/version queries (`package_keys` supplied, matching `pilot.collect()`, 3 packages across npm and PyPI). Verified HTTP `200`, byte sizes, SHA-256 digests, result alignment, and advisory counts.
- **Section 3B (Live server-issued pagination):** Paired high-volume `pkg:deb/debian/chromium@90.0.4430.212-1` with small sibling `pkg:pypi/requests@2.25.0`. Logged every HTTP round cleanly without storing raw server pagination tokens in repository artifacts, checking sorted deduplication across pages, sibling omission from continuation requests, and per-page attribution inside `advisory_evidence`.
- **Section 3C (Continuation failure isolation):** Passed Round 1 unconditionally to live OSV (obtaining a real HTTP `200` Page 1 response with `1,000` advisories and a server-issued 271-character `next_page_token` for `chromium` alongside clean `requests@2.25.0`), then returned a test-only `HTTP 503` payload from `CapturingHTTP` strictly when `page_token` appeared in Round 2. Inspected `_partial_osv_record()` outputs (`status`, `ids`, `evidence`, `page_evidence`, `advisory_evidence`) alongside `requests` sibling isolation.

## 4. Isolated PostgreSQL-Backed GUAC `v1.1.0` Validation

1. **Deployment:** Downloaded official `guacsec/guac` `v1.1.0` release assets (`guac-postgres-compose.yaml`, `guacone-linux-amd64`), verified SHA-256 digests against `guac_checksums.txt`, and started dedicated project `guac-e6e322d-val` (`ghcr.io/guacsec/guac:v1.1.0`, `docker.io/library/postgres:16`, `docker.io/library/nats:2.9.17-alpine`) with fresh `./postgres-data` and `./blobstore` directories.
2. **Backend Readiness & Schema Introspection:** Verified `/healthz` (`HTTP 200`), `/version` (`v1.1.0`), PostgreSQL `pg_isready`, `graphql` startup logs (`--gql-backend=ent`), and `ingestor` readiness.
3. **Real OSV-Derived Ingestion (`scripts/prepare_e6e322d_guac_run.py` + unmodified `guac.py`):** Ran `e6e322d`'s `pilot.fetch_osv_batches()` over cached live Page 1 (`HTTP 200`) and Page 2 (`HTTP 200`) responses plus an injected Page 3 `HTTP 503` continuation error, producing an `incomplete` `osv` record containing multi-page advisories `DEBIAN-CVE-2021-30521` (Page 1) and `DEBIAN-CVE-2024-6989` (Page 2), attached to disposable `pkg:npm/bear-provenance-integ@1.0.0`. Ingested via `guac.py` (`guac/verification.json` `verified: true`).
4. **GraphQL Read-Back & Container Recreation:** Queried `CertifyVuln.metadata { timeScanned origin collector documentRef ... }` before recreating `guac-e6e322d-val-graphql-1` (`up -d --force-recreate --no-deps --wait graphql`), repeated the exact GraphQL query afterward (`diff -u` exit `0`), and cross-checked persisted rows directly in PostgreSQL (`certify_vulns`).
5. **Teardown:** Stopped and removed only `guac-e6e322d-val` (`docker compose down`), leaving existing host containers/volumes untouched.
