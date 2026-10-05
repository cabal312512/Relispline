"""Verify public historical protocols and optional exact archive projections."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", type=Path, help="Extracted original v0.5.0 evidence directory")
    args = parser.parse_args()
    index = json.loads((ROOT / "protocols/index.json").read_text(encoding="utf-8"))
    for item in index["files"]:
        path = (ROOT / item["path"]).resolve()
        assert path.is_relative_to(ROOT), item["path"]
        assert digest(path) == item["sha256"], item["path"]
        if args.evidence:
            assert path.read_bytes() == (args.evidence / item["archive_path"]).read_bytes(), item["path"]
    summaries = ["strict-pair.json", "common-grid.json"]
    for name in summaries:
        saved = json.loads((ROOT / "results" / name).read_text(encoding="utf-8"))
        if args.evidence:
            path = (args.evidence / saved["archive_path"]).resolve()
            assert path.is_relative_to(args.evidence.resolve()), name
            assert digest(path) == saved["source_sha256"], name
            original = json.loads(path.read_text(encoding="utf-8"))
            projection = {k: original[k] for k in saved["projection_keys"]} if "projection_keys" in saved else original
            assert saved["summary"] == projection, name
    print(json.dumps({"passed": True, "protocols": len(index["files"]), "summaries": len(summaries),
                      "archive_comparison": bool(args.evidence), "historical_release": index["release_tag"]}))


if __name__ == "__main__":
    main()
