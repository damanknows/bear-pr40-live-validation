# Live OSV Pagination Report (`e6e322d537c00ca1d0fdfc55d62ed509087bc4ba`)

- **Endpoint:** `https://api.osv.dev/v1/querybatch`
- **Implementation Under Test:** Unmodified `research/inherited-risk/pilot.py` (`HTTP.json`, `fetch_osv_batches`, `parse_osv_entry`, `_build_osv_query`) at commit `e6e322d537c00ca1d0fdfc55d62ed509087bc4ba`
- **Raw Captured Evidence:** [osv_live_capture.json](evidence/osv_live_capture.json)

---

## Part A: Basic Live API Checks (`Section 3A`)

### 1. pURL Query Mode (`package_keys=None`)
- **Timestamp (UTC):** `2026-12-13T20:30:49.047580Z`
- **HTTP Status / Response Size / SHA-256:** `HTTP 200`, `5,293` bytes, `sha256: c9b3d1250b4019c3d445a86542e818835cb04591eb9a5791c37a2f4714b66f36`
- **Ordering & Pagination:** Exact 4-item result alignment, `next_page_token: false` for all entries, no errors (`attempts: 1`):
  - `pkg:pypi/requests@2.25.0`: `status: "ok"`, `8` advisories (`GHSA-9hjg-9r4m-mvj7`, `GHSA-9wx4-h78v-vm56`, `GHSA-gc5v-m9x4-r6x2`, `GHSA-j8r2-6x86-q33q`, `PYSEC-2023-74`, `PYSEC-2026-1872`, `PYSEC-2026-1873`, `PYSEC-2026-2275`)
  - `pkg:npm/lodash@4.17.15`: `status: "ok"`, `5` advisories (`GHSA-29mw-wpgm-hmr9`, `GHSA-35jh-r3h4-6jhm`, `GHSA-p6mc-m468-83gw`, `GHSA-r5fr-rjxr-66jc`, `GHSA-xxjr-mmjv-4gpg`)
  - `pkg:npm/express@4.17.1`: `status: "ok"`, `2` advisories (`GHSA-qw6h-vgh9-j6wx`, `GHSA-rv95-896h-c2vc`)
  - `pkg:maven/com.fasterxml.jackson.core/jackson-databind@2.9.8`: `status: "ok"`, `60` advisories

### 2. Ecosystem/Name/Version Mode (`package_keys` supplied, matching `collect()`)
- **Timestamp (UTC):** `2026-12-13T20:30:49.947627Z`
- **HTTP Status / Response Size / SHA-256:** `HTTP 200`, `1,081` bytes, `sha256: efc42eee2f54cfc730848642176efa00328bb5919884c514c76c0073221c97e8`
- **Results:** `pkg:npm/express@4.17.1` (`2`), `pkg:npm/lodash@4.17.15` (`5`), `pkg:pypi/requests@2.25.0` (`8`) — all `status: "ok"`.

---

## Part B: Live Server-Issued Multi-Page Pagination (`Section 3B`)

- **Queries:** `["pkg:deb/debian/chromium@90.0.4430.212-1", "pkg:pypi/requests@2.25.0"]`
- **Outcome:** `chromium` completed with `status: "ok"` across **6 live HTTP 200 rounds**, returning **`5,849` unique sorted advisories**. Sibling `pkg:pypi/requests@2.25.0` finished on Round 1 (`8` advisories, `status: "ok"`) and was excluded from continuation Rounds 2–6.

| Round | Collected At (UTC) | Queries Sent | Tokens Sent | HTTP | Bytes | Response SHA-256 | Entry Counts / Tokens |
|---|---|---|---|---:|---:|---|---|
| 1 | `2026-12-13T20:30:54.004217Z` | `chromium`, `requests` | 0 | 200 | 72,071 | `46ec785a7f1537aba3fed09b6a46cf13ee74557c66c32a5f11a9262e630b2ab6` | `chromium`: 1000 (`tok` len 271); `requests`: 8 (none) |
| 2 | `2026-12-13T20:31:00.067096Z` | `chromium` | 1 | 200 | 72,450 | `e2adfdbdea1bbc43daa6bb4cb730cdf982441093b2070c0584a3cd078e80225c` | `1000` (`tok` len 273) |
| 3 | `2026-12-13T20:31:06.073354Z` | `chromium` | 1 | 200 | 73,097 | `9f9f034d22f81199a641389fc011214b23b1a9a3cac8f297a0f5036da176ef2c` | `1000` (`tok` len 278) |
| 4 | `2026-12-13T20:31:12.299343Z` | `chromium` | 1 | 200 | 72,638 | `1156140af4a974be7e5000bc9e0bdf8027b17e609cc9acfb1714d44ed2ae5f2f` | `1000` (`tok` len 273) |
| 5 | `2026-12-13T20:31:21.061934Z` | `chromium` | 1 | 200 | 71,954 | `cc3a6e5daf7322bba81366924b2a375e55b68a7a1b3fe7972b3df9b84b76666b` | `1000` (`tok` len 273) |
| 6 | `2026-12-13T20:31:25.285650Z` | `chromium` | 1 | 200 | 58,387 | `80ecbaabac8b6170bc654d31a3a176afc97c93c9a2a27a71ea12eda352bfc6da` | `849` (none — stops cleanly) |

### Per-Page & Per-Advisory Evidence Verification
- `page_evidence` length: `6` (matching Rounds 1–6).
- `advisory_evidence` length: `5,849`, distributed per page digest (`1000`, `1000`, `1000`, `1000`, `1000`, `849`), e.g.:
  - `DEBIAN-CVE-2021-30521` → Round 1 `46ec785a...` (`2026-12-13T20:30:54.004217Z`)
  - `DEBIAN-CVE-2024-6989` → Round 2 `e2adfdbdea...` (`2026-12-13T20:31:00.067096Z`)
  - `DEBIAN-CVE-2026-11238` → Round 3 `9f9f034d...` (`2026-12-13T20:31:06.073354Z`)
  - `DEBIAN-CVE-2026-130956` → Round 4 `1156140af...` (`2026-12-13T20:31:12.299343Z`)
  - `DEBIAN-CVE-2026-17824` → Round 5 `cc3a6e5da...` (`2026-12-13T20:31:21.061934Z`)
  - `DEBIAN-CVE-2026-8509` → Round 6 `80ecbaab...` (`2026-12-13T20:31:25.285650Z`)
