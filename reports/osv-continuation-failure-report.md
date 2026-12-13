# Live Continuation Failure Isolation Report (`e6e322d537c00ca1d0fdfc55d62ed509087bc4ba`)

- **Target Function:** `research/inherited-risk/pilot.py` (`fetch_osv_batches`, `_partial_osv_record`)
- **Queries:** `["pkg:deb/debian/chromium@90.0.4430.212-1", "pkg:pypi/requests@2.25.0"]`
- **Raw Captured Evidence:** [osv_live_capture.json](evidence/osv_live_capture.json)

---

## Traffic Boundary (Real OSV vs. Test-Only Fault Injection)

1. **Round 1 — Real OSV API (`https://api.osv.dev/v1/querybatch`):**
   - `collected_at`: `2026-12-13T20:31:32.409090Z`
   - `http_status`: `200` (`72,071` bytes)
   - `sha256`: `46ec785a7f1537aba3fed09b6a46cf13ee74557c66c32a5f11a9262e630b2ab6`
   - Returned `1,000` advisories + real 271-character continuation token for `pkg:deb/debian/chromium@90.0.4430.212-1`, and `8` advisories (no token) for `pkg:pypi/requests@2.25.0`.
2. **Round 2 — Test-Only Fault Injection (`CapturingHTTP(..., inject_continuation_503=True)`):**
   - Triggered strictly on continuation call (`page_tokens_sent_count == 1`, `query_items: [{"purl": "pkg:deb/debian/chromium@90.0.4430.212-1"}]`).
   - Returned synthetic `HTTP 503` (`error: "HTTP 503"`, `collected_at: 2026-12-13T20:32:00.000000Z`, `sha256: a304e227753786437adaf70b266fd874f9b312c4c5f7fa6488359eb95229a5be`).

---

## Verified Output Behavior (`e6e322d` `_partial_osv_record`)

- **Status & Retained Advisories:**
  - `pkg:deb/debian/chromium@90.0.4430.212-1`: `status: "incomplete"`, retained `1,000` advisories from real Page 1.
  - `pkg:pypi/requests@2.25.0` (batch sibling): `status: "ok"`, `8` advisories, `evidence.sha256 == 46ec785a7f1537aba3fed09b6a46cf13ee74557c66c32a5f11a9262e630b2ab6`.
- **Provenance Field Semantics Observed on `chromium`:**
  - Record keys: `["advisory_evidence", "evidence", "ids", "page_evidence", "status"]`.
  - `osv["evidence"]` (primary): Equals real Page 1 (`http_status: 200`, `sha256: 46ec785a...`, `collected_at: 2026-12-13T20:31:32.409090Z`). Failed Page 2 `503` did **not** overwrite `evidence`.
  - `osv["advisory_evidence"]`: Contains all `1,000` Page-1 advisory keys, **every one** pointing strictly to `46ec785a...` (`a304e227...` completely absent).
  - `osv["page_evidence"]`: Contains `[<Page 1 HTTP 200 46ec785a...>, <Page 2 HTTP 503 a304e227...>]`. Commit `e6e322d` records the terminal failed continuation inside `page_evidence[-1]` rather than a separate `continuation_error` field, without contaminating `evidence` or `advisory_evidence`.
- **Edge-Case Nuance Observed (`pilot.py:1820–1826, 1900–1918`):** When Page 1 has empty `vulns` + `next_page_token` and Page 2 fails (`status: "unknown"`), `_partial_osv_record()` leaves primary `evidence` at `last_ok_evidence` (`HTTP 200`) and stores the `503` diagnostic in `page_evidence[-1]`.
