#!/usr/bin/env python3
"""Independent live OSV integration harness for OSSF wg-bear PR #40 (commit e6e322d)."""

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path


class CapturingHTTP:
    """Wrap pilot.HTTP to record response metadata and optionally inject HTTP 503 on continuation."""

    def __init__(self, inner, *, inject_continuation_503: bool = False):
        self.inner = inner
        self.inject_continuation_503 = inject_continuation_503
        self.rounds = []

    def json(self, url, payload=None):
        queries = (payload or {}).get("queries") or []
        is_cont = any("page_token" in q for q in queries)
        if self.inject_continuation_503 and is_cont:
            body = b'{"error": "test-only injected continuation HTTP 503"}'
            ev = {
                "url": url,
                "request": payload,
                "collected_at": "2026-12-13T20:32:00.000000Z",
                "http_status": 503,
                "error": "HTTP 503",
                "sha256": hashlib.sha256(body).hexdigest(),
                "response_file": "injected_503.body",
            }
            self.rounds.append({
                "round": len(self.rounds) + 1,
                "is_continuation": True,
                "test_injected_failure": True,
                "query_items": [q.get("package", {}) for q in queries],
                "page_tokens_sent_count": sum(1 for q in queries if q.get("page_token")),
                "http_status": 503,
                "response_bytes": len(body),
                "sha256": ev["sha256"],
                "collected_at": ev["collected_at"],
                "error": ev["error"],
            })
            return {"status": "error", "evidence": ev, "data": None}

        resp = self.inner.json(url, payload)
        ev = resp["evidence"]
        body_path = self.inner.root / ev["response_file"]
        body_bytes = body_path.read_bytes() if body_path.exists() else b""
        results = (resp.get("data") or {}).get("results") or []
        self.rounds.append({
            "round": len(self.rounds) + 1,
            "is_continuation": is_cont,
            "test_injected_failure": False,
            "query_items": [q.get("package", {}) for q in queries],
            "page_tokens_sent_count": sum(1 for q in queries if q.get("page_token")),
            "http_status": ev["http_status"],
            "response_bytes": len(body_bytes),
            "sha256": ev["sha256"],
            "collected_at": ev["collected_at"],
            "error": ev["error"],
            "per_entry_vuln_counts": [len(r.get("vulns") or []) for r in results],
            "per_entry_has_token": [bool(r.get("next_page_token")) for r in results],
            "per_entry_token_lengths": [
                len(r["next_page_token"]) if r.get("next_page_token") else 0 for r in results
            ],
        })
        return resp


def sanitize_ev(ev: dict) -> dict:
    return {k: v for k, v in ev.items() if k != "request"}


def run_validation(bear_repo: Path, output_dir: Path, http_root: Path):
    repo_ir = bear_repo / "research" / "inherited-risk"
    sys.path.insert(0, str(repo_ir))
    import pilot  # noqa: E402

    output_dir.mkdir(parents=True, exist_ok=True)
    http_root.mkdir(parents=True, exist_ok=True)

    # Section 3A: Basic live API checks
    smoke_purls = [
        "pkg:pypi/requests@2.25.0",
        "pkg:npm/lodash@4.17.15",
        "pkg:npm/express@4.17.1",
        "pkg:maven/com.fasterxml.jackson.core/jackson-databind@2.9.8",
    ]
    http_3a = CapturingHTTP(pilot.HTTP(http_root / "3a_purl"))
    res_3a = pilot.fetch_osv_batches(http_3a, smoke_purls)

    http_3a_keys = CapturingHTTP(pilot.HTTP(http_root / "3a_keys"))
    keys_map = {
        "pkg:pypi/requests@2.25.0": {"system": "PYPI", "name": "requests", "version": "2.25.0"},
        "pkg:npm/lodash@4.17.15": {"system": "NPM", "name": "lodash", "version": "4.17.15"},
        "pkg:npm/express@4.17.1": {"system": "NPM", "name": "express", "version": "4.17.1"},
    }
    res_3a_keys = pilot.fetch_osv_batches(http_3a_keys, sorted(keys_map), package_keys=keys_map)

    # Section 3B: Real server-issued multi-page pagination
    pag_purls = ["pkg:deb/debian/chromium@90.0.4430.212-1", "pkg:pypi/requests@2.25.0"]
    http_3b = CapturingHTTP(pilot.HTTP(http_root / "3b_pagination"))
    res_3b = pilot.fetch_osv_batches(http_3b, pag_purls)
    chrom_ok = res_3b["pkg:deb/debian/chromium@90.0.4430.212-1"]
    req_ok = res_3b["pkg:pypi/requests@2.25.0"]

    by_page = {}
    if chrom_ok.get("advisory_evidence"):
        for ev in chrom_ok["advisory_evidence"].values():
            by_page[ev["sha256"]] = by_page.get(ev["sha256"], 0) + 1

    sample_advisories = []
    if chrom_ok.get("page_evidence") and chrom_ok.get("advisory_evidence"):
        seen_shas = set()
        for pev in chrom_ok["page_evidence"]:
            sha = pev["sha256"]
            if sha in seen_shas:
                continue
            seen_shas.add(sha)
            match = next(
                (aid for aid in chrom_ok["ids"] if chrom_ok["advisory_evidence"][aid]["sha256"] == sha),
                None,
            )
            if match:
                sample_advisories.append({
                    "id": match,
                    "evidence": sanitize_ev(chrom_ok["advisory_evidence"][match]),
                })

    # Section 3C: Real Page 1 + test-only injected HTTP 503 on continuation
    http_3c = CapturingHTTP(pilot.HTTP(http_root / "3c_cont_fail"), inject_continuation_503=True)
    res_3c = pilot.fetch_osv_batches(http_3c, pag_purls)
    chrom_fail = res_3c["pkg:deb/debian/chromium@90.0.4430.212-1"]
    req_fail = res_3c["pkg:pypi/requests@2.25.0"]

    p1_sha_3c = http_3c.rounds[0]["sha256"]
    fail_sha_3c = http_3c.rounds[1]["sha256"]

    capture = {
        "section_3a_basic_live": {
            "purl_mode_rounds": http_3a.rounds,
            "purl_mode_results": {
                p: {
                    "status": res_3a[p]["status"],
                    "advisory_count": len(res_3a[p]["ids"] or []),
                    "sample_ids": (res_3a[p]["ids"] or [])[:5],
                    "all_ids": res_3a[p]["ids"] if len(res_3a[p]["ids"] or []) <= 10 else None,
                    "has_page_evidence": "page_evidence" in res_3a[p],
                    "has_advisory_evidence": "advisory_evidence" in res_3a[p],
                    "evidence": sanitize_ev(res_3a[p]["evidence"]),
                }
                for p in smoke_purls
            },
            "package_keys_mode_rounds": http_3a_keys.rounds,
            "package_keys_mode_counts": {p: len(res_3a_keys[p]["ids"] or []) for p in sorted(keys_map)},
        },
        "section_3b_live_pagination": {
            "queries": pag_purls,
            "rounds": http_3b.rounds,
            "target_status": chrom_ok["status"],
            "target_ids_count": len(chrom_ok["ids"] or []),
            "target_unique_ids_count": len(set(chrom_ok["ids"] or [])),
            "target_ids_sorted": (chrom_ok["ids"] == sorted(chrom_ok["ids"])) if chrom_ok.get("ids") else None,
            "page_evidence_count": len(chrom_ok.get("page_evidence") or []),
            "page_evidence": [sanitize_ev(ev) for ev in (chrom_ok.get("page_evidence") or [])],
            "advisory_evidence_count": len(chrom_ok.get("advisory_evidence") or {}),
            "advisories_per_page_sha256": by_page,
            "sample_advisories_by_page": sample_advisories,
            "sibling_requests": {
                "status": req_ok["status"],
                "ids_count": len(req_ok["ids"] or []),
                "ids": req_ok["ids"],
                "evidence": sanitize_ev(req_ok["evidence"]),
            },
        },
        "section_3c_continuation_failure": {
            "queries": pag_purls,
            "rounds": http_3c.rounds,
            "target_record_keys": sorted(chrom_fail.keys()),
            "target_status": chrom_fail["status"],
            "target_ids_count": len(chrom_fail["ids"] or []),
            "target_primary_evidence": sanitize_ev(chrom_fail["evidence"]),
            "target_page_evidence": [sanitize_ev(ev) for ev in (chrom_fail.get("page_evidence") or [])],
            "target_advisory_evidence_count": len(chrom_fail.get("advisory_evidence") or {}),
            "target_advisory_evidence_unique_shas": sorted({
                ev["sha256"] for ev in (chrom_fail.get("advisory_evidence") or {}).values()
            }),
            "primary_evidence_matches_page1": chrom_fail["evidence"]["sha256"] == p1_sha_3c,
            "failed_sha_absent_from_primary_evidence": chrom_fail["evidence"]["sha256"] != fail_sha_3c,
            "failed_sha_absent_from_advisory_evidence": (
                fail_sha_3c not in {ev["sha256"] for ev in (chrom_fail.get("advisory_evidence") or {}).values()}
            ),
            "failed_sha_present_in_page_evidence": (
                fail_sha_3c in [ev["sha256"] for ev in (chrom_fail.get("page_evidence") or [])]
            ),
            "sibling_requests": {
                "status": req_fail["status"],
                "ids_count": len(req_fail["ids"] or []),
                "ids": req_fail["ids"],
                "evidence": sanitize_ev(req_fail["evidence"]),
            },
        },
    }
    (output_dir / "osv_live_capture.json").write_text(json.dumps(capture, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bear-repo", required=True, help="Path to checked-out ossf/wg-bear PR #40 repo (commit e6e322d)")
    parser.add_argument("--output-dir", default="reports/evidence", help="Directory to write osv_live_capture.json")
    parser.add_argument("--http-cache-dir", help="Optional HTTP response cache directory (defaults to a temporary directory)")
    args = parser.parse_args()

    if args.http_cache_dir:
        run_validation(Path(args.bear_repo), Path(args.output_dir), Path(args.http_cache_dir))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            run_validation(Path(args.bear_repo), Path(args.output_dir), Path(tmp))


if __name__ == "__main__":
    main()
