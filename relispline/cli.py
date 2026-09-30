"""Command-line interface for compression, independent auditing and examples."""
from __future__ import annotations

import argparse
import csv
from decimal import Decimal, InvalidOperation
import json
import math
from pathlib import Path
import sys


def _epsilon(text):
    try:
        value = float(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("epsilon must be a finite nonnegative number") from exc
    if not math.isfinite(value) or value < 0:
        raise argparse.ArgumentTypeError("epsilon must be a finite nonnegative number")
    try:
        exact = Decimal(text)
    except InvalidOperation as exc:
        raise argparse.ArgumentTypeError("tolerance exceeds supported decimal range") from exc
    if exact == exact.to_integral_value() and exact != Decimal.from_float(value):
        raise argparse.ArgumentTypeError("integer tolerance is not exactly representable as float64")
    if exact != 0 and value == 0:
        raise argparse.ArgumentTypeError("nonzero tolerance underflows float64")
    return value


def read_csv(path, *, x="x", a="A", b="B"):
    """Read explicitly named numeric columns, without sorting or filling data."""
    result = {"x": [], "a": [], "b": []}
    with Path(path).open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        names = reader.fieldnames
        if not names or len(names) != len(set(names)):
            raise ValueError("CSV must have a header with unique column names")
        missing = [name for name in (x, a, b) if name not in names]
        if missing:
            raise ValueError(f"CSV missing column(s): {', '.join(missing)}; available: {', '.join(names)}")
        for line, row in enumerate(reader, 2):
            if None in row:
                raise ValueError(f"CSV row {line} has more fields than the header")
            for target, source in (("x", x), ("a", a), ("b", b)):
                try:
                    number = float(row[source])
                except (ValueError, TypeError) as exc:
                    raise ValueError(f"CSV row {line}, column {source!r}: expected a finite numeric value") from exc
                if not math.isfinite(number):
                    raise ValueError(f"CSV row {line}, column {source!r}: expected a finite numeric value")
                # Decimal fractions intentionally enter the documented binary64
                # model, but an exact integer must not silently change value.
                try:
                    exact = Decimal(row[source].strip())
                except InvalidOperation as exc:
                    raise ValueError(f"CSV row {line}, column {source!r}: numeric value exceeds supported decimal range") from exc
                if exact == exact.to_integral_value() and exact != Decimal.from_float(number):
                    raise ValueError(f"CSV row {line}, column {source!r}: integer is not exactly representable as float64")
                if exact != 0 and number == 0:
                    raise ValueError(f"CSV row {line}, column {source!r}: nonzero value underflows float64")
                result[target].append(number)
    return result


def _refuse_constant(text):
    raise ValueError(f"JSON non-finite number {text!r} is not supported")


def _check_out(path, force=False, inputs=()):
    path = Path(path)
    if path.resolve() in [Path(p).resolve() for p in inputs]:
        raise ValueError("output must be different from input files")
    if path.exists() and not force:
        raise FileExistsError(f"Refusing to overwrite {path}; pass --force or choose another path")
    if path.is_dir():
        raise ValueError(f"output is a directory: {path}")
    return path


def _write_json(path, value, *, force=False):
    # Serialize before opening so an invalid value cannot truncate a valid file.
    content = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w" if force else "x", encoding="utf-8", newline="\n") as stream:
        stream.write(content)


def _exit_for_audit(report):
    return {"valid": 0, "invalid": 1, "unknown": 3}.get(report.get("status"), 3)


def _columns(parser):
    parser.add_argument("--x", default="x", help="numeric time column (default: x)")
    parser.add_argument("--a", default="A", help="first curve column (default: A)")
    parser.add_argument("--b", default="B", help="second curve column (default: B)")


def build_parser():
    parser = argparse.ArgumentParser(prog="relispline", description="Simplify two curves with a shared original-index grid and audit their exact order.")
    commands = parser.add_subparsers(dest="command", required=True)
    from .many_cli import add_commands
    add_commands(commands,_epsilon)
    from .byte_cli import add_commands as add_byte_commands
    add_byte_commands(commands,_epsilon)
    compress = commands.add_parser("compress", help="compress a numeric CSV pair")
    compress.add_argument("input", type=Path)
    _columns(compress)
    compress.add_argument("--epsilon", required=True, type=_epsilon, help="maximum absolute vertical error per curve")
    compress.add_argument("--method", default="auto", help="algorithm name (default: auto; see library METHODS)")
    compress.add_argument("--mode", choices=("strict", "event_window", "event_window_ordered"), default="strict")
    compress.add_argument("--delta", type=_epsilon, default=0, help="event time tolerance; only for event_window")
    compress.add_argument("--backend", choices=("filtered", "fraction"), default="filtered")
    compress.add_argument("--time-limit", type=_epsilon, help="cooperative solver seconds, excludes independent audit")
    compress.add_argument("--max-knots", type=int, help="optional common-knot budget, at least 2")
    compress.add_argument("--out", required=True, type=Path)
    compress.add_argument("--force", action="store_true", help="allow replacement of an existing output file")
    audit = commands.add_parser("audit", help="independently audit a result JSON against the original CSV")
    audit.add_argument("input", type=Path)
    audit.add_argument("result", type=Path)
    _columns(audit)
    audit.add_argument("--epsilon", required=True, type=_epsilon)
    audit.add_argument("--mode", choices=("strict", "event_window", "event_window_ordered"), default="strict", help="explicit audit contract; never inferred from result metadata")
    audit.add_argument("--delta", type=_epsilon, default=0)
    audit.add_argument("--numeric-policy", choices=("robust", "exact"), default="robust")
    audit.add_argument("--out", type=Path, help="also save the audit report")
    audit.add_argument("--force", action="store_true")
    sweep = commands.add_parser("window-sweep", help="evaluate an explicit discrete list of ordered-window tolerances")
    sweep.add_argument("input", type=Path)
    _columns(sweep)
    sweep.add_argument("--epsilon", required=True, type=_epsilon)
    sweep.add_argument("--deltas", required=True, nargs="+", type=_epsilon, help="1 to 32 strictly increasing values")
    sweep.add_argument("--method", choices=("exact_sweep", "local"), default="exact_sweep")
    sweep.add_argument("--backend", choices=("filtered", "fraction"), default="filtered")
    sweep.add_argument("--time-limit", type=_epsilon, help="cooperative seconds per delta, excluding audit")
    sweep.add_argument("--out", required=True, type=Path, help="full result JSON")
    sweep.add_argument("--csv-out", type=Path, help="optional compact tradeoff table")
    sweep.add_argument("--force", action="store_true")
    demo = commands.add_parser("demo", help="export a self-contained HTML/SVG demonstration")
    demo.add_argument("--out", type=Path, default=Path("demo.html"))
    demo.add_argument("--force", action="store_true")
    serve = commands.add_parser("serve", help="run the local CSV/event-window comparison tool")
    serve.add_argument("--port", type=int, default=8765)
    benchmark = commands.add_parser("benchmark", help="run bounded, reproducible experiments")
    benchmark.add_argument("--profile", choices=("smoke", "pilot", "full", "exact"), default="smoke")
    benchmark.add_argument("--out", type=Path, default=Path("results/smoke"))
    benchmark.add_argument("--partition", choices=("all", "development", "heldout"), default="all")
    benchmark.add_argument("--methods", help="comma-separated subset for development runs")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command in ('compress-bytes','audit-bytes'):
            from .byte_cli import run as run_bytes
            return run_bytes(args)
        if args.command in ('compress-many','audit-many'):
            from .many_cli import run
            return run(args)
        if args.command == "compress":
            from relispline import simplify_pair
            output = _check_out(args.out, args.force, [args.input])
            original = read_csv(args.input, x=args.x, a=args.a, b=args.b)
            result = simplify_pair(**original, epsilon=args.epsilon, method=args.method, max_knots=args.max_knots,
                                   mode=args.mode,delta=args.delta,backend=args.backend,time_limit=args.time_limit)
            _write_json(output, result, force=args.force)
            print(json.dumps({"out": str(output.resolve()), "indices": result["indices"],
                              "audit_status": result["audit"]["status"],
                              "solver_status": result["status"], "optimal": result["optimal"],
                              "effective_mode": result["effective_mode"],
                              "budget_met": result.get("budget_met")}, allow_nan=False))
            return 3 if result["status"] == "unknown" else _exit_for_audit(result["audit"])
        if args.command == "audit":
            from relispline import audit_pair
            output = _check_out(args.out, args.force, [args.input, args.result]) if args.out else None
            original = read_csv(args.input, x=args.x, a=args.a, b=args.b)
            with args.result.open("r", encoding="utf-8-sig") as stream:
                simplified = json.load(stream, parse_constant=_refuse_constant)
            if args.mode == "event_window_ordered":
                from relispline import audit_ordered_event_window
                report = audit_ordered_event_window(original,simplified,epsilon=args.epsilon,delta=args.delta,numeric_policy=args.numeric_policy)
            elif args.mode == "event_window":
                from relispline import audit_event_window
                report = audit_event_window(original,simplified,epsilon=args.epsilon,delta=args.delta,numeric_policy=args.numeric_policy)
            else:
                if args.delta != 0:
                    raise ValueError("strict audit requires delta=0")
                report = audit_pair(original, simplified, epsilon=args.epsilon, numeric_policy=args.numeric_policy)
            if output:
                _write_json(output, report, force=args.force)
            print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
            return _exit_for_audit(report)
        if args.command == "window-sweep":
            from relispline import window_sweep
            output = _check_out(args.out,args.force,[args.input])
            table = _check_out(args.csv_out,args.force,[args.input,args.out]) if args.csv_out else None
            original = read_csv(args.input,x=args.x,a=args.a,b=args.b)
            result = window_sweep(**original,epsilon=args.epsilon,deltas=args.deltas,method=args.method,
                                  backend=args.backend,time_limit=args.time_limit)
            _write_json(output,result,force=args.force)
            compact = [{"delta":r["delta"],"knots":r["knot_count"],"vertices":r["vertex_count"],
                        "status":r["status"],"optimal":r["optimal"],"validity":r["validity"],
                        "effective_mode":r["effective_mode"],"lower_bound":r["lower_bound"],"upper_bound":r["upper_bound"],
                        "max_displacement_exact":r["audit"]["max_crossing_displacement_exact"],
                        "end_to_end_seconds":r["timing_seconds"]["sweep_step_end_to_end"]} for r in result["rows"]]
            if table:
                table.parent.mkdir(parents=True,exist_ok=True)
                with table.open("w" if args.force else "x",encoding="utf-8",newline="") as stream:
                    writer=csv.DictWriter(stream,fieldnames=list(compact[0]));writer.writeheader();writer.writerows(compact)
            print(json.dumps({"out":str(output.resolve()),"rows":compact},ensure_ascii=False,allow_nan=False))
            return 3 if any(r["status"]=="unknown" for r in result["rows"]) else 0
        if args.command == "demo":
            from .demo import export_demo
            output = _check_out(args.out, args.force)
            export_demo(output, force=args.force)
            print(json.dumps({"out": str(output.resolve()), "self_contained": True}))
            return 0
        if args.command == "serve":
            from .live import serve
            if not 0 <= args.port <= 65535:
                raise ValueError("port must be between 0 and 65535")
            serve(host="127.0.0.1",port=args.port)
            return 0
        from benchmarks.run import run_benchmarks
        result = run_benchmarks(args.profile, args.out, partition=args.partition,
                                methods=args.methods.split(",") if args.methods else None)
        print(json.dumps({"out": str(args.out.resolve()), "complete": result["manifest"]["complete"]}))
        return 0 if result["manifest"]["complete"] else 1
    except (ValueError, OSError, TypeError, KeyError, csv.Error) as exc:
        print(f"relispline: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
