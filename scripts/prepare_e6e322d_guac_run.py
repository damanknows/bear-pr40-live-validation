#!/usr/bin/env python3
"""Prepare a disposable GUAC ingestion run directory from real e6e322d multi-page OSV output + Page 3 HTTP 503."""

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path


class TwoPagesThen503HTTP:
    """Allow real/cached OSV Page 1 & Page 2 responses, then inject HTTP 503 on Page 3 continuation."""

    def __init__(self, inner):
        self.inner = inner
        self.round = 0

    def json(self, url, payload=None):
        self.round += 1
        if self.round <= 2:
            return self.inner.json(url, payload)
        body = b'{"error": "test-only injected Page 3 continuation HTTP 503"}'
        ev = {
            "url": url,
            "request": payload,
            "collected_at": "2026-12-13T20:33:00.000000Z",
            "http_status": 503,
            "error": "HTTP 503",
            "sha256": hashlib.sha256(body).hexdigest(),
            "response_file": "injected_page3_503.body",
        }
        return {"status": "error", "evidence": ev, "data": None}


def prepare_run(bear_repo: Path, run_dir: Path, http_cache: Path | None):
    repo_ir = bear_repo / "research" / "inherited-risk"
    sys.path.insert(0, str(repo_ir))
    import pilot  # noqa: E402

    run_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        work_cache = Path(tmp) / "cache"
        if http_cache and http_cache.exists():
            shutil.copytree(http_cache, work_cache)
        http = TwoPagesThen503HTTP(pilot.HTTP(work_cache))
        raw_osv = pilot.fetch_osv_batches(
            http,
            ["pkg:deb/debian/chromium@90.0.4430.212-1", "pkg:pypi/requests@2.25.0"],
        )["pkg:deb/debian/chromium@90.0.4430.212-1"]

    if raw_osv["status"] != "incomplete" or len(raw_osv.get("page_evidence") or []) != 3:
        raise RuntimeError(f"Expected 3-page incomplete OSV record; got status={raw_osv.get('status')}")

    selected_ids = ["DEBIAN-CVE-2021-30521", "DEBIAN-CVE-2024-6989"]
    for aid in selected_ids:
        if aid not in raw_osv["ids"] or aid not in raw_osv["advisory_evidence"]:
            raise RuntimeError(f"Expected advisory {aid} missing from live OSV capture")

    osv_record = {
        "status": raw_osv["status"],
        "ids": selected_ids,
        "evidence": raw_osv["evidence"],
        "page_evidence": raw_osv["page_evidence"],
        "advisory_evidence": {aid: raw_osv["advisory_evidence"][aid] for aid in selected_ids},
    }

    dataset = {
        "collected_at": raw_osv["evidence"]["collected_at"],
        "collector_version": pilot.VERSION,
        "projects": [
            {
                "root": "pkg:npm/bear-provenance-integ@1.0.0",
                "status": "ok",
                "edges": [],
            }
        ],
        "packages": {
            "pkg:npm/bear-provenance-integ@1.0.0": {
                "key": {"system": "NPM", "name": "bear-provenance-integ", "version": "1.0.0"},
                "mapping": {"repository": None, "status": "unknown", "candidates": []},
                "metadata": {
                    "status": "unavailable",
                    "evidence": {
                        "url": "https://api.deps.dev/v3/systems/NPM/packages/bear-provenance-integ/versions/1.0.0",
                        "collected_at": "2026-12-13T20:31:00Z",
                        "http_status": 404,
                        "error": "HTTP 404",
                        "sha256": hashlib.sha256(b"").hexdigest(),
                    },
                },
                "osv": osv_record,
                "scorecard": {"status": "unavailable"},
                "syft_observed": {"status": "unavailable"},
            }
        },
        "scorecards": {},
    }

    (run_dir / "dataset.json").write_text(json.dumps(dataset, indent=2), encoding="utf-8")
    (run_dir / "syft.cdx.json").write_text(json.dumps({"components": []}), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bear-repo", required=True, help="Path to checked-out ossf/wg-bear PR #40 repo (commit e6e322d)")
    parser.add_argument("--run-dir", required=True, help="Output directory where dataset.json and syft.cdx.json are written")
    parser.add_argument("--http-cache-dir", help="Optional cached Section 3B OSV HTTP directory")
    args = parser.parse_args()
    prepare_run(
        Path(args.bear_repo),
        Path(args.run_dir),
        Path(args.http_cache_dir) if args.http_cache_dir else None,
    )


if __name__ == "__main__":
    main()
