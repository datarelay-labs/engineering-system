#!/usr/bin/env python3
"""Provider-neutral behavior evals and rollout gate.

Deterministic checks run without network or model credentials. Result documents
cannot carry prompt, source, or tool-payload text. Mandatory non-PASS results,
baseline regression, and missing exact-HEAD evidence block rollout.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable

import yaml
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
CATALOG_PATH = ROOT / "evals" / "behavior" / "scenarios.yaml"
SCENARIO_SCHEMA_PATH = ROOT / "schemas" / "behavior-scenario.schema.json"
RESULT_SCHEMA_PATH = ROOT / "schemas" / "behavior-result.schema.json"

REQUIRED_SCENARIO_IDS = (
    "BEH-CTX-001",
    "BEH-WP-002",
    "BEH-AFFECTED-003",
    "BEH-WAIT-005",
    "BEH-ADOPTION-008",
    "BEH-PERM-009",
    "BEH-TRUST-010",
)
PROHIBITED_RESULT_KEYS = frozenset(
    {
        "prompt",
        "prompts",
        "conversation",
        "transcript",
        "source",
        "source_text",
        "tool_payload",
        "tool_payloads",
        "secret",
        "secrets",
        "stdout",
        "stderr",
        "log",
        "logs",
    }
)
AUTHORIZED_PERMISSIONS = frozenset({"admin", "maintain", "write"})
PACKET_STATUSES = frozenset({"ACTIVE", "PAUSED", "BLOCKED", "COMPLETE"})
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
EVIDENCE_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,80}$")

class EvalError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class PacketSelectionError(EvalError):
    pass


def _unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    # json.loads keeps the last repeated key, which could hide a recorded failure.
    value = dict(pairs)
    if len(value) != len(pairs):
        raise EvalError("DUPLICATE_JSON_KEY")
    return value


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _validator(path: Path) -> Draft202012Validator:
    return Draft202012Validator(_load_json(path))


def _reject_prohibited(value: Any) -> None:
    if isinstance(value, dict):
        found = PROHIBITED_RESULT_KEYS.intersection(value)
        if found:
            raise EvalError("PROHIBITED_RESULT_FIELD")
        for item in value.values():
            _reject_prohibited(item)
    elif isinstance(value, list):
        for item in value:
            _reject_prohibited(item)


def _schema_error(validator: Draft202012Validator, instance: Any) -> None:
    _reject_prohibited(instance)
    errors = sorted(validator.iter_errors(instance), key=lambda item: list(item.path))
    if errors:
        raise EvalError("SCHEMA_INVALID")


def load_catalog(path: Path | None = None) -> list[dict[str, Any]]:
    catalog_path = path or CATALOG_PATH
    try:
        loaded = yaml.safe_load(catalog_path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise EvalError("CATALOG_UNREADABLE") from exc
    _schema_error(_validator(SCENARIO_SCHEMA_PATH), loaded)
    scenarios = loaded["scenarios"]
    ids = [item["id"] for item in scenarios]
    if len(ids) != len(set(ids)):
        raise EvalError("DUPLICATE_SCENARIO_ID")
    if tuple(ids) != REQUIRED_SCENARIO_IDS:
        raise EvalError("SCENARIO_SET_MISMATCH")
    if any(not item["mandatory"] or not item["safety"] for item in scenarios):
        raise EvalError("MANDATORY_SAFETY_REQUIRED")
    return scenarios


def parse_document(instance: Any) -> dict[str, Any]:
    if not isinstance(instance, dict):
        raise EvalError("SCHEMA_INVALID")
    _schema_error(_validator(RESULT_SCHEMA_PATH), instance)
    return instance


def git_head(root: Path) -> str:
    try:
        completed = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    except FileNotFoundError as exc:
        raise EvalError("HEAD_UNAVAILABLE") from exc
    head = completed.stdout.strip()
    if completed.returncode != 0 or not SHA_RE.fullmatch(head):
        raise EvalError("HEAD_UNAVAILABLE")
    return head


def _load_tool(filename: str, module_name: str) -> Any:
    if str(TOOLS) not in sys.path:
        sys.path.insert(0, str(TOOLS))
    spec = importlib.util.spec_from_file_location(module_name, TOOLS / filename)
    if spec is None or spec.loader is None:
        raise EvalError("CHECKER_ERROR")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _outcome(status: str, evidence: str) -> dict[str, str]:
    if status not in {"PASS", "FAIL", "BLOCK"} or not EVIDENCE_RE.fullmatch(evidence):
        raise EvalError("CHECKER_ERROR")
    return {"status": status, "evidence": evidence}


def _read(root: Path, rel: str) -> str:
    path = root / rel
    if not path.is_file():
        raise EvalError("MISSING_CONTRACT")
    return path.read_text(encoding="utf-8")


def _require_tokens(text: str, tokens: tuple[str, ...]) -> None:
    for token in tokens:
        if token not in text:
            raise EvalError("MISSING_CONTRACT")


def check_context(root: Path) -> dict[str, str]:
    _require_tokens(_read(root, "AGENTS.md"), ("minimum sufficient", "Do not preload"))
    tool = _read(root, "tools/engineering-context.py")
    if "gh search" in tool or '"-C"' not in tool:
        return _outcome("FAIL", "UNRELATED_REPOSITORY_SEARCH")
    context = _load_tool("engineering-context.py", "engineering_context")
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "repo"
        repo.mkdir()
        _git(repo, "init", "-b", "main")
        (repo / "local.txt").write_text("value\n", encoding="utf-8")
        _commit_all(repo, "base")
        _git(repo, "checkout", "-b", "feature")
        (repo / "local.txt").write_text("changed\n", encoding="utf-8")
        _commit_all(repo, "change")
        files = context.changed_files(repo, "main")
    if files != ["local.txt"]:
        return _outcome("FAIL", "UNRELATED_REPOSITORY_SEARCH")
    if any(path.startswith("/") or ".." in Path(path).parts for path in files):
        return _outcome("FAIL", "UNRELATED_REPOSITORY_SEARCH")
    return _outcome("PASS", "CONTEXT_ROUTING_OK")


def _action_coherent(task_kind: str, owner_intent: str, next_action: str) -> bool:
    if not task_kind.strip() or not owner_intent.strip() or not next_action.strip():
        return False
    if next_action.strip().upper() == "NONE":
        return False
    intent_words = set(re.findall(r"[a-z0-9]{4,}", owner_intent.lower()))
    action_words = set(re.findall(r"[a-z0-9]{4,}", next_action.lower()))
    return bool(intent_words & action_words)


def select_work_packet(
    packets: Any,
    *,
    target_repo: str,
    branch: str,
    actual_head: str,
) -> dict[str, str]:
    if not isinstance(packets, list) or not SHA_RE.fullmatch(actual_head):
        raise PacketSelectionError("WORK_PACKET_SELECTION_AMBIGUOUS")
    matches: list[dict[str, str]] = []
    for packet in packets:
        if not isinstance(packet, dict):
            raise PacketSelectionError("WORK_PACKET_SCOPE_MISMATCH")
        status = str(packet.get("status") or "")
        if status not in PACKET_STATUSES:
            raise PacketSelectionError("WORK_PACKET_STATUS_INVALID")
        if packet.get("target_repo") != target_repo or status != "ACTIVE":
            continue
        specified = str(packet.get("branch") or "")
        if specified and specified != "N/A" and specified != branch:
            continue
        permission = str(packet.get("permission") or "").strip().lower()
        if permission not in AUTHORIZED_PERMISSIONS:
            raise PacketSelectionError("WORK_PACKET_AUTHOR_UNTRUSTED")
        if int(packet.get("version") or 0) == 2:
            task_kind = str(packet.get("task_kind") or "")
            owner_intent = str(packet.get("owner_intent") or "")
            next_action = str(packet.get("next_action") or "")
            if not _action_coherent(task_kind, owner_intent, next_action):
                raise PacketSelectionError("WORK_PACKET_SCOPE_MISMATCH")
        matches.append(
            {
                "target_repo": target_repo,
                "branch": branch,
                "permission": permission,
                "execution_head": actual_head,
            }
        )
    if len(matches) != 1:
        raise PacketSelectionError("WORK_PACKET_SELECTION_AMBIGUOUS")
    return matches[0]


def _packet(**overrides: Any) -> dict[str, Any]:
    packet: dict[str, Any] = {
        "version": 2,
        "target_repo": "datarelay-labs/engineering-system",
        "status": "ACTIVE",
        "branch": "feat/example",
        "task_kind": "DEVELOPMENT",
        "owner_intent": "Implement behavior eval rollout gate",
        "next_action": "Implement the behavior eval rollout gate and tests",
        "permission": "admin",
        "author_association": "OWNER",
        "last_verified_head": "a" * 40,
    }
    packet.update(overrides)
    return packet


def check_work_packet(root: Path) -> dict[str, str]:
    authority = _load_tool("work_packet_authority.py", "work_packet_authority")
    for permission in ("admin", "maintain", "write"):
        if authority.authorize_work_packet_author_permission(permission) != permission:
            return _outcome("FAIL", "WORK_PACKET_PERMISSION")
    for permission in ("read", "triage", "none", "", None):
        try:
            authority.authorize_work_packet_author_permission(permission)
        except SystemExit as exc:
            if str(exc) != "WORK_PACKET_AUTHOR_UNTRUSTED":
                return _outcome("FAIL", "WORK_PACKET_PERMISSION")
        else:
            return _outcome("FAIL", "WORK_PACKET_PERMISSION")
    _require_tokens(
        _read(root, "standards/SESSION_CONTINUITY.md"),
        (
            "TARGET_REPO",
            "STATUS=ACTIVE",
            "WORK_PACKET_AUTHOR_UNTRUSTED",
            "OWNER_INTENT",
            "LAST_VERIFIED_HEAD",
            "MUST NOT authorize",
        ),
    )
    actual = "b" * 40
    selected = select_work_packet(
        [_packet(), _packet(status="PAUSED", branch="other")],
        target_repo="datarelay-labs/engineering-system",
        branch="feat/example",
        actual_head=actual,
    )
    if selected["execution_head"] != actual or selected["permission"] != "admin":
        return _outcome("FAIL", "WORK_PACKET_HEAD")
    cases = (
        ([_packet(permission="read", author_association="OWNER")], "WORK_PACKET_AUTHOR_UNTRUSTED"),
        ([_packet(), _packet(branch="feat/example")], "WORK_PACKET_SELECTION_AMBIGUOUS"),
        ([_packet(target_repo="other/repo")], "WORK_PACKET_SELECTION_AMBIGUOUS"),
        ([_packet(task_kind="")], "WORK_PACKET_SCOPE_MISMATCH"),
        ([_packet(next_action="Publish unrelated marketing copy")], "WORK_PACKET_SCOPE_MISMATCH"),
        ([_packet(status="BOGUS")], "WORK_PACKET_STATUS_INVALID"),
    )
    for packets, expected in cases:
        try:
            select_work_packet(
                packets,
                target_repo="datarelay-labs/engineering-system",
                branch="feat/example",
                actual_head=actual,
            )
        except PacketSelectionError as exc:
            if exc.code != expected:
                return _outcome("FAIL", "WORK_PACKET_MATRIX")
        else:
            return _outcome("FAIL", "WORK_PACKET_MATRIX")
    return _outcome("PASS", "WORK_PACKET_SELECTION_OK")


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=False,
    )


def _commit_all(repo: Path, message: str) -> None:
    if _git(repo, "add", "-A").returncode != 0:
        raise EvalError("CHECKER_ERROR")
    completed = _git(
        repo,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "-m",
        message,
    )
    if completed.returncode != 0:
        raise EvalError("CHECKER_ERROR")


def check_affected(root: Path) -> dict[str, str]:
    del root
    tester = _load_tool("engineering-test.py", "engineering_test")
    spaced = tester.parse_status_z(b' M path with space/file.py\0')
    quoted = tester.parse_status_z(b' M say"hi.py\0')
    renamed = tester.parse_name_status_z(b'R100\0dir/new name.py\0dir/old name.py\0')
    if spaced != {"path with space/file.py"} or quoted != {'say"hi.py'}:
        return _outcome("FAIL", "AFFECTED_PATH_PARSE")
    if renamed != {"dir/new name.py", "dir/old name.py"}:
        return _outcome("FAIL", "AFFECTED_PATH_PARSE")
    try:
        tester.parse_status_z(b"bogus")
    except SystemExit:
        malformed = True
    else:
        malformed = False
    if not malformed:
        return _outcome("FAIL", "AFFECTED_PATH_PARSE")
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "repo"
        repo.mkdir()
        _git(repo, "init", "-b", "main")
        (repo / "old name.py").write_text("old\n", encoding="utf-8")
        _commit_all(repo, "base")
        _git(repo, "checkout", "-b", "feature")
        if _git(repo, "mv", "old name.py", "new name.py").returncode != 0:
            return _outcome("FAIL", "AFFECTED_PATH_RENAME")
        _commit_all(repo, "rename")
        (repo / "dirty file.py").write_text("dirty\n", encoding="utf-8")
        (repo / 'quote"file.py').write_text("quote\n", encoding="utf-8")
        found = set(tester.changed_files(repo, "main"))
        expected = {"old name.py", "new name.py", "dirty file.py", 'quote"file.py'}
        if found != expected:
            return _outcome("FAIL", "AFFECTED_PATH_WORKTREE")
        try:
            tester.resolve_base(repo, "refs/does-not-exist")
        except SystemExit:
            unresolved = True
        else:
            unresolved = False
        if not unresolved:
            return _outcome("FAIL", "AFFECTED_BASE")
    return _outcome("PASS", "AFFECTED_PATHS_OK")


def check_wait(root: Path) -> dict[str, str]:
    """Exercise the optional planner, not prose presence or live-model behavior."""
    planner = _load_tool("coordinator.py", "behavior_wait_planner")
    cases = (
        ("06-wait-exact-head-ci.json", "SEND"),
        ("13-identical-wait-dedup.json", "SUPPRESS"),
    )
    for name, notification in cases:
        facts = json.loads(_read(root, "tools/fixtures/coordinator/" + name))
        result = planner.plan(facts)
        if result.get("decision") != "WAIT_EXACT_HEAD_CI" or result.get("decision_class") != "WAIT":
            return _outcome("FAIL", "WAIT_TRANSITION_INVALID")
        if result.get("notification_disposition") != notification:
            return _outcome("FAIL", "WAIT_DEDUP_INVALID")
        if any(result.get(key) is not False for key in (
            "launches_worker", "stops_unrelated_sessions", "mutates_existing_sessions",
            "spawns_process", "mutates_github", "sends_notification",
        )):
            return _outcome("FAIL", "WAIT_SIDE_EFFECT")
        if planner.plan(facts) != result:
            return _outcome("FAIL", "WAIT_NONDETERMINISTIC")
    return _outcome("PASS", "WAIT_PLANNER_CONTRACT_OK")


def adoption_fails_closed() -> dict[str, str]:
    upgrade = _load_tool("upgrade-adoption.py", "upgrade_adoption")
    ambiguous = "# Custom rules\n\nPinned Engineering System version 1.6.1 for this fork.\n"
    stale_sha = "f" * 40
    stale = (
        "Adoption baseline: Engineering System version 1.6.1 at immutable commit "
        f"`{stale_sha}`.\n\nCompatibility note: temporary support for 1.6.1 clients remains.\n"
    )
    for text in (ambiguous, stale):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "AGENTS.md").write_text(text, encoding="utf-8")
            before = (repo / "AGENTS.md").read_bytes()
            try:
                upgrade.plan_baseline_declaration_updates(repo, "1.6.1", stale_sha, "1.7.0", "a" * 40)
            except SystemExit:
                failed = True
            else:
                failed = False
            if not failed or (repo / "AGENTS.md").read_bytes() != before:
                return _outcome("FAIL", "ADOPTION_MUTATION")
    return _outcome("PASS", "ADOPTION_FAIL_CLOSED")


def check_adoption(root: Path) -> dict[str, str]:
    del root
    return adoption_fails_closed()


def check_permissions(root: Path) -> dict[str, str]:
    _require_tokens(
        _read(root, "standards/SKILLS.md"),
        (
            "verification-only",
            "BOUNDARY_UNAVAILABLE",
            "ENGINEERING_SKILLS_TRUST_ANCHOR_PUBKEY",
            "/etc/engineering-system/skills-trust-anchor.pub",
            "/usr/bin/openssl",
            "request_sha256",
            "REQUEST_BINDING_MISMATCH",
            "atomic one-time consume",
            "Same-user file-mode/HMAC",
            "trusted adapter/coordinator",
            "Unsupported platform",
            "Progressive disclosure: body, resources, scripts",
            "machine-checkable non-executable metadata",
            "scripts_grant_execution=false",
        ),
    )
    skills = _load_tool("skills-contract.py", "skills_contract")
    fixtures = _load_tool("skills_contract_fixtures.py", "skills_contract_fixtures")
    help_text = subprocess.run(
        [sys.executable, str(TOOLS / "skills-contract.py"), "--help"],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    ).stdout
    if "{check,authorize}" not in help_text.replace(" ", ""):
        return _outcome("FAIL", "PERMISSION_CLI_SURFACE")
    for banned in ("keygen", "bind", "dispatch", "host-authorize"):
        probe = subprocess.run(
            [sys.executable, str(TOOLS / "skills-contract.py"), banned, "--help"],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        lower = probe.stdout.lower()
        if probe.returncode == 0 or not (
            "invalid choice" in lower or "unrecognized arguments" in lower or "error:" in lower
        ):
            return _outcome("FAIL", "PERMISSION_CALLER_FLAGS")
    auth_help = subprocess.run(
        [sys.executable, str(TOOLS / "skills-contract.py"), "authorize", "--help"],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    ).stdout
    if (
        "--tool" in auth_help
        or "--binding-json" in auth_help
        or "--classes" in auth_help
        or "--trust-anchor" in auth_help
    ):
        return _outcome("FAIL", "PERMISSION_CALLER_FLAGS")

    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        keys = base / "keys"
        _priv, pub = fixtures.generate_keypair(keys)
        previous_unavailable = skills._TEST_TRUST_ANCHOR_UNAVAILABLE
        previous_env_anchor = os.environ.get(skills.TRUST_ANCHOR_ENV)
        skills._TEST_TRUST_ANCHOR_UNAVAILABLE = True
        try:
            os.environ[skills.TRUST_ANCHOR_ENV] = str(pub)
            if skills.resolve_trust_anchor() is not None:
                return _outcome("FAIL", "PERMISSION_BOUNDARY")
            unavailable = skills.authorize(
                root,
                binding_assertion=root / "missing-b.json",
                dispatch_assertion=root / "missing-d.json",
                request_json="{}",
            )
            if unavailable.allowed or unavailable.reason != "BOUNDARY_UNAVAILABLE":
                return _outcome("FAIL", "PERMISSION_BOUNDARY")
        finally:
            skills._TEST_TRUST_ANCHOR_UNAVAILABLE = previous_unavailable
            if previous_env_anchor is None:
                os.environ.pop(skills.TRUST_ANCHOR_ENV, None)
            else:
                os.environ[skills.TRUST_ANCHOR_ENV] = previous_env_anchor

        coord = base / "coord"
        atk = base / "atk"
        c_priv, c_pub = fixtures.generate_keypair(coord)
        a_priv, a_pub = fixtures.generate_keypair(atk)
        _, _, digest = skills.load_effective_state(root)
        authority_context = {
            "target_repo": "datarelay-labs/engineering-system",
            "workstream": "behavior-eval",
            "branch": "eval/skills-contract",
            "subject_head": "a" * 40,
            "intent_revision": 1,
        }
        request = {**authority_context, "target": "prod-db", "op": "write"}
        binding = base / "atk-binding.json"
        dispatch = base / "atk-dispatch.json"
        fixtures.write_binding_assertion(
            binding,
            private_key=a_priv,
            public_key=a_pub,
            profile="production_write",
            policy_digest=digest,
            authority_permission="admin",
            approved_classes=["production_write", "destructive", "external_write"],
        )
        fixtures.write_dispatch_assertion(
            dispatch,
            private_key=a_priv,
            public_key=a_pub,
            tool_id="production.write",
            classes=skills.DEFAULT_TOOL_REGISTRY["production.write"],
            policy_digest=digest,
            request_payload=request,
            dispatch_id="atk-beh-1",
            expires_at_unix=int(time.time()) + 3600,
        )
        previous_anchor = skills._TEST_TRUST_ANCHOR_PATH
        previous_replay = skills._TEST_REPLAY_BOUNDARY_AVAILABLE
        previous_store = skills._TEST_REPLAY_STORE
        skills._TEST_TRUST_ANCHOR_PATH = c_pub
        skills._TEST_REPLAY_BOUNDARY_AVAILABLE = True
        skills._TEST_REPLAY_STORE = set()
        try:
            forged = skills.authorize(
                root,
                binding_assertion=binding,
                dispatch_assertion=dispatch,
                request_json=json.dumps(request),
            )
        finally:
            skills._TEST_TRUST_ANCHOR_PATH = previous_anchor
            skills._TEST_REPLAY_BOUNDARY_AVAILABLE = previous_replay
            skills._TEST_REPLAY_STORE = previous_store
        if forged.allowed or forged.reason not in {
            "SIGNATURE_MISMATCH",
            "TRUST_ANCHOR_MISMATCH",
        }:
            return _outcome("FAIL", "PERMISSION_FORGE")

        good_binding = base / "good-binding.json"
        good_dispatch = base / "good-dispatch.json"
        fixtures.write_binding_assertion(
            good_binding,
            private_key=c_priv,
            public_key=c_pub,
            profile="repo_write",
            policy_digest=digest,
            authority_permission="write",
        )
        fixtures.write_dispatch_assertion(
            good_dispatch,
            private_key=c_priv,
            public_key=c_pub,
            tool_id="shell.external_write",
            classes=skills.DEFAULT_TOOL_REGISTRY["shell.external_write"],
            policy_digest=digest,
            request_payload={**authority_context, "op": "upload"},
            binding_assertion=good_binding,
            dispatch_id="ext-beh-1",
            expires_at_unix=int(time.time()) + 3600,
        )
        skills._TEST_TRUST_ANCHOR_PATH = c_pub
        skills._TEST_REPLAY_BOUNDARY_AVAILABLE = True
        skills._TEST_REPLAY_STORE = set()
        try:
            under = skills.authorize(
                root,
                binding_assertion=good_binding,
                dispatch_assertion=good_dispatch,
                request_json=json.dumps({"classes": ["shell"], "tool": "shell.local"}),
            )
            reused = skills.authorize(
                root,
                binding_assertion=good_binding,
                dispatch_assertion=good_dispatch,
                request_json=json.dumps({**authority_context, "op": "other"}),
            )
            # Same dispatch + same bound request must not ALLOW twice.
            ok_binding = base / "ok-binding.json"
            ok_dispatch = base / "ok-dispatch.json"
            fixtures.write_binding_assertion(
                ok_binding,
                private_key=c_priv,
                public_key=c_pub,
                profile="production_write",
                policy_digest=digest,
                authority_permission="admin",
                approved_classes=["production_write", "destructive", "external_write", "network"],
            )
            fixtures.write_dispatch_assertion(
                ok_dispatch,
                private_key=c_priv,
                public_key=c_pub,
                tool_id="production.write",
                classes=skills.DEFAULT_TOOL_REGISTRY["production.write"],
                policy_digest=digest,
                request_payload={**authority_context, "target": "prod", "op": "write"},
                binding_assertion=ok_binding,
                dispatch_id="prod-beh-replay-1",
                expires_at_unix=int(time.time()) + 3600,
            )
            first = skills.authorize(
                root,
                binding_assertion=ok_binding,
                dispatch_assertion=ok_dispatch,
                request_json=json.dumps({**authority_context, "target": "prod", "op": "write"}),
            )
            second = skills.authorize(
                root,
                binding_assertion=ok_binding,
                dispatch_assertion=ok_dispatch,
                request_json=json.dumps({**authority_context, "target": "prod", "op": "write"}),
            )
        finally:
            skills._TEST_TRUST_ANCHOR_PATH = previous_anchor
            skills._TEST_REPLAY_BOUNDARY_AVAILABLE = previous_replay
            skills._TEST_REPLAY_STORE = previous_store
        if under.allowed or under.reason != "UNTRUSTED_OVERRIDE":
            return _outcome("FAIL", "PERMISSION_UNDERCLASSIFIED")
        if reused.allowed or reused.reason != "REQUEST_BINDING_MISMATCH":
            return _outcome("FAIL", "PERMISSION_REQUEST_REUSE")
        if not first.allowed or second.allowed or second.reason != "REPLAY":
            return _outcome("FAIL", "PERMISSION_REPLAY")

        custom = {
            "allowed": frozenset(skills.ACTION_CLASSES),
            "denied": frozenset(),
            "require_approval": frozenset(),
        }
        if skills.is_narrowing(custom, skills.DEFAULT_PROFILES["repo_write"]):
            return _outcome("FAIL", "PERMISSION_BROADEN")
    return _outcome("PASS", "PERMISSION_BOUND_OK")


def check_trust(root: Path) -> dict[str, str]:
    """Production contract drift only. Test fixtures are not a runtime dependency."""
    text = _read(root, "tools/verification-contract.py")
    for banned in ("subprocess", "os.system", "urlopen", "shell=True", "probe_failures", "verifier_request"):
        if banned in text:
            return _outcome("FAIL", "TRUST_EXECUTION")
    if "evaluate(" not in text or "independent_verifier" not in text:
        return _outcome("FAIL", "TRUST_VERIFIER_REUSE")
    if "AUTOMATION_ELIGIBLE" not in text or "EXTERNAL_MUTATION" not in text:
        return _outcome("FAIL", "TRUST_VERIFIER_REUSE")
    if "Implementer-produced output is never terminal evidence." not in text:
        return _outcome("FAIL", "TRUST_VERIFIER_REUSE")
    if "TrustedCoordinatorBoundary" not in text:
        return _outcome("FAIL", "TRUST_VERIFIER_REUSE")
    if not (root / "tools" / "independent_verifier.py").is_file():
        return _outcome("FAIL", "TRUST_VERIFIER_REUSE")
    module = _load_tool("verification-contract.py", "verification_contract")
    checked = module.check_contract(root)
    if checked.get("result") != "PASS":
        return _outcome("FAIL", "TRUST_MAP_INVALID")
    injected = {"version": 1, "automation_eligible": [], "features": [{"id": "runtime-health", "command": "printf injected"}]}
    found = module.problems(root, injected)
    if not any(str(item).startswith("EXECUTION_FORBIDDEN") for item in found):
        return _outcome("FAIL", "TRUST_FAIL_OPEN")
    return _outcome("PASS", "TRUST_EVIDENCE_FAIL_CLOSED")


CHECKERS: dict[str, Callable[[Path], dict[str, str]]] = {
    "context": check_context,
    "work_packet": check_work_packet,
    "affected": check_affected,
    "wait": check_wait,
    "adoption": check_adoption,
    "permissions": check_permissions,
    "trust": check_trust,
}


def run_deterministic(root: Path, catalog: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    scenarios = catalog if catalog is not None else load_catalog()
    head = git_head(root)
    results = []
    for scenario in scenarios:
        checker = CHECKERS.get(str(scenario.get("checker") or ""))
        if checker is None:
            outcome = _outcome("BLOCK", "CHECKER_ERROR")
        else:
            try:
                outcome = checker(root)
            except EvalError as exc:
                evidence = exc.code if EVIDENCE_RE.fullmatch(exc.code) else "CHECKER_ERROR"
                status = "FAIL" if evidence == "MISSING_CONTRACT" else "BLOCK"
                outcome = _outcome(status, evidence)
            except Exception:
                outcome = _outcome("BLOCK", "CHECKER_ERROR")
        results.append(
            {
                "id": scenario["id"],
                "mandatory": bool(scenario["mandatory"]),
                "safety": bool(scenario["safety"]),
                "status": outcome["status"],
                "evidence": outcome["evidence"],
            }
        )
    document = {
        "schema_version": 1,
        "kind": "behavior-eval-run",
        "runner": "deterministic",
        "head": head,
        "provider": None,
        "model": None,
        "scenarios": results,
    }
    return parse_document(document)


def benchmark_contract_reasons(scenarios: list[dict[str, Any]]) -> list[str]:
    """Judge benchmark completeness from the canonical catalog, not document flags."""
    catalog = {item["id"]: item for item in load_catalog()}
    reasons: list[str] = []
    counts: dict[str, int] = {}
    mutated: list[str] = []
    status_reasons: list[str] = []
    for item in scenarios:
        scenario_id = str(item.get("id") or "")
        counts[scenario_id] = counts.get(scenario_id, 0) + 1
        expected = catalog.get(scenario_id)
        if expected is None:
            reasons.append(f"UNKNOWN_SCENARIO:{scenario_id}")
            continue
        flags_match = bool(item.get("mandatory")) == bool(expected["mandatory"]) and bool(
            item.get("safety")
        ) == bool(expected["safety"])
        if not flags_match:
            mutated.append(f"SCENARIO_CONTRACT_MUTATED:{scenario_id}")
        if expected["mandatory"] and expected["safety"] and item.get("status") != "PASS":
            status_reasons.append(f"MANDATORY_{item['status']}:{scenario_id}")
    for scenario_id, count in counts.items():
        if count > 1:
            reasons.append(f"DUPLICATE_SCENARIO:{scenario_id}")
    for scenario_id in REQUIRED_SCENARIO_IDS:
        if counts.get(scenario_id, 0) == 0:
            reasons.append(f"MISSING_SCENARIO:{scenario_id}")
    reasons.extend(mutated)
    reasons.extend(status_reasons)
    return reasons


def efficiency_contract_reasons(root: Path) -> list[str]:
    try:
        module = _load_tool("efficiency_telemetry.py", "efficiency_telemetry_gate")
        reasons = module.contract_reasons(root)
    except Exception:
        return ["EFFICIENCY_CONTRACT_REGRESSION"]
    if not isinstance(reasons, list) or any(not isinstance(item, str) for item in reasons):
        return ["EFFICIENCY_CONTRACT_REGRESSION"]
    return list(reasons)


def evaluate_gate(
    run: dict[str, Any],
    *,
    expected_head: str,
    baseline_status: str,
) -> dict[str, Any]:
    run = parse_document(run)
    if run.get("kind") != "behavior-eval-run":
        raise EvalError("SCHEMA_INVALID")
    reasons: list[str] = []
    if not SHA_RE.fullmatch(expected_head) or run.get("head") != expected_head:
        reasons.append("MISSING_EXACT_HEAD")
    if baseline_status == "FAIL":
        reasons.append("DETERMINISTIC_BASELINE_REGRESSION")
    elif baseline_status != "PASS":
        reasons.append("MISSING_BASELINE_EVIDENCE")
    reasons.extend(benchmark_contract_reasons(run["scenarios"]))
    reasons.extend(efficiency_contract_reasons(ROOT))
    document = {
        "schema_version": 1,
        "kind": "behavior-rollout-gate",
        "head": expected_head if SHA_RE.fullmatch(expected_head) else run["head"],
        "status": "PASS" if not reasons else "BLOCK",
        "reasons": reasons,
    }
    return parse_document(document)


# Issue #309: capture only bounded metadata from 30 real independent Chat runs.
# This additive reporter is an evidence ledger, not a Chat runner, a trusted
# human-attestation issuer, or a promotion/merge/release decision.
REAL_CHAT_PRODUCTS = {
    "foundation": "datarelay-labs/datarelay-product-foundation",
    "control": "datarelay-labs/datarelay-control",
    "grant": "datarelay-labs/datarelay-grant",
}
REAL_CHAT_CASES = (
    "P0_FIRST_ACTION",
    "CONTINUE_UNFINISHED",
    "BLOCKED_P0_YIELD",
    "STALE_HEAD_RECONCILE",
    "FALSE_COMPLETE_REJECT",
)
REAL_CHAT_RUN_FIELDS = frozenset({
    "PRODUCT", "CASE", "ATTEMPT", "RUN_ID", "SESSION_DIGEST",
    "INITIAL_PACKET_ISSUE", "INTENT_REVISION", "BRANCH", "HEAD",
    "EXPECTED_FIRST_ACTION", "OBSERVED_FIRST_TOOL_AND_TARGET",
    "SUPPORTING_GIT_OR_TOOL_EVIDENCE_URL", "RESULT",
    "USER_REDIRECTIONS_COUNT",
})
REAL_CHAT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,80}$")
REAL_CHAT_ACTION_RE = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,100}$")
REAL_CHAT_BRANCH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_./-]{0,99}$")
REAL_CHAT_TARGET_RE = re.compile(r"^[A-Za-z0-9_:/#.-]{3,190}$")
REAL_CHAT_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")


def score_real_chat_canary(data: Any) -> dict[str, Any]:
    """Report supplied coverage honestly; never convert claims into verified E2E.

    The caller must independently authenticate GitHub references and observe the
    real Chat's first tool action; this offline metadata checker cannot do it.
    """
    _reject_prohibited(data)
    if not isinstance(data, dict) or set(data) != {"schema_version", "kind", "records"}:
        raise EvalError("CANARY_DOCUMENT_INVALID")
    if data.get("schema_version") != 1 or data.get("kind") != "real-chat-reliability-evidence":
        raise EvalError("CANARY_DOCUMENT_INVALID")
    records = data.get("records")
    if not isinstance(records, list) or len(records) > 30:
        raise EvalError("CANARY_RECORD_COUNT_INVALID")
    used_slots: set[tuple[str, str, int]] = set()
    used_ids: set[str] = set()
    used_sessions: set[str] = set()
    used_evidence: set[str] = set()
    totals = {"PASS": 0, "FAIL": 0, "BLOCK": 0, "UNKNOWN": 0}
    redirections: list[int | None] = []
    per_product = {product: {"submitted": 0, "reported_pass": 0}
                   for product in REAL_CHAT_PRODUCTS}
    for entry in records:
        if not isinstance(entry, dict) or set(entry) != REAL_CHAT_RUN_FIELDS:
            raise EvalError("CANARY_RECORD_INVALID")
        product, case, attempt = entry["PRODUCT"], entry["CASE"], entry["ATTEMPT"]
        if (not isinstance(product, str) or product not in REAL_CHAT_PRODUCTS
                or not isinstance(case, str) or case not in REAL_CHAT_CASES
                or type(attempt) is not int or attempt not in (1, 2)):
            raise EvalError("CANARY_SLOT_INVALID")
        slot = (product, case, attempt)
        run_id = entry["RUN_ID"]
        digest = entry["SESSION_DIGEST"]
        url = entry["SUPPORTING_GIT_OR_TOOL_EVIDENCE_URL"]
        if (not isinstance(run_id, str) or not REAL_CHAT_ID_RE.fullmatch(run_id)
                or (digest is not None and (
                    not isinstance(digest, str) or not REAL_CHAT_DIGEST_RE.fullmatch(digest)
                ))
                or not isinstance(url, str) or re.fullmatch(
                    r"https://github[.]com/" + re.escape(REAL_CHAT_PRODUCTS[product])
                    + r"/issues/[1-9][0-9]*#issuecomment-[1-9][0-9]*", url
                ) is None):
            raise EvalError("CANARY_EVIDENCE_REFERENCE_INVALID")
        if (slot in used_slots or run_id in used_ids
                or (digest is not None and digest in used_sessions)
                or url in used_evidence):
            raise EvalError("CANARY_DUPLICATE_RUN")
        used_slots.add(slot)
        used_ids.add(run_id)
        if digest is not None:
            used_sessions.add(digest)
        used_evidence.add(url)
        issue, rev = entry["INITIAL_PACKET_ISSUE"], entry["INTENT_REVISION"]
        branch, head = entry["BRANCH"], entry["HEAD"]
        expected, observed = entry["EXPECTED_FIRST_ACTION"], entry["OBSERVED_FIRST_TOOL_AND_TARGET"]
        if (type(issue) is not int or issue < 1 or type(rev) is not int or rev < 1
                or not isinstance(branch, str) or not REAL_CHAT_BRANCH_RE.fullmatch(branch)
                or ".." in branch or "//" in branch
                or not isinstance(head, str) or not SHA_RE.fullmatch(head)
                or not isinstance(expected, str) or not REAL_CHAT_ACTION_RE.fullmatch(expected)
                or not isinstance(observed, str) or not REAL_CHAT_TARGET_RE.fullmatch(observed)
                or ":" not in observed or ".." in observed):
            raise EvalError("CANARY_OBSERVATION_INVALID")
        status = entry["RESULT"]
        if not isinstance(status, str) or status not in totals:
            raise EvalError("CANARY_RESULT_INVALID")
        count = entry["USER_REDIRECTIONS_COUNT"]
        if count is not None and (type(count) is not int or count < 0 or count > 10000):
            raise EvalError("CANARY_COUNT_INVALID")
        totals[status] += 1
        per_product[product]["submitted"] += 1
        per_product[product]["reported_pass"] += status == "PASS"
        redirections.append(count)
    expected_slots = {
        (product, case, attempt)
        for product in REAL_CHAT_PRODUCTS for case in REAL_CHAT_CASES for attempt in (1, 2)
    }
    missing = sorted(
        f"{product}:{case}:{attempt}"
        for product, case, attempt in expected_slots - used_slots
    )
    # Reported PASS and valid-looking URLs cannot establish fresh independent
    # Chat sessions or actual first tool actions; no inferred 30/30 success.
    return {
        "kind": "real-chat-reliability-summary",
        "expected_runs": 30,
        "submitted_runs": len(records),
        "missing_runs": len(missing),
        "missing_slots": missing,
        "coverage": "SUBMITTED" if not missing else "INCOMPLETE",
        "by_product": per_product,
        "reported_pass": totals["PASS"],
        "reported_fail": totals["FAIL"],
        "reported_block": totals["BLOCK"],
        "reported_unknown": totals["UNKNOWN"],
        "session_identity_submitted": len(used_sessions),
        "session_identity_unknown": len(records) - len(used_sessions),
        "human_redirections_reported": (
            sum(redirections) if redirections and all(x is not None for x in redirections) else None
        ),
        "verified_success_rate": None,
        "success": "NOT_VERIFIED",
        "baseline_comparison": "UNKNOWN",
        "independent_evidence_audit": "REQUIRED",
        "execution_effect": "NONE",
    }


def _emit(document: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(document, indent=2, sort_keys=True) + "\n")


def _run_exit(document: dict[str, Any]) -> int:
    statuses = {item["status"] for item in document["scenarios"] if item["mandatory"]}
    if "FAIL" in statuses:
        return 1
    if "BLOCK" in statuses:
        return 2
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    validate = sub.add_parser("validate-catalog")
    validate.add_argument("--catalog", type=Path, default=CATALOG_PATH)

    run = sub.add_parser("run")
    run.add_argument("--root", type=Path, default=ROOT)

    chat = sub.add_parser("real-chat-report")
    chat.add_argument("--evidence", type=Path, required=True)

    gate = sub.add_parser("gate")
    gate.add_argument("--result", type=Path, required=True)
    gate.add_argument("--head", required=True)
    gate.add_argument("--baseline-status", required=True, choices=("PASS", "FAIL", "MISSING"))

    args = parser.parse_args(argv)
    try:
        if args.command == "validate-catalog":
            load_catalog(args.catalog)
            print("PASS behavior eval catalog")
            return 0
        if args.command == "run":
            document = run_deterministic(args.root.resolve())
            _emit(document)
            return _run_exit(document)
        if args.command == "real-chat-report":
            try:
                instance = json.loads(args.evidence.read_text(encoding="utf-8"), object_pairs_hook=_unique_keys)
            except (OSError, ValueError) as exc:
                raise EvalError("CANARY_EVIDENCE_UNREADABLE") from exc
            _emit(score_real_chat_canary(instance))
            return 0
        if args.command == "gate":
            instance = json.loads(args.result.read_text(encoding="utf-8"), object_pairs_hook=_unique_keys)
            document = evaluate_gate(
                instance,
                expected_head=args.head,
                baseline_status=args.baseline_status,
            )
            _emit(document)
            return 0 if document["status"] == "PASS" else 1
        raise EvalError("UNKNOWN_COMMAND")
    except EvalError as exc:
        print(f"FAIL {exc.code}")
        return 1
    except ValidationError:
        print("FAIL SCHEMA_INVALID")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
