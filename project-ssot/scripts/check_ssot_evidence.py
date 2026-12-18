#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Sequence


MARKER_NAME = "project-ssot:evidence"
MARKER_PATTERN = re.compile(
    r"^[ \t]*<!-- project-ssot:evidence (?P<payload>\{.*\}) -->[ \t]*$"
)
CLAIM_ID_PATTERN = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}\Z")
LIST_CLAIM_PATTERN = re.compile(r"^[ \t]*(?:[-*+]|[1-9][0-9]*\.)[ \t]+(?P<body>\S.*)$")
H2_PATTERN = re.compile(r"^##[ \t]+(?P<title>[^#].*?)[ \t]*$")
CRITICAL_SECTIONS = frozenset(
    {
        "현재 기능",
        "알려진 제약",
        "기술 부채",
        "Current Features",
        "Known Constraints",
        "Technical Debt",
    }
)
MARKER_FIELDS = frozenset({"claim_id", "verified_on", "sources"})
PERSONAL_HOME_PATH = re.compile(
    r"/(?:Users|home)/[^/\s]+/|[A-Za-z]:[\\/]+Users[\\/]+[^\\/\s]+[\\/]+"
)
COMMON_SECRET = re.compile(
    r"-----BEGIN (([E]NCRYPTED|[D]SA|[E]C|[R]SA|[O]PENSSH) )?PRIVATE KEY-----"
    r"|g[h][pousr]_[A-Za-z0-9_]{20,}|A[K]IA[0-9A-Z]{16}"
)


class CheckReport:
    def __init__(
        self,
        *,
        errors: list[str],
        marker_count: int,
        claim_ids: list[str],
        state_path: str,
    ) -> None:
        self.errors = errors
        self.marker_count = marker_count
        self.claim_ids = claim_ids
        self.state_path = state_path

    def as_dict(self) -> dict[str, object]:
        return {
            "schema_version": 1,
            "state_path": self.state_path,
            "marker_count": self.marker_count,
            "claim_ids": self.claim_ids,
            "errors": self.errors,
            "verdict": "pass" if not self.errors else "fail",
        }


def _closed_fields(
    value: dict[str, object], expected: frozenset[str], label: str, errors: list[str]
) -> None:
    missing = sorted(expected - set(value))
    unexpected = sorted(set(value) - expected)
    if missing:
        errors.append(f"{label}: missing fields {missing!r}")
    if unexpected:
        errors.append(f"{label}: unexpected fields {unexpected!r}")


def _safe_relative_path(value: object, label: str, errors: list[str]) -> str | None:
    if not isinstance(value, str) or not value:
        errors.append(f"{label}: path must be a nonempty string")
        return None
    path = PurePosixPath(value)
    windows = PureWindowsPath(value)
    if (
        path.is_absolute()
        or windows.drive
        or ".." in path.parts
        or "." in path.parts
        or "\\" in value
        or any(character in value for character in ("\0", "\n", "\r"))
        or "<!--" in value
        or "-->" in value
        or path.as_posix() != value
    ):
        errors.append(f"{label}: path must be canonical project-relative POSIX: {value!r}")
        return None
    return value


def _path_has_symlink(root: Path, relative: str) -> bool:
    current = root
    for part in PurePosixPath(relative).parts:
        current = current / part
        if current.is_symlink():
            return True
    return False


def _validate_repository_source(
    root: Path, state_path: str, value: dict[str, object], label: str, errors: list[str]
) -> None:
    _closed_fields(value, frozenset({"kind", "path"}), label, errors)
    relative = _safe_relative_path(value.get("path"), f"{label}.path", errors)
    if relative is None:
        return
    if relative == state_path:
        errors.append(f"{label}.path must not cite the project-state file itself")
        return
    if _path_has_symlink(root, relative):
        errors.append(f"{label}.path must not traverse a symlink: {relative!r}")
        return
    candidate = root / relative
    if not candidate.exists():
        errors.append(f"{label}.path does not exist: {relative!r}")
        return
    try:
        candidate.resolve(strict=True).relative_to(root.resolve(strict=True))
        if candidate.samefile(root / state_path):
            errors.append(f"{label}.path must not cite the project-state file itself")
            return
    except (OSError, ValueError):
        errors.append(f"{label}.path escapes the project root: {relative!r}")
        return
    if not candidate.is_file():
        errors.append(f"{label}.path is not a regular file: {relative!r}")


def _validate_external_source(
    value: dict[str, object], label: str, errors: list[str]
) -> None:
    _closed_fields(value, frozenset({"kind", "reference"}), label, errors)
    reference = value.get("reference")
    if (
        not isinstance(reference, str)
        or not reference.strip()
        or len(reference) > 256
        or "\n" in reference
        or "\r" in reference
    ):
        errors.append(f"{label}.reference must be a bounded nonempty single-line string")
    elif PERSONAL_HOME_PATH.search(reference):
        errors.append(f"{label}.reference contains a personal home path")
    elif "<!--" in reference or "-->" in reference:
        errors.append(f"{label}.reference must not contain an HTML comment delimiter")
    elif COMMON_SECRET.search(reference):
        errors.append(f"{label}.reference resembles a secret and must not be recorded")


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    value: dict[str, object] = {}
    for key, item in pairs:
        if key in value:
            raise ValueError(f"duplicate JSON key: {key}")
        value[key] = item
    return value


def _parse_verified_date(
    value: object,
    *,
    today: date,
    max_age_days: int | None,
    label: str,
    errors: list[str],
) -> None:
    if not isinstance(value, str):
        errors.append(f"{label}.verified_on must be a valid ISO date")
        return
    try:
        verified = date.fromisoformat(value)
    except ValueError:
        errors.append(f"{label}.verified_on must be a valid ISO date")
        return
    if verified > today:
        errors.append(f"{label}.verified_on must not be in the future")
    if max_age_days is not None and (today - verified).days > max_age_days:
        errors.append(
            f"{label}.verified_on is older than {max_age_days} days"
        )


def _validate_marker(
    payload: str,
    *,
    root: Path,
    state_path: str,
    today: date,
    max_age_days: int | None,
    line_number: int,
    errors: list[str],
) -> str | None:
    label = f"line {line_number} evidence marker"
    try:
        value = json.loads(payload, object_pairs_hook=_unique_object)
    except (json.JSONDecodeError, ValueError):
        errors.append(f"{label} must contain valid JSON with unique keys")
        return None
    if not isinstance(value, dict):
        errors.append(f"{label} JSON must be an object")
        return None
    _closed_fields(value, MARKER_FIELDS, label, errors)
    claim_id = value.get("claim_id")
    if not isinstance(claim_id, str) or not CLAIM_ID_PATTERN.fullmatch(claim_id):
        errors.append(
            f"{label}.claim_id must use lowercase letters, digits, dots, underscores, or hyphens"
        )
        parsed_claim_id = None
    else:
        parsed_claim_id = claim_id
    _parse_verified_date(
        value.get("verified_on"),
        today=today,
        max_age_days=max_age_days,
        label=label,
        errors=errors,
    )
    sources = value.get("sources")
    if not isinstance(sources, list) or not sources:
        errors.append(f"{label}.sources must be a nonempty list")
        return parsed_claim_id
    source_fingerprints: list[str] = []
    for index, source in enumerate(sources):
        source_label = f"{label}.sources[{index}]"
        if not isinstance(source, dict):
            errors.append(f"{source_label} must be an object")
            continue
        kind = source.get("kind")
        source_fingerprints.append(
            json.dumps(
                {
                    "kind": kind,
                    "value": (
                        source.get("path")
                        if kind == "repository"
                        else source.get("reference")
                    ),
                },
                ensure_ascii=False,
                sort_keys=True,
            )
        )
        if kind == "repository":
            _validate_repository_source(root, state_path, source, source_label, errors)
        elif kind == "external":
            _validate_external_source(source, source_label, errors)
        else:
            errors.append(f"{source_label}.kind must be repository or external")
    if len(source_fingerprints) != len(set(source_fingerprints)):
        errors.append(f"{label}.sources must not contain duplicates")
    return parsed_claim_id


def _load_state(root: Path, state_path: str, errors: list[str]) -> str | None:
    relative = _safe_relative_path(state_path, "state_path", errors)
    if relative is None:
        return None
    if _path_has_symlink(root, relative):
        errors.append("state_path must not traverse a symlink")
        return None
    path = root / relative
    if not path.exists():
        errors.append(f"state_path does not exist: {relative}")
        return None
    if not path.is_file():
        errors.append(f"state_path is not a regular file: {relative}")
        return None
    try:
        return path.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        errors.append("state_path must be valid UTF-8")
        return None


def markdown_lines(lines):
    """Yield original zero-based line numbers outside fenced examples."""
    fence = ""
    for index, line in enumerate(lines):
        stripped = line.lstrip()
        if fence:
            if stripped.startswith(fence) and not stripped.rstrip().strip(fence[0]):
                fence = ""
            continue
        match = re.match(r"(```+|~~~+)", stripped)
        if match and not (stripped.startswith("`") and "`" in stripped[match.end():]):
            fence = match.group()
            continue
        yield index, line


def validate_project(
    root: Path,
    *,
    today: date | None = None,
    require: bool = False,
    max_age_days: int | None = None,
    state_path: str = "ssot/project-state.md",
    records: list[dict] | None = None,
) -> CheckReport:
    errors: list[str] = []
    if max_age_days is not None and max_age_days < 0:
        errors.append("max_age_days must be nonnegative")
    root = Path(root)
    if not root.is_dir():
        errors.append("project root must be an existing directory")
        return CheckReport(
            errors=errors, marker_count=0, claim_ids=[], state_path=state_path
        )
    current_date = today or date.today()
    text = _load_state(root, state_path, errors)
    if text is None:
        return CheckReport(
            errors=errors, marker_count=0, claim_ids=[], state_path=state_path
        )

    lines = text.splitlines()
    current_h2: str | None = None
    critical_claim_lines: list[int] = []
    covered_claim_lines: set[int] = set()
    claim_ids: list[str] = []
    marker_count = 0

    for index, line in markdown_lines(lines):
        heading = H2_PATTERN.fullmatch(line)
        if heading:
            current_h2 = heading.group("title").strip()
            continue
        claim = LIST_CLAIM_PATTERN.fullmatch(line)
        if claim and current_h2 in CRITICAL_SECTIONS:
            critical_claim_lines.append(index)

        if MARKER_NAME not in line:
            continue
        match = MARKER_PATTERN.fullmatch(line)
        if match is None:
            errors.append(f"line {index + 1} evidence marker must be single-line canonical form")
            continue
        marker_count += 1
        if index == 0 or LIST_CLAIM_PATTERN.fullmatch(lines[index - 1]) is None:
            errors.append(
                f"line {index + 1} evidence marker must immediately follow a Markdown list claim"
            )
        else:
            covered_claim_lines.add(index - 1)
        before = len(errors)
        claim_id = _validate_marker(
            match.group("payload"),
            root=root,
            state_path=state_path,
            today=current_date,
            max_age_days=max_age_days,
            line_number=index + 1,
            errors=errors,
        )
        if claim_id is not None:
            claim_ids.append(claim_id)
            if records is not None and len(errors) == before:
                records.append(json.loads(match.group("payload")))

    duplicates = sorted(
        {claim_id for claim_id in claim_ids if claim_ids.count(claim_id) > 1}
    )
    if duplicates:
        errors.append(f"duplicate claim_id values: {duplicates!r}")
    if require:
        for index in critical_claim_lines:
            if index not in covered_claim_lines:
                errors.append(
                    f"line {index + 1} critical current-state claim is missing evidence marker"
                )
    return CheckReport(
        errors=errors,
        marker_count=marker_count,
        claim_ids=sorted(set(claim_ids)),
        state_path=state_path,
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate optional evidence markers in ssot/project-state.md without executing them."
    )
    parser.add_argument("target", nargs="?", default=".")
    parser.add_argument("--state-path", default="ssot/project-state.md")
    parser.add_argument("--require", action="store_true")
    parser.add_argument("--max-age-days", type=int)
    parser.add_argument("--today")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.max_age_days is not None and args.max_age_days < 0:
        parser.error("--max-age-days must be nonnegative")
    if args.today:
        try:
            current_date = date.fromisoformat(args.today)
        except ValueError:
            parser.error("--today must be a valid ISO date")
    else:
        current_date = date.today()
    report = validate_project(
        Path(args.target),
        today=current_date,
        require=args.require,
        max_age_days=args.max_age_days,
        state_path=args.state_path,
    )
    payload = report.as_dict()
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(
            f"{payload['verdict']}: {report.marker_count} evidence marker(s), "
            f"{len(report.errors)} error(s)"
        )
        for error in report.errors:
            print(f"- {error}")
    return 1 if report.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
