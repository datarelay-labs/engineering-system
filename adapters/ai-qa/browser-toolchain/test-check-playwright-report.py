#!/usr/bin/env python3
"""Offline adversarial regressions for report consistency, not actual product E2E."""
import copy
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("checker", Path(__file__).with_name("check-playwright-report.py"))
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


def case(name="journey", group=None, project="chromium"):
    return {"file": "tests/flow.spec.ts", "title": ([group] if group else []) + [name],
            "project": project}


def report(name="journey", group=None, project="chromium"):
    test = {"projectName": project, "status": "expected", "expectedStatus": "passed",
            "results": [{"status": "passed", "retry": 0, "errors": []}]}
    spec = {"file": "tests/flow.spec.ts", "title": name, "ok": True, "tests": [test]}
    root = {"title": "tests/flow.spec.ts", "file": "tests/flow.spec.ts"}
    if group:
        root["suites"] = [{"title": group, "file": root["file"], "specs": [spec]}]
    else:
        root["specs"] = [spec]
    return {"errors": [], "suites": [root],
            "stats": {"expected": 1, "unexpected": 0, "skipped": 0, "flaky": 0}}


def inventory(*cases):
    return {"version": 1, "required": list(cases)}


class CheckerTests(unittest.TestCase):
    def test_native_shape_and_nested_group(self):
        self.assertEqual(checker.validate(inventory(case()), [report()]), 1)
        self.assertEqual(checker.validate(inventory(case(group="admin")), [report(group="admin")]), 1)

    def test_nested_title_equal_to_file_and_spec_identity(self):
        title = "tests/flow.spec.ts"
        self.assertEqual(checker.validate(inventory(case(group=title)), [report(group=title)]), 1)
        r = report()
        r["suites"][0]["specs"][0]["file"] = "tests/wrong.spec.ts"
        with self.assertRaises(checker.ReportError):
            checker.validate(inventory(case()), [r])

    def test_shards_and_projects(self):
        self.assertEqual(checker.validate(inventory(case(), case(project="firefox")),
                                          [report(), report(project="firefox")]), 2)

    def test_missing_or_unexpected_test_even_when_counts_are_green(self):
        for expected in [inventory(case("different")), inventory(case(), case("missing"))]:
            with self.subTest(expected=expected), self.assertRaises(checker.ReportError):
                checker.validate(expected, [report()])

    def test_duplicate_shard_or_inventory(self):
        with self.assertRaises(checker.ReportError):
            checker.validate(inventory(case()), [report(), report()])
        with self.assertRaises(checker.ReportError):
            checker.validate(inventory(case(), case()), [report()])

    def test_reject_fail_skip_expected_failure_and_flake(self):
        for status, expected in [("unexpected", "passed"), ("skipped", "skipped"),
                                 ("expected", "failed"), ("flaky", "passed")]:
            r = report()
            t = r["suites"][0]["specs"][0]["tests"][0]
            t.update(status=status, expectedStatus=expected)
            with self.subTest(status=status, expected=expected), self.assertRaises(checker.ReportError):
                checker.validate(inventory(case()), [r])

    def test_reject_retry_or_inconsistent_stats(self):
        for mutation in ["retry", "stats", "global_errors", "attempt_errors", "missing_attempt", "bool_count"]:
            r = report()
            t = r["suites"][0]["specs"][0]["tests"][0]
            if mutation == "retry":
                t["results"][0]["retry"] = 1
            elif mutation == "stats":
                r["stats"]["expected"] = 2
            elif mutation == "global_errors":
                r["errors"] = [{"message": "global"}]
            elif mutation == "attempt_errors":
                t["results"][0]["errors"] = [{"message": "error"}]
            elif mutation == "missing_attempt":
                t["results"] = []
            else:
                r["stats"]["expected"] = True
            with self.subTest(mutation=mutation), self.assertRaises(checker.ReportError):
                checker.validate(inventory(case()), [r])

    def test_empty_and_invalid_identity(self):
        for expected, reports in [(inventory(), [report()]), (inventory(case()), []),
                                  (inventory(dict(case(), file="../escape")), [report()])]:
            with self.subTest(expected=expected), self.assertRaises(checker.ReportError):
                checker.validate(expected, reports)

    def test_extra_duplicate_case_with_forged_green_summary(self):
        r = report()
        r["suites"][0]["specs"].append(copy.deepcopy(r["suites"][0]["specs"][0]))
        r["stats"]["expected"] = 2
        with self.assertRaises(checker.ReportError):
            checker.validate(inventory(case()), [r])


if __name__ == "__main__":
    unittest.main()
