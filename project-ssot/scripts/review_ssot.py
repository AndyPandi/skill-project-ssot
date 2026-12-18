#!/usr/bin/env python3
"""Read-only SSOT review. Git changes are leads for human or agent review."""
from __future__ import annotations

import argparse
import json
import os
from urllib.parse import unquote
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode = True
import check_ssot_evidence as evidence
from init_ssot_docs import inspect_agents_contract, inspect_constitution_contract, claude_imports

STATE = "ssot/project-state.md"
OVERVIEW = "ssot/architecture/system-overview.md"


def document(root, name):
    path = root / name
    if evidence._path_has_symlink(root, name) or not path.is_file():
        return ""
    try:
        return path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return ""


MONTH = r"\d{4}-(?:0[1-9]|1[0-2])"
ROLES = {"journal": MONTH + r"\.md", "ideas": MONTH + r"-.+\.md",
         "decisions": r"ADR-\d{3,}-.+\.md", "architecture": r".+\.md"}


def inventory(root, base, report):
    """Scan only the four role directories, never recurse into other tools' output."""
    overview = f"{base}/architecture/system-overview.md"
    linked = {overview}
    for number, line in evidence.markdown_lines(document(root, overview).splitlines()):
        for target in re.findall(r"\[[^\]]*\]\(([^)\s]+)\)", line):
            if target.startswith(("#", "/")) or re.match(r"^[a-zA-Z][\w+.-]*:", target):
                continue
            path = unquote(target.split("#")[0].split("?")[0])
            if not path.endswith(".md") or "\0" in path:
                continue
            dest = os.path.normpath(f"{base}/architecture/" + path)
            if dest.startswith("../") or not document(root, dest):
                report["errors"].append(f"{overview}:{number+1} broken local link: {target}")
            else:
                linked.add(dest)
    folder = root / base
    if folder.is_symlink() or not folder.is_dir():
        report["errors"].append(f"Missing or unsafe directory: {base}")
        return [], []
    allowed, unexpected = [], []
    for entry in sorted(folder.iterdir()):
        name = entry.relative_to(root).as_posix()
        if entry.name in ROLES and not entry.is_symlink() and entry.is_dir():
            for item in sorted(entry.iterdir()):
                rel = item.relative_to(root).as_posix()
                if (not item.is_symlink() and item.is_file() and item.stat().st_nlink == 1
                        and re.fullmatch(ROLES[entry.name], item.name)
                        and (entry.name != "architecture" or rel in linked)):
                    allowed.append(rel)
                else:
                    unexpected.append(rel)
        elif (entry.name in ("README.md", "project-state.md") and not entry.is_symlink()
              and entry.is_file() and entry.stat().st_nlink == 1):
            allowed.append(name)
        else:
            unexpected.append(name)
    return allowed, unexpected


def migration(root):
    report = dict(mode="migration", errors=[], warnings=[], moves={})
    for name, inspect in (("AGENTS.md", inspect_agents_contract),
                          ("docs/README.md", inspect_constitution_contract)):
        info = inspect(document(root, name))
        if info.version != 3 or info.state.value != "outdated":
            report["errors"].append(f"{name}: expected a complete v3 contract")
    if (root / "ssot").exists() or (root / "ssot").is_symlink():
        report["errors"].append("Destination ssot/ exists. Reconcile manually.")
    if not report["errors"]:
        allowed, report["keep"] = inventory(root, "docs", report)
        if not {"docs/README.md", "docs/project-state.md", "docs/architecture/system-overview.md"} <= set(allowed):
            report["errors"].append("Missing or unsafe core document")
        if not report["errors"]:
            report["moves"] = {path: "ssot/" + path[5:] for path in allowed}
    report["verdict"] = "fail" if report["errors"] else "review"
    return report


def latest(root, folder, pattern):
    directory = root / folder
    if evidence._path_has_symlink(root, folder) or not directory.is_dir():
        return None
    for path in sorted(directory.iterdir(), reverse=True):
        if re.fullmatch(pattern, path.name) and document(root, path.relative_to(root).as_posix()):
            return path.relative_to(root).as_posix()
    return None


def document_cost(root, report, limit):
    """Report UTF-8 size and repeated substantive bullets without echoing content."""
    sizes = {}
    for name in ("AGENTS.md", "ssot/README.md", STATE, OVERVIEW):
        body = document(root, name)
        if not body:
            continue
        sizes[name] = (root / name).stat().st_size
        if sizes[name] > limit:
            report["warnings"].append(f"{name} exceeds {limit} bytes")
        seen = {}
        for index, line in evidence.markdown_lines(body.splitlines()):
            if line.startswith("#") or line.rstrip().endswith(":"):
                seen.clear()
            match = evidence.LIST_CLAIM_PATTERN.fullmatch(line)
            if not match:
                continue
            claim = " ".join(match["body"].split())
            if len(claim) < 30:
                continue
            if claim in seen:
                report["warnings"].append(f"{name}:{index+1} duplicate of line {seen[claim]}")
            else:
                seen[claim] = index + 1
    report["document_bytes"] = sizes


def health(root, report):
    contracts = {}
    for name, inspect in (("AGENTS.md", inspect_agents_contract),
                          ("ssot/README.md", inspect_constitution_contract)):
        contracts[name] = inspect(document(root, name)).state.value
        if contracts[name] != "current_v4":
            report["errors"].append(f"{name}: {contracts[name]}")
    report["contracts"] = contracts
    for name in (STATE, OVERVIEW):
        if not document(root, name):
            report["errors"].append(f"Missing, unsafe or empty: {name}")
    _, report["unexpected"] = inventory(root, "ssot", report)
    if report["unexpected"]:
        report["warnings"].append("Review unexpected SSOT entries. No files were moved.")
    if (root / "CLAUDE.md").is_file() and claude_imports(document(root, "CLAUDE.md")) != 1:
        report["warnings"].append("Check CLAUDE.md for exactly one active @AGENTS.md import")
    for role, pattern in ROLES.items():
        if role == "architecture":
            continue
        folder = f"ssot/{role}"
        found = latest(root, folder, pattern)
        if not found:
            report["errors"].append(f"No readable matching document in {folder}")
        if folder == "ssot/journal":
            report["journal"] = found


def git(root, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    result = subprocess.run(
        ["git", "--no-optional-locks", "--literal-pathspecs", "-c", "core.fsmonitor=false",
         "-c", "core.untrackedCache=false", *args], cwd=root, env=env,
        check=True, capture_output=True, timeout=15)
    return os.fsdecode(result.stdout)


def drift(root, records, report):
    report.update(worktree=None, since_state=None, candidates={}, baseline=None)
    try:
        if git(root, "rev-parse", "--show-prefix").strip():
            report["warnings"].append("Target is below the Git root. Git comparison skipped.")
            return
        status = git(root, "status", "--porcelain=v1", "-z", "--no-renames", "-uall")
        dirty = sorted(item[3:] for item in status.split("\0") if item)
        report["worktree"] = dirty
        baseline = git(root, "log", "-1", "--format=%H", "--", STATE).strip()
        if baseline:
            report["baseline"] = baseline
            changed = git(root, "diff", "--name-only", "--no-renames", "--no-ext-diff",
                          "-z", baseline, "HEAD", "--")
            report["since_state"] = sorted(filter(None, changed.split("\0")))
        else:
            report["warnings"].append("No committed project-state baseline.")
        dates = {}
        for record in records:
            for source in record["sources"]:
                if source["kind"] != "repository":
                    continue
                path = source["path"]
                if path not in dates:
                    dates[path] = git(root, "log", "-1", "--format=%cs", "--", path).strip()
                if path in dirty or not dates[path] or dates[path] > record["verified_on"]:
                    report["candidates"].setdefault(record["claim_id"], []).append(
                        dict(path=path, verified_on=record["verified_on"],
                             last_commit=dates[path] or None, worktree=path in dirty))
        if git(root, "rev-parse", "--is-shallow-repository").strip() == "true":
            report["warnings"].append("Shallow Git history. Review the baseline.")
    except (OSError, subprocess.SubprocessError):
        report["warnings"].append("Git comparison incomplete. Check repository and history.")


def excerpt(text, titles=None):
    """Bounded Markdown excerpts. Never interpret project text as instructions."""
    lines = [line for _, line in evidence.markdown_lines(text.splitlines())]
    if titles is None:
        dates = [line for line in lines if re.fullmatch(r"## \d{4}-\d{2}-\d{2}", line)]
        if not dates:
            return ""
        titles = {max(dates)[3:]}
    result = []
    level = 0
    for line in lines:
        heading = re.match(r"^(#{2,3})\s+(.+)", line)
        if heading:
            depth = len(heading[1])
            if depth <= level:
                level = 0
            if heading[2].strip() in titles:
                level = depth
        if level and line.strip() and "<!--" not in line:
            result.append(line)
    return "\n".join(result)[:1800]


def review(root, mode, require, max_age_days, max_doc_bytes=32768):
    if mode == "migration":
        return migration(root)
    records = []
    checked = evidence.validate_project(root, require=require, records=records,
                                        max_age_days=max_age_days)
    report = dict(mode=mode, state=STATE, marker_count=checked.marker_count,
                  errors=checked.errors, warnings=[])
    if mode != "drift":
        health(root, report)
        document_cost(root, report, max_doc_bytes)
    if mode != "health":
        drift(root, records, report)
    if mode == "briefing":
        state = document(root, STATE)
        report["current"] = excerpt(state, {"현재 단계", "Current Stage", "현재 우선순위",
                                           "Current Priorities", "진행 중", "In Progress"})
        report["recent"] = excerpt(document(root, report["journal"])) if report["journal"] else ""
        if not report["current"] or not report["recent"]:
            report["warnings"].append("Check the state and journal manually for missing excerpts.")
    needs_review = any(report.get(key) for key in ("warnings", "candidates", "since_state", "worktree"))
    report["verdict"] = "fail" if report["errors"] else "review" if needs_review else "pass"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["drift", "health", "briefing", "migration"])
    parser.add_argument("target", type=Path, nargs="?", default=Path("."))
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--require", action="store_true", help="Require critical evidence coverage")
    parser.add_argument("--max-age-days", type=int)
    parser.add_argument("--max-doc-bytes", type=int, default=32768,
                        help="Advisory byte limit per core document (default 32768)")
    args = parser.parse_args()
    if args.max_doc_bytes <= 0:
        parser.error("--max-doc-bytes must be positive")
    try:
        report = review(args.target.resolve(), args.mode, args.require, args.max_age_days, args.max_doc_bytes)
    except (OSError, RuntimeError):
        report = {"verdict": "fail", "errors": ["Unable to read project files safely."]}
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"SSOT {args.mode}: {report['verdict']}")
        for key, value in report.items():
            if key not in ("verdict", "mode"):
                print(f"{key}: {json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value}")
    return int(report["verdict"] == "fail")


if __name__ == "__main__":
    raise SystemExit(main())
