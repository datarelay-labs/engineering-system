#!/usr/bin/env python3
"""Network-free audit of mapped native CI triggers and expensive gates.

Reads .engineering/project.yaml, .engineering/tests.yaml, and the workflows
listed in engineering_system.native_ci_workflows. Other pull request
workflows are only named. Does not use the network or mutate the repository.

Violations (nonzero exit):
DUPLICATE_NATIVE_CI reports overlapping unfiltered push and pull_request.
EXPENSIVE_DEFAULT_GATE reports a release_gate scenario whose effective cost
is expensive and whose triggers include affected or pr.
EXPENSIVE_PR_WORKFLOW reports a mapped workflow whose ordinary pull_request
run executes every command of an expensive release_gate scenario. Event-only
conditions are evaluated, and plain command lists, pipes, redirects and
`bash -c` strings are followed. Affected/pr labels are not required.
MISSING_MAPPED_WORKFLOW and INVALID_SCENARIO_COST report inputs that would
otherwise disable the checks above without a trace.

ADVISORY lines never change the exit status. AUDIT_SCOPE states how much of
the pull_request path was read, so zero violations is not read as full
coverage: other conditions and shell control flow are counted, not guessed.
"""
from __future__ import annotations

import argparse
import json
import re
import shlex
from pathlib import Path

import yaml

# Keep in lockstep with tools/engineering-test.py scenario_cost.
COST_RANK = {"cheap": 0, "medium": 1, "expensive": 2}
LEVEL_COST = {
    "static": "cheap",
    "unit": "cheap",
    "component": "medium",
    "feature": "medium",
    "integration": "expensive",
    "ux": "expensive",
    "lifecycle": "expensive",
    "performance": "expensive",
    "e2e": "expensive",
}
# Keep in lockstep with schemas/tests.schema.json scenario triggers.
TRIGGERS = {"affected", "pr", "preflight", "nightly", "rc", "release", "post-release"}
_UNIVERSAL_BRANCHES = {"*", "**", "**/*"}
_PR_PUSH_ACTIVITIES = {"opened", "synchronize", "reopened"}
_INTERPRETERS = {"bash", "sh"}
_SEPARATORS = {";", "&&", "||", "|", "&", "|&"}
_CONTROL_WORDS = {
    "if", "then", "elif", "else", "fi", "for", "while", "until", "do", "done",
    "case", "esac", "select", "function", "{", "}", "!", "[[", "((",
}
_ASSIGNMENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=.*", re.DOTALL)
_EVENT_RE = re.compile(r"github\.event_name\s*(==|!=)\s*'([^']*)'")
_REPO_SCRIPT_RE = re.compile(r"[\w.@+-]+(?:/[\w.@+-]+)+\.(?:sh|py|js|mjs|cjs|ts)")
_SUBSTITUTION_RE = re.compile(r"\$\((?!\()([^()`]*)\)")
_MANAGED_CALLER = "engineering-system.yml"
_MAX_ADVISORY_ITEMS = 10

Command = tuple[str, ...]


def scenario_cost(scenario: dict) -> str:
    explicit = str(scenario.get("cost") or "").strip()
    if explicit in COST_RANK:
        return explicit
    return LEVEL_COST.get(str(scenario.get("level") or "").strip(), "expensive")


def _load_yaml(path: Path) -> object:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _trigger_block(document: object) -> object:
    """Return the workflow trigger map. PyYAML parses bare `on` as True."""
    if not isinstance(document, dict):
        return None
    if "on" in document:
        return document["on"]
    if True in document:
        return document[True]
    return None


def _event_map(trigger: object) -> dict[str, object]:
    if trigger is None:
        return {}
    if isinstance(trigger, str):
        return {trigger: None}
    if isinstance(trigger, list):
        return {str(item): None for item in trigger}
    if isinstance(trigger, dict):
        return {str(key): value for key, value in trigger.items()}
    return {}


def _string_list(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(item) for item in value]
    return []


def _pull_request_can_overlap_push(pull_request: object) -> bool:
    if not isinstance(pull_request, dict):
        return True
    if "types" not in pull_request:
        return True
    types = {item.strip() for item in _string_list(pull_request.get("types"))}
    return bool(types & _PR_PUSH_ACTIVITIES)


def _push_overlaps_unfiltered(push: object) -> bool:
    """True when push is not confined to tags or a non-universal branch set."""
    if not isinstance(push, dict):
        return True
    has_tags = "tags" in push or "tags-ignore" in push
    has_branches = "branches" in push or "branches-ignore" in push
    if has_tags and not has_branches:
        return False
    if not has_branches:
        return True
    if "branches" not in push:
        return True
    patterns = [item.strip() for item in _string_list(push.get("branches"))]
    if not patterns:
        return True
    return any(item in _UNIVERSAL_BRANCHES for item in patterns)


def duplicate_native_ci(workflow_path: str, document: object) -> str | None:
    events = _event_map(_trigger_block(document))
    if "push" not in events or "pull_request" not in events:
        return None
    if not _pull_request_can_overlap_push(events["pull_request"]):
        return None
    if not _push_overlaps_unfiltered(events["push"]):
        return None
    return f"DUPLICATE_NATIVE_CI {workflow_path}"


def _triggers(scenario: dict) -> list[str]:
    raw = scenario.get("triggers")
    if isinstance(raw, str):
        text = raw.strip()
        return [text] if text else []
    if isinstance(raw, list):
        return [str(item).strip() for item in raw if str(item).strip()]
    return []


def _simple_command(words: list[str]) -> Command | None:
    """Drop assignments, a leading bash/sh and `./` so equal invocations compare equal."""
    while words and _ASSIGNMENT_RE.fullmatch(words[0]):
        words = words[1:]
    if len(words) > 1 and words[0] in _INTERPRETERS and not words[1].startswith("-"):
        words = words[1:]
    if not words or words[0] == "set":
        return None
    first = words[0][2:] if words[0].startswith("./") else words[0]
    return (first, *words[1:]) if first else None


def shell_commands(text: str) -> tuple[list[Command], bool]:
    """Return (commands, complete) for plain shell text.

    Lists, pipes, redirects, `$(...)` and `bash -c '...'` are followed. A
    `||` fallback is left out and makes the result incomplete. Control flow,
    heredocs, subshells and unbalanced quotes return no commands and
    complete=False. Nothing is executed.
    """
    joined = text.replace("\\\n", " ").strip()
    commands: list[Command] = []
    complete = True
    while (match := _SUBSTITUTION_RE.search(joined)) is not None:
        nested, nested_complete = shell_commands(match.group(1))
        commands.extend(nested)
        complete = complete and nested_complete
        joined = joined[:match.start()] + "$SUBSTITUTION" + joined[match.end():]
    if "`" in joined or "$(" in joined or "<<" in joined:
        return [], False
    # shlex treats a newline as blank; quoted newlines must stay inside a word.
    lexer = shlex.shlex(joined, posix=True, punctuation_chars=";&|<>()\n")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    words: list[str] = []
    skip_target = False
    fallback = False

    def flush() -> bool:
        nonlocal words, complete
        current, words = words, []
        if current and current[0] in _CONTROL_WORDS:
            return False
        if fallback:
            complete = False
            return True
        if len(current) == 3 and current[0] in _INTERPRETERS and re.fullmatch(r"-[a-z]*c", current[1]):
            nested, nested_complete = shell_commands(current[2])
            commands.extend(nested)
            complete = complete and nested_complete
            return True
        command = _simple_command(current)
        if command is not None:
            commands.append(command)
        return True

    try:
        for token in lexer:
            operator = token.strip("\n") if set(token) <= set(";&|<>()\n") else None
            if operator is None:
                if skip_target:
                    skip_target = False
                else:
                    words.append(token)
            elif operator in {">", ">>", "<", ">&", "&>", ">|"} and "\n" not in token:
                if words and words[-1].isdigit():
                    words.pop()
                skip_target = True
            elif operator == "" or operator in _SEPARATORS:
                if not flush():
                    return [], False
                fallback = operator == "||" or (fallback and operator in {"|", "|&"})
            else:
                return [], False
    except ValueError:
        return [], False
    if not flush():
        return [], False
    return commands, complete


def runs_on_pull_request(condition: object) -> bool | None:
    """Evaluate an `if`; None means it depends on more than the event name."""
    if isinstance(condition, bool):
        return condition
    text = str(condition).strip()
    if text.startswith("${{") and text.endswith("}}"):
        text = text[3:-2].strip()

    def atom(value: str) -> bool | None:
        value = value.strip()
        if value in {"success()", "always()", "!cancelled()", "true"}:
            return True
        if value in {"failure()", "cancelled()", "false"}:
            return False
        match = _EVENT_RE.fullmatch(value)
        if match is None:
            return None
        return (match.group(2) == "pull_request") is (match.group(1) == "==")

    outcomes: list[bool | None] = []
    for clause in text.split("||"):
        parts = [atom(part) for part in clause.split("&&")]
        outcomes.append(False if False in parts else None if None in parts else True)
    return True if True in outcomes else None if None in outcomes else False


class PullRequestCommands:
    """Commands one workflow runs, or may run, for an ordinary pull request."""

    def __init__(self) -> None:
        self.always: set[Command] = set()
        self.possible: set[Command] = set()
        self.read = 0
        self.conditional = 0
        self.unread = 0


def pull_request_commands(document: object) -> PullRequestCommands:
    found = PullRequestCommands()
    events = _event_map(_trigger_block(document))
    if "pull_request" not in events:
        return found
    if not _pull_request_can_overlap_push(events["pull_request"]):
        return found
    jobs = document.get("jobs") if isinstance(document, dict) else None
    for job in (jobs.values() if isinstance(jobs, dict) else ()):
        if not isinstance(job, dict):
            continue
        job_runs = runs_on_pull_request(job.get("if", True))
        if job_runs is False:
            continue
        if "uses" in job:
            found.unread += 1
        steps = job.get("steps")
        for step in (steps if isinstance(steps, list) else ()):
            if not isinstance(step, dict):
                continue
            step_runs = runs_on_pull_request(step.get("if", True))
            if step_runs is False:
                continue
            run = step.get("run")
            if not isinstance(run, str):
                if str(step.get("uses") or "").startswith("./"):
                    found.unread += 1
                continue
            commands, complete = shell_commands(run)
            found.possible.update(commands)
            if job_runs and step_runs:
                found.always.update(commands)
            if not complete:
                found.unread += 1
            elif job_runs and step_runs:
                found.read += 1
            else:
                found.conditional += 1
    return found


def expensive_default_gate(scenario: dict) -> str | None:
    if not isinstance(scenario, dict):
        return None
    if scenario.get("release_gate") is not True:
        return None
    if scenario_cost(scenario) != "expensive":
        return None
    triggers = _triggers(scenario)
    if not ({"affected", "pr"} & set(triggers)):
        return None
    scenario_id = str(scenario.get("id") or "<unknown>")
    rendered = "[" + ", ".join(triggers) + "]"
    command = scenario.get("command")
    command_text = command.strip() if isinstance(command, str) else ""
    return (
        f"EXPENSIVE_DEFAULT_GATE {scenario_id} cost=expensive "
        f"triggers={rendered} command={json.dumps(command_text)}"
    )


def expensive_pr_workflow(
    scenario: dict,
    workflow_path: str,
    invocations: set[Command],
) -> str | None:
    if not isinstance(scenario, dict):
        return None
    if scenario.get("release_gate") is not True:
        return None
    if scenario_cost(scenario) != "expensive":
        return None
    command = scenario.get("command")
    if not isinstance(command, str):
        return None
    required, complete = shell_commands(command)
    if not complete or not required or not set(required) <= invocations:
        return None
    scenario_id = str(scenario.get("id") or "<unknown>")
    rendered = "[" + ", ".join(_triggers(scenario)) + "]"
    return (
        f"EXPENSIVE_PR_WORKFLOW {workflow_path} scenario={scenario_id} "
        f"cost=expensive command={json.dumps(command.strip())} "
        f"triggers={rendered}"
    )


def invalid_scenario_cost(scenario: dict) -> str | None:
    cost = str(scenario.get("cost") or "").strip()
    if not cost or cost in COST_RANK:
        return None
    return (
        f"INVALID_SCENARIO_COST {scenario.get('id') or '<unknown>'} "
        f"cost={json.dumps(cost)} allowed={'|'.join(COST_RANK)}"
    )


def _listed(items: list[str]) -> str:
    shown = ",".join(items[:_MAX_ADVISORY_ITEMS])
    return shown + (f",+{len(items) - _MAX_ADVISORY_ITEMS}" if len(items) > _MAX_ADVISORY_ITEMS else "")


def scenario_advisories(scenarios: list[dict]) -> list[str]:
    """Report how much of the manifest every pull request runs."""
    ident = lambda item: str(item.get("id") or "<unknown>")
    always = [item for item in scenarios if "pr" in _triggers(item)]
    selective = [
        item for item in scenarios
        if "affected" in _triggers(item) and "pr" not in _triggers(item)
    ]
    costly = [ident(item) for item in always if scenario_cost(item) != "cheap"]
    lines = []
    if costly:
        lines.append(
            f"ADVISORY PR_ALWAYS_NOT_CHEAP always={len(always)} selective={len(selective)} "
            f"total={len(scenarios)} not_cheap={len(costly)} ids={_listed(costly)}"
        )
    unselectable = [
        ident(item) for item in scenarios if _triggers(item) and not set(_triggers(item)) & TRIGGERS
    ]
    if unselectable:
        lines.append(f"ADVISORY UNSELECTABLE_TRIGGER ids={_listed(unselectable)}")
    return lines


def overlapping_pr_scripts(workflows: dict[str, PullRequestCommands]) -> list[str]:
    """One repository script run by several PR workflows is a likely repeat."""
    users: dict[str, set[str]] = {}
    for rel, commands in workflows.items():
        for command in commands.possible:
            for word in command:
                word = word[2:] if word.startswith("./") else word
                if _REPO_SCRIPT_RE.fullmatch(word):
                    users.setdefault(word, set()).add(rel)
                    break
    return [
        f"ADVISORY PR_SCRIPT_OVERLAP {script} workflows={','.join(sorted(paths))}"
        for script, paths in sorted(users.items())
        if len(paths) > 1
    ]


def _mapped_workflows(project: object) -> list[str]:
    if not isinstance(project, dict):
        return []
    engineering = project.get("engineering_system") or {}
    if not isinstance(engineering, dict):
        return []
    raw = engineering.get("native_ci_workflows") or []
    if not isinstance(raw, list):
        return []
    seen: set[str] = set()
    paths: list[str] = []
    for item in raw:
        rel = str(item or "").strip()
        if not rel or rel in seen:
            continue
        seen.add(rel)
        paths.append(rel)
    return paths


def _inside_root(root: Path, rel: str) -> Path | None:
    candidate = (root / rel).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    return candidate


def unmapped_pr_workflows(root: Path, mapped: set[str]) -> list[str]:
    """Pull request workflows present in the repository but not declared for audit."""
    found = []
    for path in sorted((root / ".github" / "workflows").glob("*.y*ml")):
        rel = path.relative_to(root).as_posix()
        if rel in mapped or path.name == _MANAGED_CALLER or not path.is_file():
            continue
        try:
            events = _event_map(_trigger_block(_load_yaml(path)))
        except (yaml.YAMLError, UnicodeError):
            events = {"pull_request": None}
        if "pull_request" in events and _pull_request_can_overlap_push(events["pull_request"]):
            found.append(rel)
    return found


def review(root: Path) -> tuple[list[str], list[str]]:
    """Return (violations, notes). Notes are advisories and the audit scope."""
    root = root.resolve()
    project_path = root / ".engineering" / "project.yaml"
    tests_path = root / ".engineering" / "tests.yaml"
    if not project_path.is_file():
        raise SystemExit("CI_POLICY=FAIL missing .engineering/project.yaml")
    if not tests_path.is_file():
        raise SystemExit("CI_POLICY=FAIL missing .engineering/tests.yaml")

    violations: list[str] = []
    workflows: dict[str, PullRequestCommands] = {}
    project = _load_yaml(project_path) or {}
    for rel in _mapped_workflows(project):
        path = _inside_root(root, rel)
        if path is None or not path.is_file():
            violations.append(f"MISSING_MAPPED_WORKFLOW {rel}")
            continue
        document = _load_yaml(path) or {}
        finding = duplicate_native_ci(rel, document)
        if finding:
            violations.append(finding)
        workflows[rel] = pull_request_commands(document)

    unmapped = unmapped_pr_workflows(root, set(workflows))
    tests = _load_yaml(tests_path) or {}
    raw = tests.get("scenarios") if isinstance(tests, dict) else []
    scenarios = [item for item in raw or [] if isinstance(item, dict)]
    for scenario in scenarios:
        for finding in (invalid_scenario_cost(scenario), expensive_default_gate(scenario)):
            if finding:
                violations.append(finding)
        for rel, commands in workflows.items():
            workflow_finding = expensive_pr_workflow(scenario, rel, commands.always)
            if workflow_finding:
                violations.append(workflow_finding)

    notes = scenario_advisories(scenarios) + overlapping_pr_scripts(workflows)
    if unmapped:
        notes.append(f"ADVISORY UNMAPPED_PR_WORKFLOW count={len(unmapped)} paths={_listed(unmapped)}")
    notes.append(
        f"AUDIT_SCOPE mapped_workflows={len(workflows)} "
        f"pr_steps_read={sum(item.read for item in workflows.values())} "
        f"conditional={sum(item.conditional for item in workflows.values())} "
        f"not_read={sum(item.unread for item in workflows.values())}"
    )
    return violations, notes


def audit(root: Path) -> list[str]:
    return review(root)[0]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit native CI duplication and expensive PR workflows")
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    violations, notes = review(Path(args.root))
    print(f"VIOLATIONS={len(violations)}")
    for line in violations + notes:
        print(line)
    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
