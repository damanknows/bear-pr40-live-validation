# GUAC v1.1.0 PostgreSQL Persistence Report (`e6e322d537c00ca1d0fdfc55d62ed509087bc4ba`)

- **Target Script:** Unmodified `research/inherited-risk/guac.py` from commit `e6e322d537c00ca1d0fdfc55d62ed509087bc4ba`
- **Official GUAC Release & Assets:** `v1.1.0` (`guac-postgres-compose.yaml` + `guacone-linux-amd64` SHA-256 verified against `guac_checksums.txt`, `guacone version v1.1.0`)
- **Docker Compose Project:** `guac-e6e322d-val` (isolated Compose directory and `./postgres-data` volume)
- **Pinned Images:**
  - `ghcr.io/guacsec/guac:v1.1.0`
  - `docker.io/library/postgres:16`
  - `docker.io/library/nats:2.9.17-alpine`

---

## Section 4A: Environment Verification

- `GET http://127.0.0.1:8080/healthz` → `HTTP 200 OK` (`Server is healthy`)
- `GET http://127.0.0.1:8080/version` → `HTTP 200 OK` (`v1.1.0`)
- `postgres-1` (`pg_isready -U guac -d guac`) → `/var/run/postgresql:5432 - accepting connections`
- `graphql-1` active backend → `--gql-backend=ent --db-address=postgres://guac:guac@postgres:5432/guac?sslmode=disable` (`ent migrations complete`, [guac_graphql.log](evidence/guac_graphql.log))
- `ingestor-1` started (`starting processor and parser`, `guac-version: v1.1.0`)

---

## Section 4B: Ingestion of Real `e6e322d` OSV-Derived Evidence

- **Dataset construction (`scripts/prepare_e6e322d_guac_run.py`):** Ran `e6e322d`'s `pilot.fetch_osv_batches()` over cached live Page 1 (`HTTP 200`, `46ec785a...`, `2026-12-13T20:30:54.004217Z`) and Page 2 (`HTTP 200`, `e2adfdbdea...`, `2026-12-13T20:31:00.067096Z`) from `pkg:deb/debian/chromium@90.0.4430.212-1`, plus injected Page 3 `HTTP 503` (`e3589d944205ecfe662dbf8bc7424107990d468f71781d909fdc877100f0d777`, `2026-12-13T20:33:00.000000Z`), yielding `status: "incomplete"` with 2 real multi-page advisories (`DEBIAN-CVE-2021-30521`, `DEBIAN-CVE-2024-6989`). Attached that OSV output to disposable `pkg:npm/bear-provenance-integ@1.0.0` (because `guac.py` validates `"PYPI"`/`"NPM"` keys and avoids interference from Compose's background `osv-certifier`).
- **Actual ingestion command:**

```bash
python3 <bear-repo>/research/inherited-risk/guac.py \
  --run <isolated-guac-run-dir> \
  --endpoint http://127.0.0.1:8080/query \
  --guacone <verified-guacone-v1.1.0>
```

- **Ingestion output ([guac-verification.json](evidence/guac-verification.json), `2026-12-13T20:33:28.206488Z`):** `verified: true`, `failures: []`, `attested_positive_osv_matches: 2`, `verified_positive_osv_matches: 2`, `skipped_vulnerability_attestations: 0`.

---

## Sections 4C & 4D: GraphQL Read-Back and Persistence After Container Recreation

**GraphQL Query Executed (`http://127.0.0.1:8080/query`):**

```graphql
{
  CertifyVuln(certifyVulnSpec: {}) {
    id
    package { type namespaces { namespace names { name versions { version purl } } } }
    vulnerability { type vulnerabilityIDs { vulnerabilityID } }
    metadata { timeScanned dbUri dbVersion scannerUri scannerVersion origin collector documentRef }
  }
}
```

**Persisted Records Verified ([before restart](evidence/guac_readback_before_restart.json) and [after restart](evidence/guac_readback_after_restart.json)):**

1. `certify_vulns:01a2711c-4686-7ee7-aab3-88e61d2fb722` (`pkg:npm/bear-provenance-integ@1.0.0` / `debian-cve-2021-30521`)
   - `timeScanned`: `2026-12-13T20:30:54.004217Z`
   - `documentRef`: `sha256:46ec785a7f1537aba3fed09b6a46cf13ee74557c66c32a5f11a9262e630b2ab6`
   - `origin`: `https://api.osv.dev/v1/querybatch`, `collector`: `bear-pilot/0.1.0`
2. `certify_vulns:01a2711c-4686-7ee8-bce4-1061888ef66d` (`pkg:npm/bear-provenance-integ@1.0.0` / `debian-cve-2024-6989`)
   - `timeScanned`: `2026-12-13T20:31:00.067096Z`
   - `documentRef`: `sha256:e2adfdbdea1bbc43daa6bb4cb730cdf982441093b2070c0584a3cd078e80225c`
   - `origin`: `https://api.osv.dev/v1/querybatch`, `collector`: `bear-pilot/0.1.0`

Neither record contains the failed Page 3 digest (`e3589d94...`) or timestamp (`2026-12-13T20:33:00.000000Z`).

**Restart Verification & PostgreSQL Cross-Check:**
- Recreated `graphql` (`docker compose -p guac-e6e322d-val -f guac-postgres-compose.yaml up -d --force-recreate --no-deps --wait graphql`), keeping `postgres` and `./postgres-data`.
- `GET /healthz` returned `HTTP 200` (`Server is healthy`).
- `diff -u` between `guac_readback_before_restart.json` and `guac_readback_after_restart.json` exited `0` (byte-for-byte identical).
- `psql -U guac -d guac -c "SELECT id, time_scanned, document_ref FROM certify_vulns ORDER BY time_scanned;"` returned the exact `2` matching rows.
