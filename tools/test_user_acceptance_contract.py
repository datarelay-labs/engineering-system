import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "user_acceptance_contract.py"
CONTRACT_REL = "standards/USER_ACCEPTANCE.md"
HEAD = subprocess.check_output(
    ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True
).strip()
DIGEST = hashlib.sha256(
    subprocess.check_output(["git", "-C", str(ROOT), "show", f"{HEAD}:{CONTRACT_REL}"])
).hexdigest()


def evidence(gate: str) -> dict:
    return {
        "schema_version": 1,
        "gate": gate,
        "run_id": "run-1",
        "candidate_head": HEAD,
        "contract_path": CONTRACT_REL,
        "contract_sha256": DIGEST,
        "contract_dirty": False,
        "final_status": "PASS",
        "head_unchanged": True,
        "executor": "EXECUTION_PROFILE",
        "runtime": "CHATGPT_CHAT",
        "final_auditor": "EXECUTION_PROFILE",
        "direct_persona_execution": True,
        "actual_user_surface": True,
        "scripted_user_substitution": False,
        "finding_accumulation_complete": True,
        "evidence_ledger_schema": "PASS",
        "summary_derived_from_ledger": True,
        "report_consistency": "PASS",
        "mandatory_total": 3,
        "mandatory_pass": 3,
        "mandatory_fail": 0,
        "mandatory_partial": 0,
        "mandatory_blocked": 0,
        "unresolved_blocking_findings": 0,
        "capability_coverage_pct": 100 if gate == "SURFACE_RECONCILIATION" else 0,
        "public_surface_coverage_pct": 100 if gate == "SURFACE_RECONCILIATION" else 0,
        "use_case_coverage_pct": 100 if gate == "FULL_USER_E2E" else 0,
        "real_effect_coverage_pct": 100 if gate == "FULL_USER_E2E" else 0,
        "cleanup_status": "PASS" if gate == "FULL_USER_E2E" else "NOT_APPLICABLE",
    }


def human_owner_evidence(gate: str) -> dict:
    """Test-shaped evidence; actor/provenance is intentionally NOT authenticated."""
    data = evidence(gate)
    data["user_execution_mode"] = "HUMAN_OWNER_WITH_CHATGPT_AUDIT"
    data["executor"] = "HUMAN_OWNER"
    data["human_owner_evidence"] = {
        "candidate_head": HEAD,
        "contract_sha256": DIGEST,
        "run_id": "run-1",
        "owner_instruction_reference":
            "https://github.com/datarelay-labs/engineering-system/issues/341#issuecomment-123",
        "owner_observation_reference":
            "https://github.com/datarelay-labs/engineering-system/issues/341#issuecomment-124",
        "chatgpt_audit_reference":
            "https://github.com/datarelay-labs/engineering-system/issues/341#issuecomment-125",
        "chatgpt_audit_claim": "PASS",
        "client": {
            "kind": "CHROME",
            "name": "Chrome",
            "version": "135.0.1.2",
            "target": "https://example.test",
            "process_observation_reference":
                "https://github.com/datarelay-labs/engineering-system/issues/341#issuecomment-126"
        },
        "started_at": "2026-10-12T00:00:00Z",
        "completed_at": "2026-10-12T00:10:00Z",
        "operator_reported_cleanup": (
            "PASS" if gate == "FULL_USER_E2E" else "NOT_APPLICABLE"
        ),
        "scenarios": [
            {
                "id": f"MISSION-{n}",
                "executed_at": f"2026-10-12T00:0{n}:00Z",
                "result": "PASS",
                "expected": f"Scenario {n} succeeds through real UI",
                "observed": f"Scenario {n} user-observed outcome",
                "evidence_reference":
                    f"https://github.com/datarelay-labs/engineering-system/issues/341#issuecomment-{200+n}",
                "screenshot_sha256": "a" * 64 if n == 1 else None,
                "readback_reference": (
                    None if n == 1 else
                    f"https://github.com/datarelay-labs/engineering-system/issues/341#issuecomment-{300+n}"
                ),
            } for n in (1, 2, 3)
        ],
    }
    return data


class UserAcceptanceTests(unittest.TestCase):
    def run_tool(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["python3", str(TOOL), *args, "--root", str(ROOT)],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

    def write(self, base: Path, name: str, data: dict) -> Path:
        path = base / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_explicit_human_owner_lane_remains_structural_only(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            surface = self.write(root, "human-surface.json",
                                 human_owner_evidence("SURFACE_RECONCILIATION"))
            e2e = self.write(root, "human-e2e.json",
                             human_owner_evidence("FULL_USER_E2E"))
            for item in (surface, e2e):
                cp = self.run_tool("validate-gate", "--evidence", str(item))
                self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
                self.assertIn("USER_ACCEPTANCE_GATE_STRUCTURAL=PASS", cp.stdout)
                self.assertIn("HUMAN_OWNER_ATTESTATION=UNVERIFIED", cp.stdout)
                self.assertIn("CHATGPT_AUDIT_PROVENANCE=UNVERIFIED", cp.stdout)
                self.assertIn("USER_GATE_EXECUTION_PASS=NOT_ESTABLISHED", cp.stdout)
            close = self.run_tool("quality-close", "--surface-evidence", str(surface),
                                  "--e2e-evidence", str(e2e))
            self.assertEqual(close.returncode, 0, close.stdout + close.stderr)
            self.assertIn("PRODUCT_QUALITY_CLOSURE=BLOCK", close.stdout)
            self.assertIn("CANDIDATE_FREEZE_ELIGIBLE=NO", close.stdout)

            # Atlas can keep a genuine AI-driven Surface Reconciliation and
            # opt into human-owner actions for Full User E2E only.
            self.write(root, "human-surface.json", evidence("SURFACE_RECONCILIATION"))
            mixed = self.run_tool("quality-close", "--surface-evidence", str(surface),
                                  "--e2e-evidence", str(e2e))
            self.assertEqual(mixed.returncode, 0, mixed.stdout + mixed.stderr)
            self.assertIn("SURFACE_EXECUTOR_CLAIM=EXECUTION_PROFILE", mixed.stdout)
            self.assertIn("E2E_EXECUTOR_CLAIM=HUMAN_OWNER", mixed.stdout)
            self.assertIn("PRODUCT_QUALITY_CLOSURE=BLOCK", mixed.stdout)

    def test_human_owner_git_origin_is_independent_of_evidence(self) -> None:
        from unittest.mock import patch
        from user_acceptance_contract import _committed_repository_origin, ContractError
        # Known local Git remotes are accepted in HTTPS and SSH forms; neither
        # a caller-selected evidence URL nor an untrusted non-GitHub remote is.
        with patch("user_acceptance_contract._git",
                   return_value="git@github.com:datarelay-labs/engineering-system.git"):
            self.assertEqual(
                _committed_repository_origin(ROOT), "datarelay-labs/engineering-system"
            )
        with patch("user_acceptance_contract._git",
                   return_value="https://attacker.test/datarelay-labs/engineering-system.git"):
            with self.assertRaisesRegex(ContractError, "ORIGIN_UNAVAILABLE"):
                _committed_repository_origin(ROOT)

    def test_human_owner_untrusted_claims_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            valid = human_owner_evidence("FULL_USER_E2E")
            def blocked(data: dict, expect: str = "USER_ACCEPTANCE=BLOCK") -> None:
                path = self.write(root, "invalid-human.json", data)
                cp = self.run_tool("validate-gate", "--evidence", str(path))
                self.assertEqual(cp.returncode, 3, cp.stdout + cp.stderr)
                self.assertIn(expect, cp.stdout)

            # Neither new legacy-mode defaults nor spoofed fields can authorize
            # human execution or an alternate coding runtime.
            stale = dict(valid)
            del stale["user_execution_mode"]
            blocked(stale)
            spoof = json.loads(json.dumps(valid))
            spoof["executor"] = "EXECUTION_PROFILE"
            blocked(spoof, "HUMAN_OWNER_EXECUTOR_REQUIRED")
            spoof = json.loads(json.dumps(valid))
            spoof["runtime"] = "CODEX"
            blocked(spoof, "EXECUTION_PROFILE_RUNTIME_MISMATCH")
            spoof = json.loads(json.dumps(valid))
            spoof["owner_authenticated"] = True
            blocked(spoof)
            spoof = json.loads(json.dumps(valid))
            spoof["human_owner_evidence"]["human_identity_verified"] = True
            blocked(spoof)
            spoof = json.loads(json.dumps(valid))
            spoof.pop("human_owner_evidence")
            blocked(spoof, "HUMAN_OWNER_EVIDENCE_MISSING")

            # Bind the human observation to the exact candidate, committed
            # contract and run identity; no URL/boolean alone is trustworthy.
            for field, value in (
                ("candidate_head", "b" * 40),
                ("contract_sha256", "b" * 64),
                ("run_id", "another-run"),
            ):
                spoof = json.loads(json.dumps(valid))
                spoof["human_owner_evidence"][field] = value
                blocked(spoof, "HUMAN_OWNER_" + field.upper() + "_MISMATCH")
            for field in ("owner_instruction_reference", "owner_observation_reference",
                          "chatgpt_audit_reference"):
                spoof = json.loads(json.dumps(valid))
                spoof["human_owner_evidence"][field] = ""
                blocked(spoof)

            for mutate in (
                lambda d: d["human_owner_evidence"]["scenarios"].pop(),
                lambda d: d["human_owner_evidence"]["scenarios"][1].update({"id": "MISSION-1"}),
                lambda d: d["human_owner_evidence"]["scenarios"][0].update({"result": "BLOCKED"}),
                lambda d: d["human_owner_evidence"]["scenarios"][0].update({
                    "screenshot_sha256": None, "readback_reference": None
                }),
                lambda d: d["human_owner_evidence"]["scenarios"][0].update({
                    "executed_at": "2026-10-13T00:02:00Z"
                }),
                lambda d: d["human_owner_evidence"]["scenarios"][0].update({
                    "evidence_reference": "https://fake.example/x"
                }),
                lambda d: d["human_owner_evidence"]["client"].update({
                    "target": "http://external.example/?api_key=secret"
                }),
                lambda d: d["human_owner_evidence"]["client"].update({
                    "target": "http://[invalid"
                }),
                lambda d: d["human_owner_evidence"]["client"].update({
                    "process_observation_reference": "https://github.com/other/repo/issues/1#issuecomment-2"
                }),
                lambda d: d["human_owner_evidence"].update({
                    "chatgpt_audit_claim": "TRUSTED_OWNER"
                }),
                lambda d: d["human_owner_evidence"].update({
                    "owner_instruction_reference": "https://example.test/?token=secret"
                }),
                lambda d: d.update({"scripted_user_substitution": True}),
                lambda d: d.update({"mandatory_pass": 2}),
                lambda d: d.update({"final_auditor": "HUMAN_OWNER"}),
            ):
                spoof = json.loads(json.dumps(valid))
                mutate(spoof)
                blocked(spoof)

            # An attacker-controlled repo can offer internally consistent
            # GitHub-looking references. It MUST NOT qualify as evidence for
            # the candidate's independently resolved Git origin repository.
            spoof = json.loads(json.dumps(valid))
            foreign = "https://github.com/attacker/false-e2e/issues/1#issuecomment-"
            human = spoof["human_owner_evidence"]
            for idx, field in enumerate((
                "owner_instruction_reference", "owner_observation_reference",
                "chatgpt_audit_reference"
            )):
                human[field] = foreign + str(idx + 11)
            human["client"]["process_observation_reference"] = foreign + "14"
            for idx, scenario in enumerate(human["scenarios"]):
                scenario["evidence_reference"] = foreign + str(101 + idx)
                if scenario["readback_reference"]:
                    scenario["readback_reference"] = foreign + str(201 + idx)
            blocked(spoof, "HUMAN_OWNER_REFERENCE_REPOSITORY_MISMATCH")

            # Legacy AI mode rejects a forged nested human receipt and an
            # explicitly claimed human-mode executor.
            ai = evidence("FULL_USER_E2E")
            ai["human_owner_evidence"] = valid["human_owner_evidence"]
            blocked(ai, "HUMAN_OWNER_EVIDENCE_UNEXPECTED")

    def test_machine_check_is_structural_only(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            surface = self.write(base, "surface.json", evidence("SURFACE_RECONCILIATION"))
            e2e = self.write(base, "e2e.json", evidence("FULL_USER_E2E"))
            cp = self.run_tool("validate-gate", "--evidence", str(surface))
            self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
            self.assertIn("USER_ACCEPTANCE_GATE_STRUCTURAL=PASS", cp.stdout)
            self.assertIn("USER_GATE_EXECUTION_PASS=NOT_ESTABLISHED", cp.stdout)
            cp = self.run_tool(
                "quality-close",
                "--surface-evidence", str(surface),
                "--e2e-evidence", str(e2e),
            )
            self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
            self.assertIn("PRODUCT_QUALITY_CLOSURE_STRUCTURAL=PASS", cp.stdout)
            self.assertIn("EXECUTOR_PROVENANCE=UNVERIFIED", cp.stdout)
            self.assertIn("CANDIDATE_FREEZE_ELIGIBLE=NO", cp.stdout)

    def test_chatgpt_direct_persona_is_mandatory(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            data = evidence("SURFACE_RECONCILIATION")
            data["direct_persona_execution"] = False
            path = self.write(Path(d), "surface.json", data)
            cp = self.run_tool("validate-gate", "--evidence", str(path))
            self.assertEqual(cp.returncode, 3)
            self.assertIn("PERSONA_EXECUTION_CLAIM_INVALID", cp.stdout)

    def test_repeated_json_keys_cannot_shadow_a_failure(self) -> None:
        clean = json.dumps(evidence("FULL_USER_E2E"))
        cases = [
            clean.replace('"final_status": "PASS"', '"final_status": "FAIL", "final_status": "PASS"'),
            clean.replace('"mandatory_fail": 0', '"mandatory_fail": 1, "mandatory_fail": 0'),
            clean.replace('"final_status": "PASS"', '"final_status": "PASS", "final_status": "PASS"'),
        ]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "e2e.json"
            path.write_text(clean, encoding="utf-8")
            surface = self.write(Path(d), "surface.json", evidence("SURFACE_RECONCILIATION"))
            for args in (["validate-gate", "--evidence", str(path)],
                         ["quality-close", "--surface-evidence", str(surface), "--e2e-evidence", str(path)]):
                path.write_text(clean, encoding="utf-8")
                self.assertEqual(self.run_tool(*args).returncode, 0)
                for text in cases:
                    with self.subTest(command=args[0], case=cases.index(text)):
                        self.assertNotEqual(text, clean)
                        path.write_text(text, encoding="utf-8")
                        cp = self.run_tool(*args)
                        self.assertEqual(cp.returncode, 3, cp.stdout + cp.stderr)
                        self.assertIn("DUPLICATE_JSON_KEY", cp.stdout)

    def test_surface_requires_full_coverage(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            data = evidence("SURFACE_RECONCILIATION")
            data["public_surface_coverage_pct"] = 99
            path = self.write(Path(d), "surface.json", data)
            cp = self.run_tool("validate-gate", "--evidence", str(path))
            self.assertEqual(cp.returncode, 3)
            self.assertIn("PUBLIC_SURFACE_COVERAGE_INCOMPLETE", cp.stdout)

    def test_stale_candidate_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            data = evidence("SURFACE_RECONCILIATION")
            data["candidate_head"] = "c" * 40
            path = self.write(Path(d), "surface.json", data)
            cp = self.run_tool("validate-gate", "--evidence", str(path))
            self.assertEqual(cp.returncode, 3)
            self.assertIn("CANDIDATE_HEAD_NOT_CURRENT", cp.stdout)


    def test_runtime_comes_from_committed_candidate_profile(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            for rel in (CONTRACT_REL, ".engineering/execution-profile.yaml"):
                target = root / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(subprocess.check_output(
                    ["git", "-C", str(ROOT), "show", f"{HEAD}:{rel}"]))
            subprocess.run(["git", "-C", str(root), "add", "."], check=True)
            subprocess.run(["git", "-C", str(root), "-c", "user.name=Test",
                            "-c", "user.email=test@example.invalid",
                            "commit", "-qm", "candidate"], check=True)
            candidate = subprocess.check_output(
                ["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
            profile = root / ".engineering/execution-profile.yaml"
            profile.write_text(profile.read_text().replace("primary: CHATGPT_CHAT", "primary: CODEX"))
            data = evidence("SURFACE_RECONCILIATION")
            data["candidate_head"] = candidate
            path = self.write(root, "evidence.json", data)
            def run():
                return subprocess.run(["python3", str(TOOL), "validate-gate",
                                       "--root", str(root), "--evidence", str(path)],
                                      capture_output=True, text=True)
            cp = run()
            self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
            data["runtime"] = "CODEX"
            self.write(root, "evidence.json", data)
            cp = run()
            self.assertEqual(cp.returncode, 3, cp.stdout + cp.stderr)
            self.assertIn("EXECUTION_PROFILE_RUNTIME_MISMATCH", cp.stdout)

    def test_e2e_requires_real_effect_and_cleanup(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            data = evidence("FULL_USER_E2E")
            data["real_effect_coverage_pct"] = 80
            data["cleanup_status"] = "FAIL"
            path = self.write(Path(d), "e2e.json", data)
            cp = self.run_tool("validate-gate", "--evidence", str(path))
            self.assertEqual(cp.returncode, 3)
            self.assertIn("REAL_EFFECT_COVERAGE_INCOMPLETE", cp.stdout)
            self.assertIn("CLEANUP_NOT_PASS", cp.stdout)
    def test_scripted_substitution_and_blocked_mandatory_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            data = evidence("SURFACE_RECONCILIATION")
            data["scripted_user_substitution"] = True
            data["mandatory_pass"] = 2
            data["mandatory_blocked"] = 1
            path = self.write(Path(d), "surface.json", data)
            cp = self.run_tool("validate-gate", "--evidence", str(path))
            self.assertEqual(cp.returncode, 3)
            self.assertIn("SCRIPTED_USER_SUBSTITUTION", cp.stdout)
            self.assertIn("MANDATORY_BLOCKED_NONZERO", cp.stdout)

class AutomatedE2ETests(unittest.TestCase):
    """Use disposable real Git candidates; no claimed actual user-gate PASS."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.git("init", "-q")
        (self.root / ".engineering").mkdir()
        (self.root / "docs").mkdir()
        (self.root / "docs/e2e.md").write_text("Reviewed fixture contract\n")
        (self.root / "docs/surface.md").write_text("Reviewed surface contract\n")
        profile = ROOT / ".engineering/execution-profile.yaml"
        (self.root / ".engineering/execution-profile.yaml").write_bytes(profile.read_bytes())
        self.release = self.root / ".engineering/release.yaml"
        self.release.write_text(
            "human_equivalent_user_tests_required: true\n"
            "human_equivalent_user_tests:\n"
            "  executor: EXECUTION_PROFILE\n"
            "  contract_version: 2\n"
            "  contract_review_attestation_version: 1\n"
            "  direct_persona_execution_required: true\n"
            "  canonical_contract_read_before_execution_required: true\n"
            "  complete_rerun_after_remediation_required: true\n"
            "  wrapper_user_substitution_forbidden: true\n"
            "  actual_user_surface_required: true\n"
            "  same_candidate_required: true\n"
            "  finding_accumulation_before_remediation: true\n"
            "  same_head_quality_closure_required: true\n"
            "  candidate_freeze_after_quality_closure: true\n"
            "  ci_contract_validation_only: true\n"
            "  evidence_validator: tools/user_acceptance_contract.py\n"
            "  surface_reconciliation:\n"
            "    mandatory: true\n"
            "    minimum_passes: 1\n"
            "    contract: docs/surface.md\n"
            "  full_user_e2e:\n"
            "    minimum_passes: 1\n"
            "    mandatory: true\n"
            "    contract: docs/e2e.md\n"
            "    automated_execution:\n"
            "      allowed: true\n"
            "      inventory: docs/inventory.json\n"
        )
        self.inventory = self.root / "docs/inventory.json"
        self.inventory.write_text(json.dumps({"version": 1, "missions": [
            {"id": "MISSION-1", "execution": "AUTOMATED_NATIVE_RUNNER",
             "expected_effect": "receiver receives data", "test_ref": "tests/receiver.spec.ts"},
            {"id": "MISSION-2", "execution": "AI_DIRECT",
             "expected_effect": "user sees live effect"},
        ]}))
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "candidate")
        self.head = self.git("rev-parse", "HEAD").strip()
        self.digest = hashlib.sha256((self.root / "docs/e2e.md").read_bytes()).hexdigest()

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args], text=True)

    def data(self):
        d = evidence("FULL_USER_E2E")
        d.update(candidate_head=self.head, contract_path="docs/e2e.md",
                 contract_sha256=self.digest, mandatory_total=2, mandatory_pass=2,
                 user_execution_mode="AUTOMATED_USER_E2E", executor="AUTOMATED_NATIVE_RUNNER",
                 direct_persona_execution=False)
        d["automated_e2e_evidence"] = {
            "candidate_head": self.head, "contract_sha256": self.digest, "run_id": d["run_id"],
            "inventory_path": "docs/inventory.json",
            "inventory_sha256": hashlib.sha256(self.inventory.read_bytes()).hexdigest(),
            "native_run_reference": "fixture-native-run", "audit_reference": "fixture-audit",
            "cleanup_reference": "fixture-cleanup",
            "reports": [{"reference": "fixture-report", "sha256": "a" * 64}],
            "scenarios": [
                {"id": mid, "execution": mode, "result": "PASS",
                 "action_reference": "fixture-action", "outcome_reference": "fixture-outcome"}
                for mid, mode in [("MISSION-1", "AUTOMATED_NATIVE_RUNNER"), ("MISSION-2", "AI_DIRECT")]
            ]
        }
        return d

    def write(self, data, name="run.json"):
        p = self.root / name
        p.write_text(json.dumps(data))
        return p

    def run_tool(self, *args):
        return subprocess.run(["python3", str(TOOL), *args, "--root", str(self.root)],
                              text=True, capture_output=True)

    def check(self, d, reason=None):
        cp = self.run_tool("validate-gate", "--evidence", str(self.write(d)))
        if reason:
            self.assertEqual(cp.returncode, 3, cp.stdout + cp.stderr)
            self.assertIn(reason, cp.stdout)
        else:
            self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
            self.assertIn("AUTOMATED_NATIVE_PROVENANCE=UNVERIFIED", cp.stdout)
            self.assertIn("USER_GATE_EXECUTION_PASS=NOT_ESTABLISHED", cp.stdout)

    def test_opt_in_is_structural_only_and_preserves_release_boundary(self):
        d = self.data()
        self.check(d)
        surface = evidence("SURFACE_RECONCILIATION")
        surface.update(candidate_head=self.head, contract_path="docs/e2e.md", contract_sha256=self.digest)
        cp = self.run_tool("quality-close", "--surface-evidence", str(self.write(surface,"surface.json")),
                           "--e2e-evidence", str(self.write(d)))
        self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
        for item in ["AUTOMATED_NATIVE_PROVENANCE=UNVERIFIED", "PRODUCT_QUALITY_CLOSURE=BLOCK",
                     "CANDIDATE_FREEZE_ELIGIBLE=NO", "AUTHORIZES_RELEASE=NO"]:
            self.assertIn(item, cp.stdout)

    def direct(self, gate):
        d = evidence(gate)
        d.update(candidate_head=self.head, contract_path="docs/e2e.md", contract_sha256=self.digest)
        return d

    def test_acting_user_is_separate_from_the_final_auditor(self):
        acting = {"runtime": "ANOTHER_AGENT", "audit_reference": "audit-1"}
        for gate in ("SURFACE_RECONCILIATION", "FULL_USER_E2E"):
            cp = self.run_tool("validate-gate", "--evidence",
                               str(self.write({**self.direct(gate), "acting_user": acting})))
            self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
            self.assertIn("USER_GATE_EXECUTION_PASS=NOT_ESTABLISHED", cp.stdout)
            self.assertIn("ACTING_USER_CLAIM=ANOTHER_AGENT", cp.stdout)
            for change, reason in (
                ({"runtime": "ANOTHER_AGENT"}, "EXECUTION_PROFILE_RUNTIME_MISMATCH"),
                ({"acting_user": {**acting, "runtime": "CHATGPT_CHAT"}}, "ACTING_USER_NOT_SEPARATE"),
                ({"acting_user": {**acting, "runtime": "CURSOR"}}, "ACTING_USER_RUNTIME_DISABLED"),
                ({"acting_user": {**acting, "audit_reference": " "}}, "ACTING_USER_AUDIT_REFERENCE_MISSING"),
                ({"mandatory_pass": 2, "mandatory_fail": 1}, "MANDATORY_COVERAGE_INCOMPLETE"),
                ({"scripted_user_substitution": True}, "SCRIPTED_USER_SUBSTITUTION"),
                ({"actual_user_surface": False}, "ACTUAL_USER_SURFACE_MISSING"),
                ({"candidate_head": "c" * 40}, "CANDIDATE_HEAD_NOT_CURRENT"),
            ):
                d = {**self.direct(gate), "acting_user": acting, **change}
                self.check(d, reason)
        mixed = {**self.data(), "acting_user": acting}
        self.check(mixed)
        mixed["automated_e2e_evidence"]["scenarios"][1]["execution"] = "AUTOMATED_NATIVE_RUNNER"
        self.check(mixed, "ACTING_USER_WITHOUT_DIRECT_MISSION")
        self.check({**self.data(), "acting_user": {"runtime": "ANOTHER_AGENT"}}, "SCHEMA")

    def test_invalid_coverage_and_claims(self):
        for mutation, reason in [
            (lambda d: d.update(gate="SURFACE_RECONCILIATION"), "AUTOMATED_E2E_FULL_GATE_ONLY"),
            (lambda d: d.update(executor="EXECUTION_PROFILE"), "EXECUTOR_CLAIM_INVALID"),
            (lambda d: d.update(direct_persona_execution=True), "PERSONA_EXECUTION_CLAIM_INVALID"),
            (lambda d: d.update(scripted_user_substitution=True), "SCRIPTED_USER_SUBSTITUTION"),
            (lambda d: d.update(real_effect_coverage_pct=99), "REAL_EFFECT_COVERAGE_INCOMPLETE"),
            (lambda d: d.update(cleanup_status="FAIL"), "CLEANUP_NOT_PASS"),
            (lambda d: d["automated_e2e_evidence"].update(run_id="stale"), "AUTOMATED_E2E_RUN_ID_MISMATCH"),
            (lambda d: d["automated_e2e_evidence"].update(inventory_sha256="b"*64), "AUTOMATED_E2E_INVENTORY_SHA256_MISMATCH"),
            (lambda d: d["automated_e2e_evidence"]["scenarios"].pop(), "AUTOMATED_E2E_INVENTORY_COVERAGE_MISMATCH"),
            (lambda d: d["automated_e2e_evidence"]["scenarios"][1].update(execution="AUTOMATED_NATIVE_RUNNER"), "AUTOMATED_E2E_INVENTORY_COVERAGE_MISMATCH"),
            (lambda d: d["automated_e2e_evidence"]["scenarios"][1].update(id="MISSION-1"), "AUTOMATED_E2E_SCENARIO_DUPLICATE"),
            (lambda d: d["automated_e2e_evidence"]["scenarios"][0].update(result="BLOCKED"), "AUTOMATED_E2E_SCENARIO_NOT_PASS"),
            (lambda d: d["automated_e2e_evidence"]["scenarios"][0].update(outcome_reference=" "), "AUTOMATED_E2E_SCENARIO_EVIDENCE_MISSING"),
            (lambda d: d.pop("automated_e2e_evidence"), "AUTOMATED_E2E_EVIDENCE_MISSING"),
        ]:
            with self.subTest(reason=reason):
                d = self.data()
                mutation(d)
                self.check(d, reason)

    def test_incomplete_reviewed_profile_cannot_enable_automation(self):
        original = self.release.read_text()
        for before, after, reason in [
            ("contract_review_attestation_version: 1", "contract_review_attestation_version: true", "AUTOMATED_E2E_REVIEWED_V2_PROFILE_REQUIRED"),
            ("contract_version: 2", "contract_version: 1", "AUTOMATED_E2E_REVIEWED_V2_PROFILE_REQUIRED"),
            ("direct_persona_execution_required: true", "direct_persona_execution_required: false", "AUTOMATED_E2E_REVIEWED_V2_PROFILE_REQUIRED"),
            ("wrapper_user_substitution_forbidden: true", "wrapper_user_substitution_forbidden: false", "AUTOMATED_E2E_REVIEWED_V2_PROFILE_REQUIRED"),
            ("surface_reconciliation:\n    mandatory: true", "surface_reconciliation:\n    mandatory: false", "AUTOMATED_E2E_SURFACE_GATE_REQUIRED"),
            ("full_user_e2e:\n    minimum_passes: 1", "full_user_e2e:\n    minimum_passes: 0", "AUTOMATED_E2E_NOT_OPTED_IN"),
        ]:
            with self.subTest(before=before):
                self.release.write_text(original.replace(before, after))
                self.git("add", ".engineering/release.yaml")
                self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "invalid opt-in profile")
                self.head = self.git("rev-parse", "HEAD").strip()
                self.check(self.data(), reason)

    def test_repeated_inventory_key_cannot_hide_required_missions(self):
        text = self.inventory.read_text()
        self.inventory.write_text('{"missions": [{"id": "HIDDEN", "execution": "AI_DIRECT"}], ' + text[1:])
        self.git("add", "docs/inventory.json")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "repeated key")
        self.head = self.git("rev-parse", "HEAD").strip()
        self.check(self.data(), "AUTOMATED_E2E_COMMITTED_INVENTORY_UNAVAILABLE")

    def test_uncommitted_opt_in_and_dirty_inventory_cannot_grant_mode(self):
        d = self.data()
        self.release.write_text(self.release.read_text().replace("allowed: true", "allowed: false"))
        self.check(d, "AUTOMATED_E2E_COMMITTED_PROFILE_UNAVAILABLE")
        self.git("add", ".engineering/release.yaml")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "no opt-in")
        self.head = self.git("rev-parse", "HEAD").strip()
        self.check(self.data(), "AUTOMATED_E2E_NOT_OPTED_IN")
        self.git("checkout", "-q", "HEAD~1")
        self.head = self.git("rev-parse", "HEAD").strip()
        d = self.data()
        self.inventory.write_text(self.inventory.read_text()+" ")
        self.check(d, "AUTOMATED_E2E_COMMITTED_INVENTORY_UNAVAILABLE")


if __name__ == "__main__":
    unittest.main()
