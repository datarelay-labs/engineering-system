#!/usr/bin/env python3
"""Check a frozen product-owned Playwright scenario inventory against native JSON reports.

This is report consistency evidence, not runtime authentication or user-gate authority.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath


class ReportError(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise ReportError(reason)


def scenario_key(item):
    require(isinstance(item, dict), "SCENARIO_INVALID")
    file = item.get("file")
    require(isinstance(file, str) and bool(file) and "\\" not in file,
            "SCENARIO_FILE_INVALID")
    path = PurePosixPath(file)
    require(not path.is_absolute() and ".." not in path.parts and path.as_posix() == file,
            "SCENARIO_FILE_INVALID")
    titles = item.get("title")
    require(isinstance(titles, list) and bool(titles) and
            all(isinstance(s, str) and s.strip() for s in titles), "SCENARIO_TITLE_INVALID")
    project = item.get("project")
    require(isinstance(project, str) and bool(project.strip()), "SCENARIO_PROJECT_INVALID")
    return file, tuple(titles), project


def inventory_keys(inventory):
    require(isinstance(inventory, dict) and type(inventory.get("version")) is int
            and inventory["version"] == 1, "INVENTORY_VERSION_INVALID")
    required = inventory.get("required")
    require(isinstance(required, list) and bool(required), "INVENTORY_EMPTY")
    keys = [scenario_key(item) for item in required]
    require(len(keys) == len(set(keys)), "INVENTORY_DUPLICATE")
    return set(keys)


def suite_cases(suites, parents=(), file=None):
    require(isinstance(suites, list), "REPORT_SUITES_INVALID")
    for suite in suites:
        require(isinstance(suite, dict), "REPORT_SUITE_INVALID")
        title = suite.get("title")
        require(isinstance(title, str), "REPORT_SUITE_TITLE_INVALID")
        # Root suite identifies the spec file; nested suites are describe titles,
        # even if a describe title happens to equal the file name.
        if file is None:
            require(suite.get("file") == title and bool(title), "REPORT_FILE_SUITE_INVALID")
            current_file, group = title, ()
        else:
            require(suite.get("file", file) == file and bool(title.strip()),
                    "REPORT_DESCRIBE_SUITE_INVALID")
            current_file, group = file, parents + (title,)
        specs = suite.get("specs", [])
        require(isinstance(specs, list), "REPORT_SPECS_INVALID")
        for spec in specs:
            require(isinstance(spec, dict) and spec.get("ok") is True,
                    "REPORT_SPEC_NOT_OK")
            require(spec.get("file") == current_file, "REPORT_SPEC_FILE_MISMATCH")
            tests = spec.get("tests")
            require(isinstance(tests, list) and bool(tests), "REPORT_TESTS_MISSING")
            for test in tests:
                require(isinstance(test, dict), "REPORT_TEST_INVALID")
                key = scenario_key({"file": spec.get("file"),
                                    "title": [*group, spec.get("title")],
                                    "project": test.get("projectName")})
                require(test.get("status") == "expected" and
                        test.get("expectedStatus") == "passed", "REPORT_TEST_NOT_PASS")
                results = test.get("results")
                require(isinstance(results, list) and len(results) == 1,
                        "REPORT_RETRY_OR_MISSING_ATTEMPT")
                attempt = results[0]
                require(isinstance(attempt, dict) and attempt.get("status") == "passed" and
                        type(attempt.get("retry")) is int and attempt["retry"] == 0 and
                        attempt.get("errors") == [], "REPORT_ATTEMPT_NOT_CLEAN")
                yield key
        yield from suite_cases(suite.get("suites", []), group, current_file)


def report_keys(report):
    require(isinstance(report, dict) and report.get("errors") == [],
            "REPORT_GLOBAL_ERRORS_OR_MISSING")
    keys = list(suite_cases(report.get("suites")))
    require(bool(keys) and len(keys) == len(set(keys)), "REPORT_EMPTY_OR_DUPLICATE")
    stats = report.get("stats")
    require(isinstance(stats, dict), "REPORT_STATS_MISSING")
    for field, value in {"expected": len(keys), "skipped": 0, "unexpected": 0, "flaky": 0}.items():
        require(type(stats.get(field)) is int and stats[field] == value,
                "REPORT_STATS_MISMATCH:" + field)
    return set(keys)


def validate(inventory, reports):
    expected = inventory_keys(inventory)
    observed = set()
    require(bool(reports), "REPORTS_MISSING")
    for report in reports:
        current = report_keys(report)
        require(not observed.intersection(current), "REPORT_SHARD_DUPLICATE")
        observed.update(current)
    require(expected == observed, f"INVENTORY_MISMATCH:missing={len(expected-observed)}:extra={len(observed-expected)}")
    return len(observed)


def load(path):
    data = Path(path).read_bytes()
    return json.loads(data), hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True, action="append")
    args = parser.parse_args()
    try:
        inventory, inventory_hash = load(args.inventory)
        reports = [load(path) for path in args.report]
        count = validate(inventory, [report for report, _ in reports])
    except (OSError, ValueError, RecursionError) as exc:
        # Never emit report payloads, test values, or credential-bearing paths.
        print("NATIVE_E2E_REPORT=BLOCK")
        print("REASON=" + (str(exc) if isinstance(exc, ReportError) else type(exc).__name__))
        return 1
    print("NATIVE_E2E_REPORT=CONSISTENT")
    print(f"SCENARIOS={count}")
    print(f"INVENTORY_SHA256={inventory_hash}")
    for i, (_, digest) in enumerate(reports, 1):
        print(f"REPORT_{i}_SHA256={digest}")
    print("RUNTIME_PROVENANCE=NOT_AUTHENTICATED")
    print("USER_GATE_EXECUTION_PASS=NOT_ESTABLISHED")
    print("AUTHORIZES_RELEASE=NO")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
