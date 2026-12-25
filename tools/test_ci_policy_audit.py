#!/usr/bin/env python3
"""Regressions for the network-free native CI policy auditor."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "ci_policy_audit.py"
ENGINEERING_TEST = ROOT / "tools" / "engineering-test.py"


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"FAIL cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


AUDIT = load_module(TOOL, "ci_policy_audit")
SELECTOR = load_module(ENGINEERING_TEST, "engineering_test_cost")


def fail(message: str) -> None:
    raise SystemExit(f"FAIL {message}")


def write_repo(
    root: Path,
    *,
    workflows: dict[str, str],
    mapped: list[str],
    scenarios: list[dict],
) -> None:
    engineering = root / ".engineering"
    engineering.mkdir(parents=True, exist_ok=True)
    project = {
        "engineering_system": {
            "version": "1.6.5",
            "native_ci_workflows": mapped,
        }
    }
    (engineering / "project.yaml").write_text(yaml.safe_dump(project), encoding="utf-8")
    (engineering / "tests.yaml").write_text(
        yaml.safe_dump({"version": 1, "scenarios": scenarios}),
        encoding="utf-8",
    )
    workflow_dir = root / ".github" / "workflows"
    workflow_dir.mkdir(parents=True, exist_ok=True)
    for name, body in workflows.items():
        (workflow_dir / name).write_text(body, encoding="utf-8")


def run_audit(root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(TOOL), "--root", str(root)],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )


def findings(result: subprocess.CompletedProcess[str]) -> list[str]:
    """Exit-relevant lines; notes are asserted by their own tests."""
    return [
        line for line in result.stdout.splitlines()
        if not line.startswith(("ADVISORY ", "AUDIT_SCOPE "))
    ]


def notes(result: subprocess.CompletedProcess[str]) -> list[str]:
    return [
        line for line in result.stdout.splitlines()
        if line.startswith(("ADVISORY ", "AUDIT_SCOPE "))
    ]


def assert_pass(root: Path, label: str) -> None:
    result = run_audit(root)
    if result.returncode != 0:
        fail(f"{label} expected PASS, got {result.returncode}: {result.stdout} {result.stderr}")
    if findings(result) != ["VIOLATIONS=0"]:
        fail(f"{label} expected VIOLATIONS=0, got {result.stdout!r}")


def test_drlink_shape_reports_five_violations() -> None:
    overlap = "name: native\non:\n  push:\n  pull_request:\njobs:\n  test:\n    runs-on: ubuntu-latest\n"
    lint = (
        "name: native\n"
        "on:\n"
        "  push:\n"
        "  pull_request:\n"
        "jobs:\n"
        "  test:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - run: './tests/run-all.sh'\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        write_repo(
            root,
            workflows={
                "lint.yml": lint,
                "macos-client.yml": overlap,
                "windows-client.yml": overlap,
                "unmapped.yml": overlap,
            },
            mapped=[
                ".github/workflows/lint.yml",
                ".github/workflows/macos-client.yml",
                ".github/workflows/windows-client.yml",
            ],
            scenarios=[
                {
                    "id": "ADOPTED-TEST-001",
                    "level": "integration",
                    "command": "bash tests/run-all.sh",
                    "triggers": ["affected"],
                    "release_gate": True,
                }
            ],
        )
        loaded = yaml.safe_load((root / ".github" / "workflows" / "lint.yml").read_text(encoding="utf-8"))
        if True not in loaded:
            fail("DRLink fixture did not parse bare on as boolean True")
        result = run_audit(root)
        expected = [
            "VIOLATIONS=5",
            "DUPLICATE_NATIVE_CI .github/workflows/lint.yml",
            "DUPLICATE_NATIVE_CI .github/workflows/macos-client.yml",
            "DUPLICATE_NATIVE_CI .github/workflows/windows-client.yml",
            'EXPENSIVE_DEFAULT_GATE ADOPTED-TEST-001 cost=expensive triggers=[affected] command="bash tests/run-all.sh"',
            "EXPENSIVE_PR_WORKFLOW .github/workflows/lint.yml scenario=ADOPTED-TEST-001 "
            'cost=expensive command="bash tests/run-all.sh" triggers=[affected]',
        ]
        if result.returncode == 0:
            fail(f"DRLink shape expected nonzero, got {result.stdout!r}")
        if findings(result) != expected:
            fail(f"DRLink shape mismatch:\n{result.stdout}")


def test_pr_only_cheap_passes() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        write_repo(
            root,
            workflows={
                "unit.yml": "name: unit\non:\n  pull_request:\njobs:\n  test:\n    runs-on: ubuntu-latest\n",
            },
            mapped=[".github/workflows/unit.yml"],
            scenarios=[
                {
                    "id": "UNIT-001",
                    "level": "unit",
                    "command": "python3 -m unittest",
                    "triggers": ["affected", "pr"],
                    "release_gate": True,
                }
            ],
        )
        assert_pass(root, "PR-only cheap")


def test_tags_only_push_plus_pr_passes() -> None:
    body = (
        "name: release\n"
        "on:\n"
        "  push:\n"
        "    tags:\n"
        "      - v*\n"
        "  pull_request:\n"
        "jobs:\n"
        "  test:\n"
        "    runs-on: ubuntu-latest\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        write_repo(
            root,
            workflows={"release.yml": body},
            mapped=[".github/workflows/release.yml"],
            scenarios=[
                {
                    "id": "REL-001",
                    "level": "e2e",
                    "cost": "expensive",
                    "command": "bash tests/run-all.sh",
                    "triggers": ["release"],
                    "release_gate": True,
                }
            ],
        )
        assert_pass(root, "tags-only push + PR")


def test_workflow_dispatch_and_schedule_pass() -> None:
    body = (
        "name: nightly\n"
        "on:\n"
        "  workflow_dispatch:\n"
        "  schedule:\n"
        "    - cron: '0 0 * * *'\n"
        "jobs:\n"
        "  test:\n"
        "    runs-on: ubuntu-latest\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        write_repo(
            root,
            workflows={"nightly.yml": body},
            mapped=[".github/workflows/nightly.yml"],
            scenarios=[
                {
                    "id": "NIGHTLY-001",
                    "level": "performance",
                    "command": "bash tests/run-all.sh",
                    "triggers": ["preflight"],
                    "release_gate": True,
                }
            ],
        )
        assert_pass(root, "workflow_dispatch/schedule")


def test_effective_cost_matches_engineering_test() -> None:
    samples = [
        {"level": "static"},
        {"level": "unit"},
        {"level": "component"},
        {"level": "feature"},
        {"level": "integration"},
        {"level": "ux"},
        {"level": "lifecycle"},
        {"level": "performance"},
        {"level": "e2e"},
        {"level": "unknown"},
        {},
        {"level": "static", "cost": "expensive"},
        {"level": "e2e", "cost": "cheap"},
        {"level": "integration", "cost": "medium"},
        {"cost": "  cheap  "},
    ]
    for scenario in samples:
        expected = SELECTOR.scenario_cost(scenario)
        observed = AUDIT.scenario_cost(scenario)
        if observed != expected:
            fail(f"cost mismatch for {scenario}: auditor={observed} selector={expected}")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        write_repo(
            root,
            workflows={
                "unit.yml": (
                    "name: unit\n"
                    "on:\n"
                    "  pull_request:\n"
                    "jobs:\n"
                    "  test:\n"
                    "    runs-on: ubuntu-latest\n"
                    "    steps:\n"
                    "      - run: ./tests/run-all.sh\n"
                    "      - run: python3 -m unittest\n"
                    "      - run: python3 -m unittest component\n"
                ),
            },
            mapped=[".github/workflows/unit.yml"],
            scenarios=[
                {
                    "id": "OVERRIDE-EXPENSIVE",
                    "level": "static",
                    "cost": "expensive",
                    "command": "bash tests/run-all.sh",
                    "triggers": ["release"],
                    "release_gate": True,
                },
                {
                    "id": "OVERRIDE-CHEAP",
                    "level": "e2e",
                    "cost": "cheap",
                    "command": "python3 -m unittest",
                    "triggers": ["release"],
                    "release_gate": True,
                },
                {
                    "id": "LEVEL-MEDIUM",
                    "level": "feature",
                    "command": "python3 -m unittest component",
                    "triggers": ["release"],
                    "release_gate": True,
                },
            ],
        )
        result = run_audit(root)
        lines = findings(result)
        if result.returncode == 0 or lines != [
            "VIOLATIONS=1",
            "EXPENSIVE_PR_WORKFLOW .github/workflows/unit.yml scenario=OVERRIDE-EXPENSIVE "
            'cost=expensive command="bash tests/run-all.sh" triggers=[release]',
        ]:
            fail(f"explicit cost override mismatch:\n{result.stdout}")


def test_expensive_affected_not_invoked_reports_default_gate() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        write_repo(
            root,
            workflows={
                "unit.yml": (
                    "name: unit\n"
                    "on:\n"
                    "  pull_request:\n"
                    "jobs:\n"
                    "  test:\n"
                    "    runs-on: ubuntu-latest\n"
                    "    steps:\n"
                    "      - run: python3 -m unittest\n"
                ),
                "release.yml": (
                    "name: release\n"
                    "on:\n"
                    "  push:\n"
                    "    branches:\n"
                    "      - main\n"
                    "jobs:\n"
                    "  full:\n"
                    "    runs-on: ubuntu-latest\n"
                    "    steps:\n"
                    "      - run: ./tests/run-all.sh\n"
                ),
            },
            mapped=[
                ".github/workflows/unit.yml",
                ".github/workflows/release.yml",
            ],
            scenarios=[
                {
                    "id": "UX-001",
                    "level": "ux",
                    "command": "bash tests/run-all.sh",
                    "triggers": ["affected"],
                    "release_gate": True,
                }
            ],
        )
        result = run_audit(root)
        expected = [
            "VIOLATIONS=1",
            'EXPENSIVE_DEFAULT_GATE UX-001 cost=expensive triggers=[affected] command="bash tests/run-all.sh"',
        ]
        if result.returncode == 0 or findings(result) != expected:
            fail(f"expensive affected not invoked mismatch:\n{result.stdout}")


def test_bash_vs_dot_slash_unconditional_pr_fails() -> None:
    if AUDIT.shell_commands("bash tests/run-all.sh") != ([("tests/run-all.sh",)], True):
        fail("bash script normalization mismatch")
    if AUDIT.shell_commands("./tests/run-all.sh") != ([("tests/run-all.sh",)], True):
        fail("./ script normalization mismatch")
    if AUDIT.shell_commands("sh ./tests/run-all.sh --suite ux") != (
        [("tests/run-all.sh", "--suite", "ux")],
        True,
    ):
        fail("sh ./ args normalization mismatch")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        write_repo(
            root,
            workflows={
                "lint.yml": (
                    "name: lint\n"
                    "on:\n"
                    "  pull_request:\n"
                    "jobs:\n"
                    "  test:\n"
                    "    runs-on: ubuntu-latest\n"
                    "    steps:\n"
                    "      - run: ./tests/run-all.sh\n"
                ),
            },
            mapped=[".github/workflows/lint.yml"],
            scenarios=[
                {
                    "id": "ADOPTED-TEST-001",
                    "level": "integration",
                    "command": "bash tests/run-all.sh",
                    "triggers": ["release"],
                    "release_gate": True,
                }
            ],
        )
        result = run_audit(root)
        expected = [
            "VIOLATIONS=1",
            "EXPENSIVE_PR_WORKFLOW .github/workflows/lint.yml scenario=ADOPTED-TEST-001 "
            'cost=expensive command="bash tests/run-all.sh" triggers=[release]',
        ]
        if result.returncode == 0 or findings(result) != expected:
            fail(f"bash vs ./ unconditional PR mismatch:\n{result.stdout}")


FULL_SUITE = {
    "id": "ADOPTED-TEST-001",
    "level": "integration",
    "command": "bash tests/run-all.sh",
    "triggers": ["release"],
    "release_gate": True,
}


def audit_job(job: dict, scenario: dict = FULL_SUITE) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        body = yaml.safe_dump({"on": {"pull_request": None}, "jobs": {"test": job}})
        write_repo(
            root,
            workflows={"lint.yml": body},
            mapped=[".github/workflows/lint.yml"],
            scenarios=[scenario],
        )
        return run_audit(root)


def expect_full_suite(job: dict, label: str, *, reported: bool, scenario: dict = FULL_SUITE) -> None:
    result = audit_job(job, scenario)
    hit = any(line.startswith("EXPENSIVE_PR_WORKFLOW ") for line in findings(result))
    if hit is not reported or (result.returncode != 0) is not reported:
        fail(f"{label}: reported={hit} expected={reported}\n{result.stdout}{result.stderr}")


def test_conditions_are_evaluated_for_a_pull_request() -> None:
    cases = {
        "github.event_name == 'pull_request'": True,
        "${{ github.event_name == 'pull_request' }}": True,
        "success()": True,
        "github.event_name == 'push' || github.event_name == 'pull_request'": True,
        "github.event_name != 'pull_request'": False,
        "github.event_name == 'push'": False,
        "needs.detect.outputs.backend == 'true'": False,
        "github.event_name == 'pull_request' && github.base_ref == 'release'": False,
    }
    for condition, reported in cases.items():
        step = {"run": "./tests/run-all.sh"}
        expect_full_suite({"steps": [{**step, "if": condition}]}, f"step if {condition}", reported=reported)
        expect_full_suite({"if": condition, "steps": [step]}, f"job if {condition}", reported=reported)
    result = audit_job({"steps": [{"run": "./tests/run-all.sh", "if": "needs.d.outputs.b == 'true'"}]})
    if not any("pr_steps_read=0 conditional=1 not_read=0" in line for line in notes(result)):
        fail(f"undecided condition is not visible in the audit scope:\n{result.stdout}")


def test_executed_full_suite_is_found_in_plain_shell() -> None:
    executed = [
        "./tests/run-all.sh | tee log",
        "./tests/run-all.sh && echo ok",
        "./tests/run-all.sh > log 2>&1",
        "echo start; ./tests/run-all.sh",
        "bash -lc './tests/run-all.sh'",
        "CI=1 bash tests/run-all.sh",
        "out=$(bash tests/run-all.sh)",
        "set -euo pipefail\n# note's\n./tests/run-all.sh\n",
        "test -d a || exit 1\n./tests/run-all.sh\n",
        "true || true && ./tests/run-all.sh",
    ]
    for run in executed:
        expect_full_suite({"steps": [{"run": run}]}, repr(run), reported=True)
    for run in (
        "echo ./tests/run-all.sh",
        "# ./tests/run-all.sh",
        "./tests/run-all.sh --suite ux",
        "test -f done || ./tests/run-all.sh",
        "cat > ./tests/run-all.sh",
    ):
        expect_full_suite({"steps": [{"run": run}]}, repr(run), reported=False)


def test_multi_command_release_gate_is_matched_as_a_whole() -> None:
    scenario = {**FULL_SUITE, "command": "bash -lc 'tests/run-all.sh && scripts/govern.sh'"}
    both = {"steps": [{"run": "./tests/run-all.sh"}, {"run": "bash scripts/govern.sh"}]}
    expect_full_suite(both, "both commands", reported=True, scenario=scenario)
    expect_full_suite({"steps": both["steps"][:1]}, "one command", reported=False, scenario=scenario)


def test_push_and_pull_request_overlap_table() -> None:
    cases = [
        (None, True),
        ({"branches": ["**"]}, True),
        ({"branches": "*"}, True),
        ({"branches": []}, True),
        ({"branches-ignore": ["docs/**"]}, True),
        ({"tags": ["v*"], "branches-ignore": ["docs/**"]}, True),
        ({"tags-ignore": ["v*"], "branches": ["**"]}, True),
        ({"paths": ["src/**"]}, True),
        ({"branches": ["main"]}, False),
        ({"tags": ["v*"]}, False),
        ({"tags-ignore": ["v0*"]}, False),
        ({"tags": ["v*"], "branches": ["main"]}, False),
    ]
    for push, expected in cases:
        if (AUDIT.duplicate_native_ci("x.yml", {"on": {"push": push, "pull_request": None}}) is not None) is not expected:
            fail(f"push/pull_request overlap for push={push!r} is not {expected}")


def test_unread_shell_is_counted_not_passed_silently() -> None:
    for run in (
        "if [ -x ./tests/run-all.sh ]; then\n  ./tests/run-all.sh\nfi\n",
        "cat <<EOF\nx\nEOF\n",
        "(cd a && ./tests/run-all.sh)",
        "echo 'unbalanced",
        "echo `date`",
        "bash -c 'if true; then ./tests/run-all.sh; fi'",
        "echo $(if true; then ./tests/run-all.sh; fi)",
    ):
        result = audit_job({"steps": [{"run": run}]})
        if findings(result) != ["VIOLATIONS=0"]:
            fail(f"unread shell must not guess a violation: {run!r}\n{result.stdout}")
        if not any("pr_steps_read=0 conditional=0 not_read=1" in line for line in notes(result)):
            fail(f"unread shell hidden from the audit scope: {run!r}\n{result.stdout}")


def test_inputs_that_disable_the_audit_are_violations() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        write_repo(
            root,
            workflows={},
            mapped=[".github/workflows/gone.yml"],
            scenarios=[{**FULL_SUITE, "level": "unit", "cost": "high", "triggers": ["pr"]}],
        )
        result = run_audit(root)
        if result.returncode != 1 or findings(result) != [
            "VIOLATIONS=2",
            "MISSING_MAPPED_WORKFLOW .github/workflows/gone.yml",
            'INVALID_SCENARIO_COST ADOPTED-TEST-001 cost="high" allowed=cheap|medium|expensive',
        ]:
            fail(f"silently disabled audit input:\n{result.stdout}")


def test_advisories_report_without_failing() -> None:
    shared = "bash scripts/test/backend.sh \"$(command -v python3)\""
    full = {"on": {"pull_request": None}, "jobs": {"t": {"steps": [{"run": shared + " full", "if": "needs.d.outputs.b == 'true'"}]}}}
    fast = {"on": {"pull_request": None}, "jobs": {"t": {"steps": [{"run": shared}]}}}
    other = {"on": {"pull_request": None}, "jobs": {}}
    closed = {"on": {"pull_request": {"types": ["closed"]}}, "jobs": {}}
    scenarios = [
        {"id": f"PR-{index}", "level": "integration", "cost": "medium", "triggers": ["pr", "affected"], "command": "true"}
        for index in range(12)
    ] + [{"id": "HAND-1", "level": "unit", "triggers": ["manual"], "command": "true"}]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        write_repo(
            root,
            workflows={
                "full.yml": yaml.safe_dump(full),
                "fast.yml": yaml.safe_dump(fast),
                "other.yml": yaml.safe_dump(other),
                "closed.yml": yaml.safe_dump(closed),
            },
            mapped=[".github/workflows/full.yml", ".github/workflows/fast.yml", "", ".github/workflows/fast.yml"],
            scenarios=scenarios,
        )
        result = run_audit(root)
        if result.returncode != 0 or findings(result) != ["VIOLATIONS=0"]:
            fail(f"advisories changed the exit status:\n{result.stdout}")
        if notes(result) != [
            "ADVISORY PR_ALWAYS_NOT_CHEAP always=12 selective=0 total=13 not_cheap=12 "
            "ids=" + ",".join(f"PR-{index}" for index in range(10)) + ",+2",
            "ADVISORY UNSELECTABLE_TRIGGER ids=HAND-1",
            "ADVISORY PR_SCRIPT_OVERLAP scripts/test/backend.sh "
            "workflows=.github/workflows/fast.yml,.github/workflows/full.yml",
            "ADVISORY UNMAPPED_PR_WORKFLOW count=1 paths=.github/workflows/other.yml",
            "AUDIT_SCOPE mapped_workflows=2 pr_steps_read=1 conditional=1 not_read=0",
        ]:
            fail(f"advisory output mismatch:\n{result.stdout}")


def test_vocabulary_matches_the_manifest_schema() -> None:
    schema = json.loads((ROOT / "schemas/tests.schema.json").read_text(encoding="utf-8"))
    props = schema["properties"]["scenarios"]["items"]["properties"]
    if set(props["cost"]["enum"]) != set(AUDIT.COST_RANK):
        fail("auditor cost values drifted from the manifest schema")
    if set(props["triggers"]["items"]["enum"]) != AUDIT.TRIGGERS:
        fail("auditor triggers drifted from the manifest schema")


def test_cheap_pr_command_passes() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        write_repo(
            root,
            workflows={
                "unit.yml": (
                    "name: unit\n"
                    "on:\n"
                    "  pull_request:\n"
                    "jobs:\n"
                    "  test:\n"
                    "    runs-on: ubuntu-latest\n"
                    "    steps:\n"
                    "      - run: python3 -m unittest\n"
                ),
            },
            mapped=[".github/workflows/unit.yml"],
            scenarios=[
                {
                    "id": "UNIT-001",
                    "level": "unit",
                    "command": "python3 -m unittest",
                    "triggers": ["pr"],
                    "release_gate": True,
                }
            ],
        )
        assert_pass(root, "cheap PR command")


def test_script_args_must_match() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        write_repo(
            root,
            workflows={
                "lint.yml": (
                    "name: lint\n"
                    "on:\n"
                    "  pull_request:\n"
                    "jobs:\n"
                    "  test:\n"
                    "    runs-on: ubuntu-latest\n"
                    "    steps:\n"
                    "      - run: ./tests/run-all.sh --suite ux\n"
                ),
            },
            mapped=[".github/workflows/lint.yml"],
            scenarios=[
                {
                    "id": "ADOPTED-TEST-001",
                    "level": "integration",
                    "command": "bash tests/run-all.sh",
                    "triggers": ["release"],
                    "release_gate": True,
                }
            ],
        )
        assert_pass(root, "script args differ")


def test_adoption_compliance_calls_runtime_auditor() -> None:
    workflow_path = ROOT / ".github" / "workflows" / "adoption-compliance.yml"
    document = yaml.safe_load(workflow_path.read_text(encoding="utf-8"))
    steps = document["jobs"]["compliance"]["steps"]
    checkout_pin = "actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803"
    if steps[0].get("uses") != checkout_pin:
        fail(f"caller checkout changed: {steps[0].get('uses')!r}")
    if "actions/setup-python@" not in str(steps[1].get("uses") or ""):
        fail("setup-python step moved")
    if steps[2].get("run") != (
        "python -m pip install --disable-pip-version-check "
        "-r .engineering/requirements-engineering-system.txt"
    ):
        fail("managed pinned dependency installation changed")
    if steps[3].get("run") != "test ! -e .engineering-system-runtime":
        fail(f"runtime path guard missing: {steps[3].get('run')!r}")
    runtime_checkout = steps[4]
    runtime_with = runtime_checkout.get("with") or {}
    if runtime_checkout.get("uses") != checkout_pin:
        fail(f"called-workflow checkout is not SHA-pinned: {runtime_checkout.get('uses')!r}")
    if runtime_with.get("repository") != "${{ job.workflow_repository }}":
        fail(f"called-workflow repository context mismatch: {runtime_with.get('repository')!r}")
    if runtime_with.get("ref") != "${{ job.workflow_sha }}":
        fail(f"called-workflow SHA context mismatch: {runtime_with.get('ref')!r}")
    if runtime_with.get("path") != ".engineering-system-runtime":
        fail(f"runtime checkout path mismatch: {runtime_with.get('path')!r}")
    if runtime_with.get("persist-credentials") is not False:
        fail("runtime checkout must set persist-credentials false")
    expected_sparse = (
        "tools/ci_policy_audit.py\n"
        "tools/check-adoption.py\n"
        "tools/adopt.py\n"
        "tools/current_packet_issue.py\n"
        "tools/handoff_contract.py\n"
        "tools/execution_profile.py\n"
        "tools/context_epoch.py\n"
        "tools/engineering-context.py\n"
        "tools/governance_floor.py\n"
        "tools/implementation_preflight.py\n"
        "tools/terminal_completion_notify.py\n"
        "tools/work_packet_authority.py\n"
        ".engineering/project.yaml\n"
        ".engineering/execution-profile.yaml\n"
        ".engineering/requirements-engineering-system.txt\n"
        "schemas/execution-profile.schema.json\n"
        ".github/ISSUE_TEMPLATE/ai-work-packet.md\n"
        "templates/AGENTS.md\n"
    )
    if runtime_with.get("sparse-checkout") != expected_sparse:
        fail(f"sparse checkout mismatch: {runtime_with.get('sparse-checkout')!r}")
    if runtime_with.get("sparse-checkout-cone-mode") is not False:
        fail("sparse checkout cone mode must be false")
    if steps[5].get("run") != "python .engineering-system-runtime/tools/ci_policy_audit.py --root .":
        fail(f"auditor invocation mismatch: {steps[5].get('run')!r}")
    validation = steps[6].get("run") or ""
    for required in (
        "python .engineering-system-runtime/tools/check-adoption.py",
        '--expected-baseline "$CALLED_WORKFLOW_SHA"',
        "--expected-mode adopted",
        "--require-current-policy",
    ):
        if required not in validation:
            fail(f"adoption validation invocation is missing {required!r}")
    for marker in (
        "import json",
        "def scenario_cost",
        "def pull_request_can_overlap_push",
        "def push_overlaps_unfiltered",
        "CI policy: DUPLICATE_NATIVE_CI",
        "CI policy: EXPENSIVE_DEFAULT_GATE",
    ):
        if marker in validation:
            fail(f"duplicated inline policy helper remains: {marker}")


def test_closed_pull_request_skips_expensive_pr_workflow() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        write_repo(
            root,
            workflows={
                "closed.yml": (
                    "name: closed\n"
                    "on:\n"
                    "  pull_request:\n"
                    "    types:\n"
                    "      - closed\n"
                    "jobs:\n"
                    "  test:\n"
                    "    runs-on: ubuntu-latest\n"
                    "    steps:\n"
                    "      - run: ./tests/run-all.sh\n"
                ),
            },
            mapped=[".github/workflows/closed.yml"],
            scenarios=[
                {
                    "id": "ADOPTED-TEST-001",
                    "level": "integration",
                    "command": "bash tests/run-all.sh",
                    "triggers": ["affected"],
                    "release_gate": True,
                }
            ],
        )
        result = run_audit(root)
        expected = [
            "VIOLATIONS=1",
            'EXPENSIVE_DEFAULT_GATE ADOPTED-TEST-001 cost=expensive triggers=[affected] command="bash tests/run-all.sh"',
        ]
        lines = findings(result)
        if any(line.startswith("EXPENSIVE_PR_WORKFLOW ") for line in lines):
            fail(f"closed pull_request emitted EXPENSIVE_PR_WORKFLOW:\n{result.stdout}")
        if result.returncode == 0 or lines != expected:
            fail(f"closed pull_request mismatch:\n{result.stdout}")


def test_list_form_on_overlaps() -> None:
    body = "name: lint\non: [push, pull_request]\njobs:\n  test:\n    runs-on: ubuntu-latest\n"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        write_repo(
            root,
            workflows={"lint.yml": body},
            mapped=[".github/workflows/lint.yml"],
            scenarios=[],
        )
        result = run_audit(root)
        if findings(result) != [
            "VIOLATIONS=1",
            "DUPLICATE_NATIVE_CI .github/workflows/lint.yml",
        ]:
            fail(f"list-form on mismatch:\n{result.stdout}")


def main() -> int:
    test_drlink_shape_reports_five_violations()
    test_pr_only_cheap_passes()
    test_tags_only_push_plus_pr_passes()
    test_workflow_dispatch_and_schedule_pass()
    test_effective_cost_matches_engineering_test()
    test_expensive_affected_not_invoked_reports_default_gate()
    test_bash_vs_dot_slash_unconditional_pr_fails()
    test_conditions_are_evaluated_for_a_pull_request()
    test_executed_full_suite_is_found_in_plain_shell()
    test_multi_command_release_gate_is_matched_as_a_whole()
    test_push_and_pull_request_overlap_table()
    test_unread_shell_is_counted_not_passed_silently()
    test_inputs_that_disable_the_audit_are_violations()
    test_advisories_report_without_failing()
    test_vocabulary_matches_the_manifest_schema()
    test_cheap_pr_command_passes()
    test_script_args_must_match()
    test_adoption_compliance_calls_runtime_auditor()
    test_closed_pull_request_skips_expensive_pr_workflow()
    test_list_form_on_overlaps()
    print("CI_POLICY_AUDIT_TESTS=PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
