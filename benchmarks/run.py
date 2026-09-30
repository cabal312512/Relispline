"""Bounded subprocess experiments; every failure remains in the raw results.

Examples::

    python -m benchmarks.run --profile smoke --out results/smoke
    python -m benchmarks.run freeze --note "Candidates and parameters frozen"
    python -m benchmarks.run --profile pilot --out results/pilot

Algorithm time excludes the independent audit. Python allocation peaks are
measured in a separate invocation with tracemalloc; they are not process RSS.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import time
import traceback
import tracemalloc

import numpy as np

from .datasets import cases_for, epsilon_for, load_config, make_dataset


PROJECT_ROOT = Path(__file__).resolve().parents[1]
FREEZE_PATH = PROJECT_ROOT / "results" / "protocol_freeze.json"


def software_versions() -> dict:
    versions = {"python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform()}
    for package in ("relispline", "pytest", "tsdownsample"):
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = "not installed"
    versions["implementation"] = "Python/NumPy (reference LTTB, not native tsdownsample)"
    return versions


def source_digest() -> str:
    digest = hashlib.sha256()
    for relative in ("relispline/core.py", "relispline/baselines.py", "relispline/audit.py", "relispline/__init__.py", "benchmarks/datasets.py", "benchmarks/config.json", "benchmarks/run.py"):
        path = PROJECT_ROOT / relative
        digest.update(relative.encode("utf-8"))
        digest.update(path.read_bytes() if path.exists() else b"MISSING")
    return digest.hexdigest()


def freeze_protocol(note: str) -> dict:
    marker = {"frozen_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "source_digest": source_digest(), "note": note, "software_versions": software_versions()}
    FREEZE_PATH.parent.mkdir(parents=True, exist_ok=True)
    if FREEZE_PATH.exists():
        previous = json.loads(FREEZE_PATH.read_text(encoding="utf-8"))
        if previous["source_digest"] != marker["source_digest"]:
            raise ValueError("The algorithm changed after the recorded freeze. Use new held-out seeds and document the prior results as exploratory before replacing the marker.")
        return previous
    FREEZE_PATH.write_text(json.dumps(marker, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return marker


def _jsonable(value):
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [_jsonable(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        value = float(value)
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def _append(path: Path, value: dict):
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(_jsonable(value), allow_nan=False, separators=(",", ":")) + "\n")
        stream.flush()


def _measure(function, cfg: dict):
    start = time.perf_counter()
    result = function()  # warm-up, also estimates batch size
    warmup = time.perf_counter() - start
    batch = min(cfg["timing_max_batch_repetitions"], max(1, math.ceil(cfg["timing_min_batch_seconds"] / max(warmup, 1e-9))))
    durations = []
    for _ in range(cfg["timing_repetitions"]):
        start = time.perf_counter()
        for _ in range(batch):
            result = function()
        durations.append((time.perf_counter() - start) / batch)
    tracemalloc.start()
    try:
        function()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return result, {"algorithm_seconds_median": statistics.median(durations), "algorithm_seconds_repetitions": durations, "timing_batch_size": batch, "warmup_seconds": warmup, "peak_python_allocation_bytes": peak, "memory_measurement": "tracemalloc separate algorithm invocation; excludes audit and input; not RSS"}


def _field_count(value):
    if isinstance(value, (list, dict)):
        return len(value)
    return value if isinstance(value, int) else None


def _audit_fields(audit: dict) -> dict:
    """Keep the complete independent report plus convenient scalar columns."""
    result = {"audit": audit, "status": audit.get("status", "unknown"), "numeric_policy": audit.get("numeric_policy")}
    errors = audit.get("max_error", audit.get("errors", {}))
    for label in ("a", "b"):
        error = errors.get(label, {}) if isinstance(errors, dict) else {}
        if isinstance(error, dict):
            result[f"max_error_{label}"] = error.get("value", error.get("max_error"))
            result[f"max_error_x_{label}"] = error.get("x")
        else:
            result[f"max_error_{label}"] = error
            result[f"max_error_x_{label}"] = audit.get("error_locations", {}).get(label)
    events = audit.get("events", {})
    for kind in ("invented", "lost", "moved"):
        key = "fabricated_events" if kind == "invented" else f"{kind}_events"
        value = audit.get(key, events.get(kind) if isinstance(events, dict) else None)
        result[f"{kind}_event_count"] = _field_count(value)
    originals = events.get("original", []) if isinstance(events, dict) else []
    result["original_event_count"] = len(originals)
    categories = {}
    for event in originals:
        category = event.get("type", event.get("kind", "unclassified"))
        categories[category] = categories.get(category, 0) + 1
    result["original_event_types"] = categories
    result["relation_valid"] = audit.get("relation_valid", audit.get("relationship_valid"))
    result["failure_witness"] = audit.get("witness", audit.get("failure_witness"))
    return result


def _series_result(data: dict, method: str, epsilon: float, knot_budget: int):
    from relispline.baselines import lttb_indices, uniform_indices, union_lttb_indices
    from relispline.core import compute_indices

    x, a, b = data["x"], data["a"], data["b"]
    if method == "independent_lttb":
        ia, ib = lttb_indices(x, a, knot_budget), lttb_indices(x, b, knot_budget)
    elif method == "uniform":
        ia = ib = uniform_indices(len(x), knot_budget)
    elif method == "union_lttb":
        ia = ib = union_lttb_indices(x, a, b, 2 * knot_budget)
    else:
        ia = ib = compute_indices(x, a, b, epsilon=epsilon, method=method)
    ia, ib = np.asarray(ia, dtype=int), np.asarray(ib, dtype=int)
    simplified = {"a": {"x": x[ia], "y": a[ia]}, "b": {"x": x[ib], "y": b[ib]}}
    return simplified, len(ia) + len(ib), len(ia) if np.array_equal(ia, ib) else None


def _worker(job_path: Path):
    from relispline.audit import audit_pair
    from relispline.core import compute_indices

    job = json.loads(job_path.read_text(encoding="utf-8"))
    cfg = load_config()
    data = make_dataset(job["case"]["family"], job["case"]["n"], job["case"]["seed"])
    original = {key: data[key] for key in ("x", "a", "b")}
    epsilon = epsilon_for(data, job["epsilon_ratio"])
    setup_started = time.perf_counter()
    if cfg.get("budget_strategy", "fixed_ratio") == "anchor_knots":
        knot_budget = len(compute_indices(data["x"], data["a"], data["b"], epsilon=epsilon, method="anchor"))
    else:
        knot_budget = max(2, math.ceil(cfg["budget_knot_ratio"] * len(data["x"])))
    budget_setup_seconds = time.perf_counter() - setup_started
    output = Path(job["output"])
    progress = output.with_suffix(".progress.json")
    for method in job["methods"]:
        table = "budget" if method in cfg["budget_methods"] else "contract"
        row = {"job_id": job["job_id"], **job["case"], "table": table, "method": method, "epsilon_ratio": job["epsilon_ratio"], "epsilon": epsilon, "construction": data["construction"], "total_vertex_budget": 2 * knot_budget, "budget_strategy": cfg.get("budget_strategy", "fixed_ratio"), "budget_setup_seconds": budget_setup_seconds, "source_digest": job["source_digest"]}
        try:
            progress.write_text(json.dumps({"method": method, "phase": "warmup_timing_memory"}), encoding="utf-8")
            (simplified, vertices, knots), measured = _measure(lambda: _series_result(data, method, epsilon, knot_budget), cfg)
            progress.write_text(json.dumps({"method": method, "phase": "audit"}), encoding="utf-8")
            start = time.perf_counter()
            audit = audit_pair(original, simplified, epsilon=epsilon)
            audit_seconds = time.perf_counter() - start
            row.update(measured)
            row.update(_audit_fields(audit))
            row.update({"vertex_count": vertices, "knot_count": knots, "budget_met": vertices <= 2 * knot_budget, "audit_seconds": audit_seconds})
        except Exception as exc:
            row.update({"status": "error", "error_type": type(exc).__name__, "error": str(exc), "traceback": traceback.format_exc(limit=5)})
        _append(output, row)


def _read_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            pass  # a killed process may leave one partial final line
    return rows


def _summarize(rows: list[dict], manifest: dict, out: Path) -> dict:
    groups = {}
    budget_projection = [{**row, "table": "budget", "projected_from_contract": True} for row in rows if row["table"] == "contract"]
    for row in rows + budget_projection:
        groups.setdefault((row["table"], row["method"]), []).append(row)
    summary_rows = []
    exact = {row["job_id"]: row.get("knot_count") for row in rows if row["method"] == "exact" and row["status"] == "valid"}
    for (table, method), selected in sorted(groups.items()):
        valid = [r for r in selected if r["status"] == "valid"]
        entry = {"table": table, "method": method, "attempted_or_scheduled": len(selected), "valid": len(valid)}
        for status in ("invalid", "unknown", "error", "timeout", "not_run_worker_timeout", "not_run_budget"):
            entry[status] = sum(r["status"] == status for r in selected)
        entry["budget_met"] = sum(r.get("budget_met", False) for r in selected)
        entry["budget_and_contract_valid"] = sum(r.get("budget_met", False) and r["status"] == "valid" for r in selected)
        entry["relation_valid"] = sum(r.get("relation_valid") is True for r in selected)
        entry["relation_invalid"] = sum(r.get("relation_valid") is False for r in selected)
        for field in ("knot_count", "vertex_count", "algorithm_seconds_median", "audit_seconds", "peak_python_allocation_bytes", "max_error_a", "max_error_b", "invented_event_count", "lost_event_count", "moved_event_count"):
            values = [r[field] for r in selected if isinstance(r.get(field), (int, float))]
            entry[f"median_{field}"] = statistics.median(values) if values else None
        gaps = [r["knot_count"] - exact[r["job_id"]] for r in valid if r["job_id"] in exact and r.get("knot_count") is not None]
        entry["exact_matched_cases"] = len(gaps)
        entry["mean_extra_knots_vs_exact"] = statistics.mean(gaps) if gaps else None
        summary_rows.append(entry)
    result = {"manifest": manifest, "methods": summary_rows, "aggregation_note": "Medians use measured rows (including invalid results); statuses and unexecuted jobs are retained. Contract outputs are projected into the budget table without extra execution; budget_met flags any overrun. Compare methods on matched valid cases; unequal completion counts are not paired evidence."}
    (out / "summary.json").write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    if summary_rows:
        with (out / "summary.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(summary_rows[0]))
            writer.writeheader()
            writer.writerows(summary_rows)
    columns = ["job_id", "table", "method", "family", "n", "seed", "partition", "epsilon_ratio", "epsilon", "status", "knot_count", "vertex_count", "total_vertex_budget", "budget_met", "max_error_a", "max_error_b", "original_event_count", "invented_event_count", "lost_event_count", "moved_event_count", "relation_valid", "algorithm_seconds_median", "audit_seconds", "peak_python_allocation_bytes"]
    with (out / "rows.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    for table in ("budget", "contract"):
        with (out / f"{table}_rows.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(row for row in rows + budget_projection if row["table"] == table)
    comparisons = paired_comparisons(rows)
    (out / "comparisons.json").write_text(json.dumps(comparisons, indent=2, allow_nan=False), encoding="utf-8")
    return result


def paired_comparisons(rows: list[dict]) -> list[dict]:
    """Summarize only matched audited cases, keeping the matched count explicit."""
    jobs = {}
    for row in rows:
        jobs.setdefault(row["job_id"], {})[row["method"]] = row
    output = []
    for partition in ("all", "development", "heldout"):
        for family in ["all"] + load_config()["families"]:
            selected = [job for job in jobs.values()
                        if (partition == "all" or next(iter(job.values()))["partition"] == partition)
                        and (family == "all" or next(iter(job.values()))["family"] == family)]
            if not selected:
                continue
            for candidate in ("corridor", "release"):
                for baseline in ("anchor", "local", "best_baseline"):
                    required = [candidate] + (["anchor", "local"] if baseline == "best_baseline" else [baseline])
                    matched = [job for job in selected if all(method in job and job[method]["status"] == "valid" for method in required)]
                    changes, reductions, times = [], [], []
                    for job in matched:
                        base = min((job["anchor"], job["local"]), key=lambda row: row["knot_count"]) if baseline == "best_baseline" else job[baseline]
                        change = job[candidate]["knot_count"] - base["knot_count"]
                        changes.append(change)
                        reductions.append(-change / base["knot_count"])
                        # best_baseline is an oracle choosing count after both runs;
                        # its computation costs the sum of both baseline times.
                        baseline_time = sum(job[m]["algorithm_seconds_median"] for m in ("anchor", "local")) if baseline == "best_baseline" else base["algorithm_seconds_median"]
                        times.append(job[candidate]["algorithm_seconds_median"] / baseline_time)
                    output.append({"partition": partition, "family": family, "candidate": candidate, "baseline": baseline, "scheduled_cases": len(selected), "matched_valid_cases": len(matched), "fewer_knots": sum(v < 0 for v in changes), "equal_knots": sum(v == 0 for v in changes), "more_knots": sum(v > 0 for v in changes), "mean_knot_reduction_fraction": statistics.mean(reductions) if reductions else None, "median_time_ratio": statistics.median(times) if times else None, "best_baseline_time_note": "sum of anchor and local algorithm times" if baseline == "best_baseline" else None})
    return output


def run_benchmarks(profile: str = "smoke", out: str | Path = "results/smoke", *, partition: str = "all", methods: list[str] | None = None) -> dict:
    cfg = load_config()
    selected = cfg["profiles"].get(profile)
    if selected is None:
        raise ValueError(f"unknown profile {profile!r}")
    cases = cases_for(profile, partition)
    if any(c["partition"] == "heldout" for c in cases):
        if not FREEZE_PATH.exists():
            raise ValueError("Held-out evaluation requires `python -m benchmarks.run freeze --note ...` after algorithm/parameter selection; development data can run with --partition development.")
        marker = json.loads(FREEZE_PATH.read_text(encoding="utf-8"))
        if marker["source_digest"] != source_digest():
            raise ValueError("Algorithm/configuration differs from the recorded freeze; held-out evaluation is refused.")
    requested = methods or (cfg["budget_methods"] + cfg["contract_methods"] + (["exact"] if profile in ("smoke", "exact") else []))
    allowed = set(cfg["budget_methods"] + cfg["contract_methods"] + ["exact"])
    if len(set(requested)) != len(requested) or set(requested) - allowed:
        raise ValueError(f"methods must be unique members of {sorted(allowed)}")
    if "exact" in requested and any(c["n"] > 128 for c in cases):
        raise ValueError("exact experiments are restricted to n <= 128")
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    raw_path = out / "raw.jsonl"
    if raw_path.exists() or (out / "manifest.json").exists() or (out / "workers").exists():
        raise FileExistsError(f"Refusing to overwrite existing benchmark artifacts in {out}; use a new output directory")
    work = out / "workers"
    work.mkdir(exist_ok=True)
    ratios = selected.get("epsilon_range_ratios", cfg["epsilon_range_ratios"])
    jobs = []
    digest = source_digest()
    for case in cases:
        for ratio in ratios:
            job_id = f"{case['family']}_n{case['n']}_s{case['seed']}_e{ratio:g}"
            jobs.append({"case": case, "epsilon_ratio": ratio, "job_id": job_id, "methods": requested, "output": str(work / f"{job_id}.jsonl"), "source_digest": digest})
    started = time.perf_counter()
    deadline = started + selected["cumulative_timeout_seconds"]
    manifest = {"profile": profile, "partition": partition, "case_count_scheduled": len(cases), "jobs_scheduled": len(jobs), "methods": requested, "epsilon_range_ratios": ratios, "budget": {"per_process_seconds": cfg["process_timeout_seconds"], "cumulative_seconds": selected["cumulative_timeout_seconds"]}, "software_versions": software_versions(), "source_digest": digest, "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "config": cfg}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False), encoding="utf-8")
    rows = []
    for job in jobs:
        remaining = deadline - time.perf_counter()
        unfinished_status = "not_run_budget"
        produced = []
        if remaining > 0:
            job_path = work / f"{job['job_id']}.json"
            job_path.write_text(json.dumps(job, allow_nan=False), encoding="utf-8")
            env = os.environ.copy()
            env.update({"PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(PROJECT_ROOT), "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "TEMP": str(PROJECT_ROOT / ".tmp"), "TMP": str(PROJECT_ROOT / ".tmp")})
            try:
                process = subprocess.run([sys.executable, "-m", "benchmarks.run", "--worker", str(job_path)], cwd=PROJECT_ROOT, env=env, capture_output=True, text=True, timeout=min(cfg["process_timeout_seconds"], remaining))
                unfinished_status = "error"
                if process.returncode:
                    (work / f"{job['job_id']}.stderr.txt").write_text(process.stderr, encoding="utf-8")
            except subprocess.TimeoutExpired:
                unfinished_status = "timeout"
            produced = _read_rows(Path(job["output"]))
        present = {r["method"] for r in produced}
        progress_path = Path(job["output"]).with_suffix(".progress.json")
        progress = {}
        if progress_path.exists():
            try:
                progress = json.loads(progress_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                pass
        for method in requested:
            if method not in present:
                status = unfinished_status
                if status == "timeout" and progress.get("method") != method:
                    status = "not_run_worker_timeout"
                produced.append({"job_id": job["job_id"], **job["case"], "table": "budget" if method in cfg["budget_methods"] else "contract", "method": method, "epsilon_ratio": job["epsilon_ratio"], "status": status, "source_digest": digest, "worker_progress": progress, "error": "worker/cumulative execution limit" if unfinished_status != "error" else "worker exited without a result"})
        for row in produced:
            rows.append(row)
            _append(raw_path, row)
        print(json.dumps({"job": job["job_id"], "statuses": {r["method"]: r["status"] for r in produced}, "elapsed_seconds": round(time.perf_counter() - started, 3)}), flush=True)
    manifest.update({"elapsed_seconds": time.perf_counter() - started, "complete": not any(r["status"] in ("timeout", "not_run_worker_timeout", "not_run_budget", "error") for r in rows), "rows": len(rows), "completed_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False), encoding="utf-8")
    return _summarize(rows, manifest, out)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", choices=["freeze"])
    parser.add_argument("--note", default="Algorithm and parameters frozen before held-out evaluation")
    parser.add_argument("--profile", choices=["smoke", "pilot", "full", "exact"], default="smoke")
    parser.add_argument("--out", default="results/smoke")
    parser.add_argument("--partition", choices=["all", "development", "heldout"], default="all")
    parser.add_argument("--methods", help="comma-separated method subset for bounded development rounds")
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        if args.worker:
            _worker(args.worker)
        elif args.action == "freeze":
            print(json.dumps(freeze_protocol(args.note), indent=2))
        else:
            result = run_benchmarks(args.profile, args.out, partition=args.partition, methods=args.methods.split(",") if args.methods else None)
            print(json.dumps({"complete": result["manifest"]["complete"], "out": str(Path(args.out).resolve())}))
    except (ValueError, FileExistsError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
