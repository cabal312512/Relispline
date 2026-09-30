"""Actual subprocess checks for command wiring, files, errors and offline export."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT)
    return subprocess.run([sys.executable, "-m", "relispline", *map(str,args)],
                          cwd=ROOT,env=env,capture_output=True,text=True,
                          encoding="utf-8",timeout=30)


def test_compress_default_columns_and_independent_audit(tmp_path):
    output = tmp_path / "nested" / "result.json"
    result = run_cli("compress","examples/shared_easy.csv","--epsilon",0,"--out",output)
    assert result.returncode == 0, result.stderr
    value = json.loads(output.read_text(encoding="utf-8"))
    assert value["indices"] == [0,19]
    assert value["audit"]["status"] == "valid"
    audit_output = tmp_path / "audit.json"
    audit = run_cli("audit","examples/shared_easy.csv",output,"--epsilon",0,"--out",audit_output)
    assert audit.returncode == 0, audit.stderr
    assert json.loads(audit.stdout) == json.loads(audit_output.read_text(encoding="utf-8"))
    assert "NaN" not in output.read_text() and "Infinity" not in output.read_text()


def test_custom_columns(tmp_path):
    source = tmp_path / "custom.csv"
    source.write_text("t,left,right\n0,1,2\n1,2,3\n",encoding="utf-8")
    result = run_cli("compress",source,"--x","t","--a","left","--b","right",
                     "--epsilon",0,"--out",tmp_path/"out.json")
    assert result.returncode == 0, result.stderr


def test_outputs_require_explicit_force_and_never_overwrite_input(tmp_path):
    output = tmp_path / "out.json"
    output.write_text("keep me",encoding="utf-8")
    args = ["compress","examples/shared_easy.csv","--epsilon",0,"--out",output]
    result = run_cli(*args)
    assert result.returncode == 2 and "--force" in result.stderr
    assert output.read_text() == "keep me"
    assert run_cli(*args,"--force").returncode == 0
    source = tmp_path / "input.csv"
    original = "x,A,B\n0,1,2\n1,2,3\n"
    source.write_text(original,encoding="utf-8")
    result = run_cli("compress",source,"--epsilon",0,"--out",source,"--force")
    assert result.returncode == 2 and "different from input" in result.stderr
    assert source.read_text() == original


@pytest.mark.parametrize("content,message",[
    ("time,A,B\n0,1,2\n1,2,3\n","missing column"),
    ("x,A,A\n0,1,2\n1,2,3\n","unique column"),
    ("x,A,B\n2026-01-01,1,2\n2026-01-02,2,3\n","finite numeric"),
    ("x,A,B\n0,NaN,2\n1,2,3\n","finite numeric"),
    ("x,A,B\n0,,2\n1,2,3\n","finite numeric"),
    ("x,A,B\n0,1,2\n0,2,3\n","strictly increasing"),
    ("x,A,B\n0,1,2,99\n1,2,3\n","more fields"),
    ("x,A,B\n0,9007199254740993,2\n1,2,3\n","not exactly representable"),
    ("x,A,B\n0,9.007199254740993e15,2\n1,2,3\n","not exactly representable"),
    ("x,A,B\n0,9007199254740993.0,2\n1,2,3\n","not exactly representable"),
    ("x,A,B\n0,1e-400,2\n1,2,3\n","underflows"),
])
def test_invalid_csv_clear_error(tmp_path,content,message):
    source = tmp_path / "bad.csv"
    source.write_text(content,encoding="utf-8")
    output = tmp_path / "out.json"
    result = run_cli("compress",source,"--epsilon",0,"--out",output)
    assert result.returncode == 2 and message in result.stderr
    assert not output.exists()
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize("epsilon",["nan","inf","-0.1"])
def test_bad_epsilon(tmp_path,epsilon):
    result = run_cli("compress","examples/pair.csv","--epsilon",epsilon,"--out",tmp_path/"result.json")
    assert result.returncode == 2 and "nonnegative" in result.stderr


def test_invalid_result_has_witness_and_exit_one(tmp_path):
    from relispline.demo import SEED_A,SEED_B
    ia,ib = [0,3,9,17,19],[0,6,9,13,19]
    output = tmp_path / "independent.json"
    output.write_text(json.dumps({"a":{"x":ia,"y":[SEED_A[i] for i in ia]},
                                  "b":{"x":ib,"y":[SEED_B[i] for i in ib]}}))
    result = run_cli("audit","examples/pair.csv",output,"--epsilon",100)
    assert result.returncode == 1, result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "invalid" and report["witness"]["kind"] == "relation"
    assert len(report["fabricated_events"]) == 4


def test_json_nan_is_rejected(tmp_path):
    output = tmp_path / "invalid.json"
    output.write_text('{"x":[0,19],"a":[NaN,1],"b":[2,3]}')
    result = run_cli("audit","examples/pair.csv",output,"--epsilon",1)
    assert result.returncode == 2 and "non-finite" in result.stderr


def test_unknown_exit_code_is_distinct(monkeypatch,tmp_path,capsys):
    import relispline
    from relispline.cli import main
    output = tmp_path / "result.json"
    output.write_text("{}")
    monkeypatch.setattr(relispline,"audit_pair",lambda *a,**kw:{"status":"unknown","numeric_policy":"test-policy"})
    assert main(["audit",str(ROOT/"examples/pair.csv"),str(output),"--epsilon","1"]) == 3
    assert json.loads(capsys.readouterr().out)["status"] == "unknown"


def test_demo_is_self_contained_and_refuses_overwrite(tmp_path):
    output = tmp_path / "demo.html"
    result = run_cli("demo","--out",output)
    assert result.returncode == 0, result.stderr
    html = output.read_text(encoding="utf-8")
    assert html.count('<svg class="chart" viewBox="0 0 560 310"') == 10
    assert "17" in html and "Shared uniform" in html and "Event anchors" in html
    assert all(f'id="{control}"' in html for control in ("theme","language","sample","method","viewer-data"))
    assert all(f'"{language}":' in html for language in ("zh","en","ja"))
    assert "localStorage" in html and "prefers-color-scheme" in html
    assert '<footer' not in html and '<h1' not in html
    assert '<script src=' not in html and 'https://' not in html
    before = output.read_bytes()
    assert run_cli("demo","--out",output).returncode == 2
    assert output.read_bytes() == before
    assert run_cli("demo","--out",output,"--force").returncode == 0


def test_benchmark_command_executes_bounded_smoke_subset(tmp_path):
    output = tmp_path / "smoke"
    result = run_cli("benchmark","--profile","smoke","--out",output,"--methods","uniform")
    assert result.returncode == 0, result.stderr
    manifest = json.loads((output/"manifest.json").read_text())
    assert manifest["profile"] == "smoke" and manifest["case_count_scheduled"] == 8
    assert manifest["methods"] == ["uniform"] and manifest["complete"] is True
    rows = [json.loads(line) for line in (output/"raw.jsonl").read_text().splitlines()]
    assert len(rows) == 8 and all(row["method"] == "uniform" for row in rows)
    assert run_cli("benchmark","--profile","smoke","--out",output,"--methods","uniform").returncode == 2
