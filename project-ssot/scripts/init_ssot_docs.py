#!/usr/bin/env python3
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import date
import errno
from enum import Enum
import os
from pathlib import Path
import re
import secrets
import stat
import sys
from string import Template
from typing import Iterable, NamedTuple


SKILL_ROOT = Path(__file__).resolve().parents[1]
ASSETS = SKILL_ROOT / "assets"
DEFAULT_LANGUAGE = "ko"
SUPPORTED_LANGUAGES = {"ko", "en"}
BOUNDARY = ('`ssot/`에는 아래 역할의 공식 문서만 둡니다. 일반 문서·계획은 `docs/`에, 보고서·로그는 필요한 경우 `artifacts/`에 둡니다.', 'Reserve `ssot/` for the listed roles only. Use `docs/` for general documents and plans, and `artifacts/` for reports and logs when needed.')
SSOT_HEADINGS = (
    "## Project SSOT 문서 규칙",
    "## Project SSOT Documentation Rules",
)
CURRENT_CONTRACT_VERSION = 4
AGENTS_BEGIN = "<!-- project-ssot:agents-contract begin version={version} -->"
AGENTS_END = "<!-- project-ssot:agents-contract end -->"
CONSTITUTION_MARKER = "<!-- project-ssot:docs-constitution version={version} -->"
AGENTS_V4_REQUIRED_TOKENS = (
    "ssot/README.md",
    "ssot/project-state.md",
    "ssot/architecture/system-overview.md",
    "ssot/decisions/",
    "ssot/journal/",
    "ssot/ideas/",
    "ssot/architecture/*",
    "ssot/decisions/ADR-XXX-*.md",
    "ssot/journal/YYYY-MM.md",
    "ssot/ideas/YYYY-MM-*.md",
)
CONSTITUTION_V4_REQUIRED_TOKENS = AGENTS_V4_REQUIRED_TOKENS[:6]
AGENTS_V4_REQUIRED_SEMANTIC_GROUPS = (
    (
        "프로젝트 변경 전 `ssot/README.md`와 `ssot/project-state.md`를 읽고, 현재 상태는 `ssot/project-state.md`만을 기준으로 판단합니다.",
        "Before project changes, read `ssot/README.md` and `ssot/project-state.md`; judge current state only by `ssot/project-state.md`.",
    ),
    ("## 문서 읽기 라우팅", "## Document Read Routing"),
    (
        "| 현재 상태, 기능, 우선순위, 제약, 기술 부채 | `ssot/project-state.md` |",
        "| Current state, features, priorities, constraints, or technical debt | `ssot/project-state.md` |",
    ),
    (
        "| 전체 아키텍처와 시스템 동작 | `ssot/architecture/system-overview.md` |",
        "| Overall architecture and system behavior | `ssot/architecture/system-overview.md` |",
    ),
    (
        "| 중요한 결정과 이유 | `ssot/decisions/`의 관련 ADR |",
        "| Important decisions and reasons | The relevant ADR in `ssot/decisions/` |",
    ),
    (
        "| 완료된 작업과 이력 | `ssot/journal/`의 관련 월별 파일 |",
        "| Completed work and history | The relevant monthly file in `ssot/journal/` |",
    ),
    (
        "| 채택되지 않은 아이디어 | `ssot/ideas/`의 관련 파일 |",
        "| Unadopted ideas | The relevant file in `ssot/ideas/` |",
    ),
    (
        "| 문서 역할과 유지보수 규칙 | `ssot/README.md` |",
        "| Document roles and maintenance rules | `ssot/README.md` |",
    ),
    ("## 문서 쓰기 라우팅", "## Document Write Routing"),
    (
        "- 현재 상태, 기능, 우선순위, 제약, 기술 부채, 로드맵이 바뀌면 `ssot/project-state.md`를 갱신합니다.",
        "- When current state, features, priorities, constraints, technical debt, or roadmap changes, update `ssot/project-state.md`.",
    ),
    (
        "- 시스템 구조나 동작이 바뀌면 관련 `ssot/architecture/*`를 갱신합니다.",
        "- When system structure or behavior changes, update the relevant `ssot/architecture/*`.",
    ),
    (
        "- 중요한 결정은 새 `ssot/decisions/ADR-XXX-*.md`로 기록합니다.",
        "- Record an important decision in a new `ssot/decisions/ADR-XXX-*.md`.",
    ),
    (
        "- 완료된 작업은 `ssot/journal/YYYY-MM.md`에 기록합니다.",
        "- Record completed work in `ssot/journal/YYYY-MM.md`.",
    ),
    (
        "- 미채택 아이디어는 `ssot/ideas/YYYY-MM-*.md`에 기록하고, 채택되면 공식 문서로 승격합니다.",
        "- Record unadopted ideas in `ssot/ideas/YYYY-MM-*.md`, and promote them to official documents when adopted.",
    ),
    (
        "세부 architecture 문서는 `system-overview.md`에서 연결된 관련 문서만 읽고 파일명을 추측하지 않습니다.",
        "Read detailed architecture documents only when they are linked from `system-overview.md` and relevant; do not guess filenames.",
    ),
    (
        "상세 프로젝트 지식을 `AGENTS.md`에 중복하지 않습니다.",
        "Do not duplicate detailed project knowledge in `AGENTS.md`.",
    ),
    (
        "하나의 변경이 여러 역할에 해당하면 관련 SSOT 문서를 모두 갱신합니다. 상세 규칙은 `ssot/README.md`를 따릅니다.",
        "When one change spans multiple roles, update every related SSOT document. Follow `ssot/README.md` for detailed rules.",
    ),
    (
        "요청이나 확인된 구현으로 확정되지 않은 프로젝트 사실을 추측해 문서화하지 않습니다. 변경 범위가 실질적으로 모호하면 SSOT 변경을 추론으로 확대하지 말고 모호함을 보고합니다.",
        "Do not document project facts that are not established by the request or verified implementation. If the change scope is materially ambiguous, report the ambiguity instead of broadening SSOT changes by inference.",
    ),
)
CONSTITUTION_V4_REQUIRED_SEMANTIC_GROUPS = (
    (
        "현재 프로젝트 상태는 반드시 `ssot/project-state.md`에만 기록합니다.",
        "The current project state must be recorded only in `ssot/project-state.md`.",
    ),
    ("### 문서 역할 분리", "### Document Role Separation"),
    (
        "- `ssot/project-state.md`: 지금 사실인 현재 상태",
        "- `ssot/project-state.md`: what is true now",
    ),
    (
        "- `ssot/architecture/*`: 지금 시스템이 동작하는 방식",
        "- `ssot/architecture/*`: how the system works now",
    ),
    (
        "- `ssot/decisions/*`: 중요한 결정이 내려진 이유",
        "- `ssot/decisions/*`: why important decisions were made",
    ),
    (
        "- `ssot/journal/*`: 완료된 작업이 일어난 시점과 이력",
        "- `ssot/journal/*`: when completed work happened",
    ),
    (
        "- `ssot/ideas/YYYY-MM-brainstorming.md`: 공식 현재 상태가 아닌 브레인스토밍과 후보 아이디어",
        "- `ssot/ideas/YYYY-MM-brainstorming.md`: brainstorming and candidate ideas that are not official current state",
    ),
    (
        "`ssot/architecture/system-overview.md`는 고정된 architecture 진입점입니다. 프로젝트별 세부 architecture 문서는 이 문서에서 역할과 함께 링크하며, 링크되고 현재 질문이나 작업과 관련된 문서만 읽습니다. 링크되지 않은 파일명을 추측하지 않습니다.",
        "`ssot/architecture/system-overview.md` is the fixed architecture entry point. It links project-specific detailed architecture documents together with their roles; read only documents that are linked there and relevant to the current question or task. Do not guess unlinked filenames.",
    ),
    ("## 변경 규칙", "## Change Rules"),
    (
        "아이디어가 실제 방향으로 채택되면 `ssot/project-state.md`, `ssot/architecture/*`, `ssot/decisions/*` 중 맞는 위치로 승격합니다.",
        "When an idea is adopted, promote it to the right place in `ssot/project-state.md`, `ssot/architecture/*`, or `ssot/decisions/*`.",
    ),
    ("## AI 작업 규칙", "## AI Work Rules"),
    (
        "- `ssot/project-state.md`가 현재 상태와 일치하는지 확인합니다.",
        "- Confirm whether `ssot/project-state.md` still matches current state.",
    ),
    (
        "- 구조나 동작이 바뀌었으면 `ssot/architecture/*`를 갱신합니다.",
        "- Update `ssot/architecture/*` if structure or behavior changed.",
    ),
    (
        "- 중요한 결정에는 ADR을 추가합니다.",
        "- Add an ADR for important decisions.",
    ),
    (
        "- 완료된 작업은 `ssot/journal/YYYY-MM.md`에 기록합니다.",
        "- Record completed work in `ssot/journal/YYYY-MM.md`.",
    ),
)
_CONSTITUTION_LEGACY_REQUIRED_SEMANTIC_GROUPS = (
    CONSTITUTION_V4_REQUIRED_SEMANTIC_GROUPS
)
CONSTITUTION_V4_REQUIRED_SEMANTIC_GROUPS += (
    ("## 추론 및 모호성", "## Inference and Ambiguity"),
    (
        "승인된 결정만으로 구현 사실, 현재 아키텍처, 완료 이력을 추론하지 않습니다.",
        "An accepted decision alone does not establish implementation, current architecture, or completed work.",
    ),
    (
        "현재 상태 사실만으로 문서에 없는 아키텍처 세부사항을 만들어내지 않습니다.",
        "A current-state fact does not authorize inventing architecture details absent from the documentation.",
    ),
    (
        "완료 증거가 없으면 완료 이력에 기록하지 않습니다.",
        "Without completion evidence, do not add a completed-history entry.",
    ),
    (
        "확인된 사실이 여러 역할에 걸치면 관련 SSOT 문서를 모두 갱신합니다.",
        "When verified facts span multiple roles, update every related SSOT document.",
    ),
    (
        "변경 범위가 실질적으로 모호하면 기존 내용을 보존하고 모호함을 보고합니다.",
        "If the change scope is materially ambiguous, preserve existing content and report the ambiguity.",
    ),
)

_AGENTS_BEGIN_PATTERN = re.compile(
    r"<!-- project-ssot:agents-contract begin version=([0-9]{1,9}) -->"
)
_CONSTITUTION_MARKER_PATTERN = re.compile(
    r"<!-- project-ssot:docs-constitution version=([0-9]{1,9}) -->"
)
_ISO_DATE_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_UTF8_BOM = b"\xef\xbb\xbf"


class ContractState(str, Enum):
    NOT_INSTALLED = "not_installed"
    LEGACY_UNVERSIONED = "legacy_unversioned"
    CURRENT_V4 = "current_v4"
    OUTDATED = "outdated"
    UNSUPPORTED_NEWER = "unsupported_newer"
    INVALID_MARKER = "invalid_marker"
    AMBIGUOUS = "ambiguous"


class ContractAction(str, Enum):
    CREATE = "create"
    APPEND = "append"
    SKIP = "skip"
    REVIEW = "review"


class ContractInspection(NamedTuple):
    state: ContractState
    version: int | None


class ManagedFileSnapshot(NamedTuple):
    content: str
    identity: tuple[int, int]


class AgentsAppendReceipt(NamedTuple):
    identity: tuple[int, int]
    original_size: int
    appended_size: int


def _decode_utf8(payload: bytes) -> str:
    """Decode UTF-8 for inspection while treating an initial BOM as metadata."""
    encoding = "utf-8-sig" if payload.startswith(_UTF8_BOM) else "utf-8"
    return payload.decode(encoding)


def _newline_bytes(payload: bytes) -> bytes:
    """Use CRLF when the existing file contains it; otherwise use LF."""
    return b"\r\n" if b"\r\n" in payload else b"\n"


def _agents_append_suffix(payload: bytes, section: str) -> bytes:
    """Build the suffix without rewriting any existing AGENTS bytes."""
    _decode_utf8(payload)
    newline = _newline_bytes(payload)
    normalized_section = section.replace("\r\n", "\n").replace("\r", "\n")
    section_bytes = normalized_section.replace("\n", newline.decode()).encode("utf-8")
    return newline * 2 + section_bytes


def _fence_parts(line: str) -> tuple[str, int, str] | None:
    leading_spaces = len(line) - len(line.lstrip(" "))
    if leading_spaces > 3:
        return None

    fence = line[leading_spaces:]
    if not fence or fence[0] not in ("`", "~"):
        return None

    marker = fence[0]
    marker_length = len(fence) - len(fence.lstrip(marker))
    if marker_length < 3:
        return None

    return marker, marker_length, fence[marker_length:]


def _html_comment_state(line: str, starts_open: bool) -> tuple[bool, bool]:
    if starts_open:
        return "-->" not in line, True

    leading_spaces = len(line) - len(line.lstrip(" "))
    if leading_spaces > 3:
        return False, False

    markdown_content = line[leading_spaces:]
    if not markdown_content.startswith("<!--"):
        return False, False

    return "-->" not in markdown_content[len("<!--"):], True


def _active_markdown_lines(content: str) -> list[tuple[int, str]]:
    active: list[tuple[int, str]] = []
    open_fence: tuple[str, int] | None = None
    open_comment = False

    for index, line in enumerate(content.splitlines()):
        fence_parts = _fence_parts(line)
        if open_fence is not None:
            if fence_parts is not None:
                marker, marker_length, remainder = fence_parts
                if (
                    marker == open_fence[0]
                    and marker_length >= open_fence[1]
                    and not remainder.strip(" \t")
                ):
                    open_fence = None
            continue

        if open_comment:
            open_comment, _ = _html_comment_state(line, starts_open=True)
            continue

        if fence_parts is not None:
            marker, marker_length, remainder = fence_parts
            if marker == "~" or "`" not in remainder:
                open_fence = (marker, marker_length)
                continue

        leading_spaces = len(line) - len(line.lstrip(" "))
        markdown_content = line[leading_spaces:].rstrip()
        if (
            leading_spaces <= 3
            and markdown_content.startswith("<!-- project-ssot:")
            and markdown_content.endswith("-->")
        ):
            active.append((index, markdown_content))
            continue

        open_comment, contains_comment = _html_comment_state(line, starts_open=False)
        if contains_comment:
            continue

        if leading_spaces <= 3:
            active.append((index, markdown_content))

    return active


def _has_ssot_heading(content: str) -> bool:
    return any(line in SSOT_HEADINGS for _, line in _active_markdown_lines(content))


def _versioned_state(version: int) -> ContractState:
    if version < CURRENT_CONTRACT_VERSION:
        return ContractState.OUTDATED
    if version > CURRENT_CONTRACT_VERSION:
        return ContractState.UNSUPPORTED_NEWER
    return ContractState.CURRENT_V4


def _contains_required_token(content: str, token: str) -> bool:
    path_character = r"[\w./*?-]"
    pattern = rf"(?<!{path_character}){re.escape(token)}(?!{path_character})"
    return re.search(pattern, content) is not None


def _is_reserved_control(line: str, name: str) -> bool:
    prefix = f"<!-- project-ssot:{name}"
    if not line.startswith(prefix):
        return False
    remainder = line[len(prefix):]
    return remainder.startswith((" ", "\t", "-->"))


def _has_required_semantic_groups(
    lines: list[str],
    groups: tuple[tuple[str, ...], ...],
) -> bool:
    active_lines = set(lines)
    return all(any(alternative in active_lines for alternative in group) for group in groups)


def inspect_agents_contract(content: str) -> ContractInspection:
    active = _active_markdown_lines(content)
    headings = [(index, line) for index, line in active if line in SSOT_HEADINGS]
    begins: list[tuple[int, int]] = []
    ends: list[int] = []
    malformed_control = False

    for index, line in active:
        begin_match = _AGENTS_BEGIN_PATTERN.fullmatch(line)
        if begin_match is not None:
            begins.append((index, int(begin_match.group(1))))
        elif line == AGENTS_END:
            ends.append(index)
        elif _is_reserved_control(line, "agents-contract"):
            malformed_control = True

    if len(begins) > 1 or len(ends) > 1:
        return ContractInspection(ContractState.AMBIGUOUS, None)

    version = begins[0][1] if len(begins) == 1 else None
    if malformed_control or len(begins) != len(ends):
        return ContractInspection(ContractState.INVALID_MARKER, version)

    if not begins:
        if len(headings) > 1:
            return ContractInspection(ContractState.AMBIGUOUS, None)
        state = ContractState.LEGACY_UNVERSIONED if headings else ContractState.NOT_INSTALLED
        return ContractInspection(state, None)

    begin_index = begins[0][0]
    end_index = ends[0]
    if begin_index >= end_index:
        return ContractInspection(ContractState.INVALID_MARKER, version)

    headings_inside = [
        index for index, _ in headings if begin_index < index < end_index
    ]
    if len(headings) != 1 or len(headings_inside) != 1:
        return ContractInspection(ContractState.AMBIGUOUS, version)

    managed_lines = [
        line for index, line in active if begin_index < index < end_index
    ]
    if version == CURRENT_CONTRACT_VERSION and not set(BOUNDARY).intersection(managed_lines):
        return ContractInspection(ContractState.AMBIGUOUS, version)
    if version is not None and version < CURRENT_CONTRACT_VERSION:
        managed_lines = [line.replace("docs/", "ssot/") for line in managed_lines]
    managed_content = "\n".join(managed_lines)
    if any(
        not _contains_required_token(managed_content, token)
        for token in AGENTS_V4_REQUIRED_TOKENS
    ):
        return ContractInspection(ContractState.AMBIGUOUS, version)
    if not _has_required_semantic_groups(
        managed_lines,
        AGENTS_V4_REQUIRED_SEMANTIC_GROUPS,
    ):
        return ContractInspection(ContractState.AMBIGUOUS, version)

    assert version is not None
    return ContractInspection(_versioned_state(version), version)


def inspect_constitution_contract(content: str) -> ContractInspection:
    active = _active_markdown_lines(content)
    markers: list[tuple[int, int]] = []
    malformed_control = False

    for index, line in active:
        marker_match = _CONSTITUTION_MARKER_PATTERN.fullmatch(line)
        if marker_match is not None:
            markers.append((index, int(marker_match.group(1))))
        elif _is_reserved_control(line, "docs-constitution"):
            malformed_control = True

    if len(markers) > 1:
        return ContractInspection(ContractState.AMBIGUOUS, None)
    if malformed_control:
        version = markers[0][1] if markers else None
        return ContractInspection(ContractState.INVALID_MARKER, version)

    active_lines = [line for _, line in active]
    if markers and markers[0][1] == CURRENT_CONTRACT_VERSION and not set(BOUNDARY).intersection(active_lines):
        return ContractInspection(ContractState.AMBIGUOUS, CURRENT_CONTRACT_VERSION)
    if not markers or markers[0][1] < CURRENT_CONTRACT_VERSION:
        active_lines = [line.replace("docs/", "ssot/") for line in active_lines]
    active_content = "\n".join(active_lines)
    has_required_tokens = all(
        _contains_required_token(active_content, token)
        for token in CONSTITUTION_V4_REQUIRED_TOKENS
    )
    has_required_semantics = _has_required_semantic_groups(
        active_lines,
        (
            CONSTITUTION_V4_REQUIRED_SEMANTIC_GROUPS
            if markers
            else _CONSTITUTION_LEGACY_REQUIRED_SEMANTIC_GROUPS
        ),
    )
    if not markers:
        state = (
            ContractState.LEGACY_UNVERSIONED
            if has_required_tokens and has_required_semantics
            else ContractState.NOT_INSTALLED
        )
        return ContractInspection(state, None)

    version = markers[0][1]
    if not has_required_tokens or not has_required_semantics:
        return ContractInspection(ContractState.AMBIGUOUS, version)
    return ContractInspection(_versioned_state(version), version)


def plan_contract_action(existed: bool, state: ContractState) -> ContractAction:
    if state is ContractState.NOT_INSTALLED:
        return ContractAction.APPEND if existed else ContractAction.CREATE
    if state is ContractState.CURRENT_V4:
        return ContractAction.SKIP
    return ContractAction.REVIEW


def plan_constitution_action(existed: bool, state: ContractState) -> ContractAction:
    if not existed:
        return ContractAction.CREATE
    if state is ContractState.CURRENT_V4:
        return ContractAction.SKIP
    return ContractAction.REVIEW


def _template_path(name: str, language: str) -> Path:
    if language == "ko":
        return ASSETS / name
    return ASSETS / language / name


def _render_template(name: str, values: dict[str, str], language: str) -> str:
    source = _template_path(name, language).read_text()
    return Template(source.replace("{{", "${").replace("}}", "}")).safe_substitute(values)


def _reject_aliased_managed_files(paths: Iterable[Path]) -> None:
    identities: dict[tuple[int, int], Path] = {}
    external_link_candidates: list[tuple[Path, int]] = []
    for path in paths:
        if not path.is_file():
            continue
        metadata = path.stat()
        if metadata.st_nlink > 1:
            external_link_candidates.append((path, metadata.st_nlink))
        identity = (metadata.st_dev, metadata.st_ino)
        previous = identities.get(identity)
        if previous is not None:
            raise OSError(
                f"Managed SSOT files must not alias the same file: {previous} and {path}"
            )
        identities[identity] = path

    if external_link_candidates:
        path, link_count = external_link_candidates[0]
        raise OSError(f"Managed SSOT file has link count {link_count}: {path}")


def _preflight_managed_paths(
    directories: Iterable[Path], files: Iterable[Path]
) -> dict[Path, ManagedFileSnapshot]:
    managed_files = tuple(files)
    existing_files: dict[Path, tuple[int, int]] = {}

    for path in directories:
        try:
            metadata = path.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(metadata.st_mode):
            raise OSError(f"Managed SSOT directory must not be a symlink: {path}")
        if not stat.S_ISDIR(metadata.st_mode):
            raise OSError(f"Managed SSOT directory path is not a directory: {path}")

    for path in managed_files:
        try:
            metadata = path.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(metadata.st_mode):
            raise OSError(f"Managed SSOT file must not be a symlink: {path}")
        if not stat.S_ISREG(metadata.st_mode):
            raise OSError(f"Managed SSOT file path is not a regular file: {path}")
        existing_files[path] = (metadata.st_dev, metadata.st_ino)

    _reject_aliased_managed_files(managed_files)
    return {
        path: ManagedFileSnapshot(_decode_utf8(path.read_bytes()), identity)
        for path, identity in existing_files.items()
    }


def _require_secure_mutation_support() -> None:
    """Fail closed when descriptor-relative, no-follow mutation is unavailable."""
    if (
        os.name != "posix"
        or os.open not in os.supports_dir_fd
        or os.mkdir not in os.supports_dir_fd
        or os.rmdir not in os.supports_dir_fd
        or os.stat not in os.supports_dir_fd
        or os.stat not in os.supports_follow_symlinks
        or os.unlink not in os.supports_dir_fd
        or os.link not in os.supports_dir_fd
        or os.link not in os.supports_follow_symlinks
        or not hasattr(os, "O_DIRECTORY")
        or not hasattr(os, "O_NOFOLLOW")
    ):
        raise OSError(
            errno.ENOTSUP,
            "Secure descriptor-relative SSOT installation is unsupported",
        )


def _directory_open_flags() -> int:
    return os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


@contextmanager
def _target_lock(root_fd: int, target: Path):
    """Serialize installer runs for one pinned target root."""
    lock_name = ".project-ssot.lock"
    try:
        os.mkdir(lock_name, dir_fd=root_fd)
    except FileExistsError as error:
        collision = os.stat(
            lock_name,
            dir_fd=root_fd,
            follow_symlinks=False,
        )
        if not stat.S_ISDIR(collision.st_mode):
            raise OSError(
                errno.EEXIST,
                f"SSOT installer lock path collision is not a directory: "
                f"{target / lock_name}",
            ) from error
        raise RuntimeError(
            f"Another SSOT installer run may be active for {target}; "
            f"if this is a stale lock, remove {target / lock_name} manually "
            "only after confirming no installer is active"
        ) from error

    lock_fd: int | None = None
    lock_identity: tuple[int, int] | None = None
    try:
        created = os.stat(
            lock_name,
            dir_fd=root_fd,
            follow_symlinks=False,
        )
        if not stat.S_ISDIR(created.st_mode):
            raise OSError(f"New SSOT installer lock is not a directory: {target}")
        lock_identity = (created.st_dev, created.st_ino)

        lock_fd = _open_child_directory(root_fd, lock_name, create=False)
        lock_metadata = os.fstat(lock_fd)
        opened_identity = (lock_metadata.st_dev, lock_metadata.st_ino)
        if opened_identity != lock_identity:
            raise OSError(f"SSOT installer lock changed during acquisition: {target}")
        yield
    finally:
        try:
            current = os.stat(
                lock_name,
                dir_fd=root_fd,
                follow_symlinks=False,
            )
            current_identity = (current.st_dev, current.st_ino)
            if not stat.S_ISDIR(current.st_mode):
                raise OSError(f"SSOT installer lock is not a directory: {target}")
            if lock_identity is not None and current_identity != lock_identity:
                raise OSError(f"SSOT installer lock changed while held: {target}")
            os.rmdir(lock_name, dir_fd=root_fd)
        finally:
            if lock_fd is not None:
                os.close(lock_fd)


def _open_child_directory(parent_fd: int, name: str, create: bool) -> int:
    """Open one directory component without following a swapped symlink."""
    try:
        child_fd = os.open(name, _directory_open_flags(), dir_fd=parent_fd)
    except FileNotFoundError:
        if not create:
            raise
        try:
            os.mkdir(name, dir_fd=parent_fd)
        except FileExistsError:
            pass
        child_fd = os.open(name, _directory_open_flags(), dir_fd=parent_fd)

    try:
        metadata = os.fstat(child_fd)
        if not stat.S_ISDIR(metadata.st_mode):
            raise OSError(f"Managed SSOT directory path is not a directory: {name}")
    except BaseException:
        os.close(child_fd)
        raise
    return child_fd


def _open_target_directory(target: Path) -> int:
    """Create an absolute target component-by-component and pin its identity."""
    _require_secure_mutation_support()
    if not target.is_absolute():
        raise OSError(errno.EINVAL, f"SSOT target must be absolute: {target}")

    current_fd = os.open(os.sep, _directory_open_flags())
    try:
        for component in target.parts[1:]:
            child_fd = _open_child_directory(current_fd, component, create=True)
            os.close(current_fd)
            current_fd = child_fd
        return current_fd
    except BaseException:
        os.close(current_fd)
        raise


def _open_relative_directory(root_fd: int, parts: tuple[str, ...], create: bool) -> int:
    """Traverse below the pinned root using only descriptor-relative opens."""
    current_fd = os.dup(root_fd)
    try:
        for component in parts:
            child_fd = _open_child_directory(current_fd, component, create=create)
            os.close(current_fd)
            current_fd = child_fd
        return current_fd
    except BaseException:
        os.close(current_fd)
        raise


def _relative_parts(target: Path, path: Path) -> tuple[str, ...]:
    try:
        return path.relative_to(target).parts
    except ValueError as error:
        raise OSError(errno.EINVAL, f"Managed path escapes SSOT target: {path}") from error


def _ensure_managed_directory(root_fd: int, target: Path, path: Path) -> None:
    directory_fd = _open_relative_directory(
        root_fd,
        _relative_parts(target, path),
        create=True,
    )
    os.close(directory_fd)


def _open_managed_parent(root_fd: int, target: Path, path: Path) -> int:
    parts = _relative_parts(target, path)
    if not parts:
        raise OSError(errno.EINVAL, f"Managed file path is the target directory: {path}")
    return _open_relative_directory(root_fd, parts[:-1], create=False)


def _write_all(file_fd: int, payload: bytes) -> None:
    view = memoryview(payload)
    while view:
        written = os.write(file_fd, view)
        if written == 0:
            raise OSError(errno.EIO, "Short write to managed SSOT file")
        view = view[written:]


def _verify_owned_entry(
    parent_fd: int,
    name: str,
    identity: tuple[int, int],
    path: Path,
    expected_nlink: int | None,
    *,
    unlink: bool = False,
) -> os.stat_result:
    """Verify a no-follow pathname and descriptor both identify our inode."""
    path_metadata = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
    path_identity = (path_metadata.st_dev, path_metadata.st_ino)
    if (
        not stat.S_ISREG(path_metadata.st_mode)
        or path_identity != identity
        or (expected_nlink is not None and path_metadata.st_nlink != expected_nlink)
    ):
        raise OSError(f"Managed SSOT owned path changed: {path}")

    file_fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent_fd)
    try:
        descriptor_metadata = os.fstat(file_fd)
        descriptor_identity = (
            descriptor_metadata.st_dev,
            descriptor_metadata.st_ino,
        )
        if (
            not stat.S_ISREG(descriptor_metadata.st_mode)
            or descriptor_identity != identity
            or (
                expected_nlink is not None
                and descriptor_metadata.st_nlink != expected_nlink
            )
        ):
            raise OSError(f"Managed SSOT owned descriptor changed: {path}")

        latest = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
        latest_identity = (latest.st_dev, latest.st_ino)
        if (
            not stat.S_ISREG(latest.st_mode)
            or latest_identity != identity
            or (expected_nlink is not None and latest.st_nlink != expected_nlink)
        ):
            raise OSError(f"Managed SSOT owned path changed before unlink: {path}")
        if unlink:
            os.unlink(name, dir_fd=parent_fd)
        return descriptor_metadata
    finally:
        os.close(file_fd)


def _unlink_owned_entry(
    parent_fd: int,
    name: str,
    identity: tuple[int, int],
    path: Path,
    expected_nlink: int | None,
    *,
    missing_ok: bool = False,
) -> None:
    """Unlink only after immediate pathname and no-follow descriptor verification."""
    try:
        _verify_owned_entry(
            parent_fd,
            name,
            identity,
            path,
            expected_nlink,
            unlink=True,
        )
    except FileNotFoundError:
        if missing_ok:
            return
        raise


def _create_managed_file(root_fd: int, target: Path, path: Path, content: str) -> None:
    """Write privately, then atomically publish without replacing the final path."""
    parent_fd = _open_managed_parent(root_fd, target, path)
    temp_name: str | None = None
    temp_fd: int | None = None
    temp_identity: tuple[int, int] | None = None
    final_published = False
    try:
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW
        for _ in range(128):
            candidate = f".project-ssot.tmp-{secrets.token_hex(16)}"
            try:
                temp_fd = os.open(candidate, flags, 0o600, dir_fd=parent_fd)
                temp_name = candidate
                break
            except FileExistsError:
                continue
        else:
            raise OSError(
                errno.EEXIST,
                f"Could not allocate a private managed SSOT temp for {path}",
            )

        metadata = os.fstat(temp_fd)
        temp_identity = (metadata.st_dev, metadata.st_ino)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
            raise OSError(f"Managed SSOT temp is not a private regular file: {path}")

        payload = content.encode("utf-8")
        _write_all(temp_fd, payload)
        written = os.fstat(temp_fd)
        written_identity = (written.st_dev, written.st_ino)
        if (
            not stat.S_ISREG(written.st_mode)
            or written.st_nlink != 1
            or written_identity != temp_identity
            or written.st_size != len(payload)
        ):
            raise OSError(f"Managed SSOT temp size is not complete: {path}")
        os.fsync(temp_fd)

        current = os.stat(temp_name, dir_fd=parent_fd, follow_symlinks=False)
        current_identity = (current.st_dev, current.st_ino)
        if (
            not stat.S_ISREG(current.st_mode)
            or current.st_nlink != 1
            or current_identity != temp_identity
        ):
            raise OSError(f"Managed SSOT temp changed before publish: {path}")

        os.link(
            temp_name,
            path.name,
            src_dir_fd=parent_fd,
            dst_dir_fd=parent_fd,
            follow_symlinks=False,
        )
        final_published = True
        _unlink_owned_entry(
            parent_fd,
            temp_name,
            temp_identity,
            path,
            expected_nlink=2,
        )
        temp_name = None
        _verify_owned_entry(
            parent_fd,
            path.name,
            temp_identity,
            path,
            expected_nlink=1,
        )
    except BaseException as creation_error:
        if temp_fd is not None:
            os.close(temp_fd)
            temp_fd = None
        cleanup_errors: list[tuple[str, BaseException]] = []
        if final_published and temp_identity is not None:
            try:
                _unlink_owned_entry(
                    parent_fd,
                    path.name,
                    temp_identity,
                    path,
                    expected_nlink=None,
                    missing_ok=True,
                )
            except BaseException as cleanup_error:
                cleanup_errors.append(("final", cleanup_error))
        if temp_name is not None and temp_identity is not None:
            try:
                _unlink_owned_entry(
                    parent_fd,
                    temp_name,
                    temp_identity,
                    path,
                    expected_nlink=None,
                    missing_ok=True,
                )
            except BaseException as cleanup_error:
                cleanup_errors.append(("temp", cleanup_error))
        if cleanup_errors:
            details = "; ".join(
                f"{entry}: {error}" for entry, error in cleanup_errors
            )
            raise OSError(
                errno.EIO,
                f"Failed to clean up managed SSOT publication for {path}: {details}",
            ) from creation_error
        raise
    finally:
        if temp_fd is not None:
            os.close(temp_fd)
        os.close(parent_fd)


def _replace_existing_agents(
    root_fd: int,
    target: Path,
    path: Path,
    expected_identity: tuple[int, int],
    section: str,
) -> AgentsAppendReceipt:
    """Validate identity/link count and update AGENTS through the same descriptor."""
    parent_fd = _open_managed_parent(root_fd, target, path)
    try:
        file_fd = os.open(path.name, os.O_RDWR | os.O_NOFOLLOW, dir_fd=parent_fd)
    finally:
        os.close(parent_fd)

    try:
        metadata = os.fstat(file_fd)
        actual_identity = (metadata.st_dev, metadata.st_ino)
        if not stat.S_ISREG(metadata.st_mode):
            raise OSError(f"Managed SSOT file is not a regular file: {path}")
        if metadata.st_nlink != 1:
            raise OSError(f"Managed SSOT file has link count {metadata.st_nlink}: {path}")
        if actual_identity != expected_identity:
            raise OSError(f"Managed SSOT file changed after preflight: {path}")

        original_size = metadata.st_size
        chunks: list[bytes] = []
        while True:
            chunk = os.read(file_fd, 65536)
            if not chunk:
                break
            chunks.append(chunk)
        current = b"".join(chunks)
        if len(current) != original_size:
            raise OSError(f"Managed SSOT file changed while being read: {path}")
        suffix = _agents_append_suffix(current, section)

        end_position = os.lseek(file_fd, 0, os.SEEK_END)
        if end_position != original_size:
            raise OSError(f"Managed SSOT file changed before append: {path}")

        try:
            _write_all(file_fd, suffix)
            os.fsync(file_fd)
        except BaseException as append_error:
            rollback_errors: list[tuple[str, BaseException]] = []
            try:
                os.ftruncate(file_fd, original_size)
            except BaseException as rollback_error:
                rollback_errors.append(("truncate", rollback_error))
            try:
                os.lseek(file_fd, original_size, os.SEEK_SET)
            except BaseException as rollback_error:
                rollback_errors.append(("seek", rollback_error))
            try:
                os.fsync(file_fd)
            except BaseException as rollback_error:
                rollback_errors.append(("fsync", rollback_error))

            if rollback_errors:
                details = "; ".join(
                    f"{operation}: {error}"
                    for operation, error in rollback_errors
                )
                raise OSError(
                    errno.EIO,
                    f"Failed to roll back AGENTS append for {path}: {details}",
                ) from append_error
            raise
        return AgentsAppendReceipt(
            identity=actual_identity,
            original_size=original_size,
            appended_size=original_size + len(suffix),
        )
    finally:
        os.close(file_fd)


def _rollback_agents_append(
    root_fd: int,
    target: Path,
    path: Path,
    receipt: AgentsAppendReceipt,
) -> None:
    """Restore a pre-existing AGENTS file when a later install step fails."""
    parent_fd = _open_managed_parent(root_fd, target, path)
    try:
        file_fd = os.open(path.name, os.O_RDWR | os.O_NOFOLLOW, dir_fd=parent_fd)
    finally:
        os.close(parent_fd)

    try:
        metadata = os.fstat(file_fd)
        identity = (metadata.st_dev, metadata.st_ino)
        if (
            not stat.S_ISREG(metadata.st_mode)
            or metadata.st_nlink != 1
            or identity != receipt.identity
            or metadata.st_size != receipt.appended_size
        ):
            raise OSError(f"Managed SSOT AGENTS changed before rollback: {path}")
        os.ftruncate(file_fd, receipt.original_size)
        os.fsync(file_fd)
    finally:
        os.close(file_fd)


def _validated_date(today: str | None) -> str:
    if today is None:
        return date.today().isoformat()
    if _ISO_DATE_PATTERN.fullmatch(today) is None:
        raise ValueError(f"Invalid date '{today}'; expected YYYY-MM-DD")
    date.fromisoformat(today)
    return today


def _values(root: Path, project_name: str | None, today: str | None) -> dict[str, str]:
    resolved_date = _validated_date(today)
    return {
        "PROJECT_NAME": project_name or root.name,
        "DATE": resolved_date,
        "YEAR_MONTH": resolved_date[:7],
    }


def _normalize_language(language: str) -> str:
    normalized = language.lower()
    if normalized not in SUPPORTED_LANGUAGES:
        supported = ", ".join(sorted(SUPPORTED_LANGUAGES))
        raise ValueError(f"Unsupported language '{language}'. Supported values: {supported}")
    return normalized


def _has_initial_record(root_fd, target, path):
    """Do not create monthly placeholders or a second ADR-001 on reinstall."""
    patterns = {"ideas": r"\d{4}-(?:0[1-9]|1[0-2])-.+\.md",
                "journal": r"\d{4}-(?:0[1-9]|1[0-2])\.md",
                "decisions": r"ADR-001-.+\.md"}
    pattern = patterns.get(path.parent.name)
    if not pattern:
        return False
    parent = _open_managed_parent(root_fd, target, path)
    try:
        for name in os.listdir(parent):
            if re.fullmatch(pattern, name):
                entry = os.stat(name, dir_fd=parent, follow_symlinks=False)
                if not stat.S_ISREG(entry.st_mode) or entry.st_nlink != 1:
                    raise OSError(f"Unsafe existing SSOT record: {path.parent / name}")
                return True
        return False
    finally:
        os.close(parent)


def claude_imports(text: str) -> int:
    return sum(len(re.findall(r"(?:^|\s)@(?:\./)?AGENTS\.md(?=\s|$)", line))
               for _, line in _active_markdown_lines(text))


def apply_ssot(
    root: str | Path,
    project_name: str | None = None,
    today: str | None = None,
    language: str = DEFAULT_LANGUAGE,
) -> dict[str, list[str]]:
    return _install(root, project_name, today, language, claude=False)


def _install(root, project_name, today, language, *, claude):
    display_root = Path(root).absolute()
    target = Path(root).resolve()
    selected_language = _normalize_language(language)
    values = _values(target, project_name, today)
    created: list[str] = []
    updated: list[str] = []
    skipped: list[str] = []
    agents_path = target / "AGENTS.md"
    constitution_path = target / "ssot" / "README.md"
    files: tuple[tuple[Path, str], ...] = (
        (constitution_path, "docs-README.md.template"),
        (target / "ssot" / "project-state.md", "project-state.md.template"),
        (
            target / "ssot" / "ideas" / f"{values['YEAR_MONTH']}-brainstorming.md",
            "ideas.md.template",
        ),
        (
            target / "ssot" / "architecture" / "system-overview.md",
            "system-overview.md.template",
        ),
        (
            target / "ssot" / "decisions" / "ADR-001-documentation-single-source-of-truth.md",
            "ADR-001-documentation-single-source-of-truth.md.template",
        ),
        (target / "ssot" / "journal" / f"{values['YEAR_MONTH']}.md", "journal.md.template"),
    )
    directories = (
        target / "ssot",
        target / "ssot" / "architecture",
        target / "ssot" / "decisions",
        target / "ssot" / "ideas",
        target / "ssot" / "journal",
    )
    managed_files = (agents_path, *(path for path, _ in files))
    claude_path = target / "CLAUDE.md"
    if claude:
        managed_files += (claude_path,)
    root_fd = _open_target_directory(target)
    try:
        with _target_lock(root_fd, target):
            existing_content = _preflight_managed_paths(directories, managed_files)
            agents_snapshot = existing_content.get(agents_path)
            constitution_snapshot = existing_content.get(constitution_path)
            agents_existed = agents_snapshot is not None
            constitution_existed = constitution_snapshot is not None
            agents_inspection = inspect_agents_contract(
                agents_snapshot.content if agents_snapshot is not None else ""
            )
            constitution_inspection = inspect_constitution_contract(
                constitution_snapshot.content if constitution_snapshot is not None else ""
            )
            agents_action = plan_contract_action(agents_existed, agents_inspection.state)
            constitution_action = plan_constitution_action(
                constitution_existed, constitution_inspection.state
            )

            # A v3 project must not acquire a second source of truth on reinstall.
            old = target / "docs" / "README.md"
            legacy = False
            if not old.parent.is_symlink() and not old.is_symlink() and old.is_file():
                old_text = old.read_text(encoding="utf-8-sig", errors="replace")
                legacy = any(_is_reserved_control(line, "docs-constitution")
                             for _, line in _active_markdown_lines(old_text))
            if legacy or agents_inspection.version == 3 or (
                agents_action is ContractAction.REVIEW and not constitution_existed
                and (target / "docs").is_dir()
            ):
                paths = [str(p) for p in (agents_path, old, constitution_path) if p.is_file()]
                return dict(created=[], updated=[], skipped=paths, migration_review=paths)
            migration_review: list[str] = []
            if agents_existed and agents_action is not ContractAction.SKIP:
                migration_review.append(str(display_root / "AGENTS.md"))
            if constitution_action is ContractAction.REVIEW:
                migration_review.append(str(display_root / "ssot" / "README.md"))

            agents_section = _render_template(
                "AGENTS.md.template", values, selected_language
            )
            append_receipt: AgentsAppendReceipt | None = None
            try:
                if agents_action is ContractAction.APPEND:
                    assert agents_snapshot is not None
                    append_receipt = _replace_existing_agents(
                        root_fd,
                        target,
                        agents_path,
                        agents_snapshot.identity,
                        agents_section,
                    )
                    updated.append(str(agents_path))

                for directory in directories:
                    _ensure_managed_directory(root_fd, target, directory)

                if agents_action in (ContractAction.SKIP, ContractAction.REVIEW):
                    skipped.append(str(agents_path))

                constitution = _render_template(
                    "docs-README.md.template", values, selected_language
                )
                if constitution_action is ContractAction.CREATE:
                    _create_managed_file(root_fd, target, constitution_path, constitution)
                    created.append(str(constitution_path))
                else:
                    skipped.append(str(constitution_path))

                for path, template in files[1:]:
                    if path in existing_content:
                        skipped.append(str(path))
                        continue
                    if constitution_existed and _has_initial_record(root_fd, target, path):
                        continue
                    content = _render_template(template, values, selected_language)
                    _create_managed_file(root_fd, target, path, content)
                    created.append(str(path))
                for name in skipped:
                    path = Path(name)
                    parent = _open_managed_parent(root_fd, target, path)
                    try:
                        _verify_owned_entry(parent, path.name, existing_content[path].identity, path, 1)
                    finally:
                        os.close(parent)

                # A fresh bootstrap must never precede its documents.
                if agents_action is ContractAction.CREATE:
                    _create_managed_file(root_fd, target, agents_path, agents_section)
                    updated.append(str(agents_path))

                if claude:
                    adapter = existing_content.get(claude_path)
                    if adapter is None:
                        _create_managed_file(root_fd, target, claude_path, "@AGENTS.md\n")
                        created.append(str(claude_path))
                    else:
                        count = claude_imports(adapter.content)
                        if count == 0 and claude_imports(adapter.content + "\n\n@AGENTS.md\n") == 1:
                            _replace_existing_agents(root_fd, target, claude_path,
                                                     adapter.identity, "@AGENTS.md\n")
                            updated.append(str(claude_path))
                        else:
                            skipped.append(str(claude_path))
                            parent = _open_managed_parent(root_fd, target, claude_path)
                            try:
                                _verify_owned_entry(parent, claude_path.name, adapter.identity, claude_path, 1)
                            finally:
                                os.close(parent)
                            if count != 1:
                                migration_review.append(str(claude_path))

            except BaseException as installation_error:
                if append_receipt is not None:
                    try:
                        _rollback_agents_append(
                            root_fd,
                            target,
                            agents_path,
                            append_receipt,
                        )
                    except BaseException as rollback_error:
                        raise OSError(
                            errno.EIO,
                            f"Failed to restore AGENTS after installation error: "
                            f"{rollback_error}",
                        ) from installation_error
                raise

            return {
                "created": created,
                "updated": updated,
                "skipped": skipped,
                "migration_review": migration_review,
            }
    finally:
        os.close(root_fd)


def main() -> None:
    parser = argparse.ArgumentParser(description="Install the v4 project contract in ssot/.")
    parser.add_argument("target", nargs="?", default=".", help="Target project root")
    parser.add_argument("--project-name", help="Project display name")
    parser.add_argument("--date", help="Date to use in generated ADR/journal files, YYYY-MM-DD")
    parser.add_argument(
        "--language",
        choices=sorted(SUPPORTED_LANGUAGES),
        default=DEFAULT_LANGUAGE,
        help="Language for generated documents, default: ko",
    )
    parser.add_argument("--claude", action="store_true", help="Connect Claude Code via @AGENTS.md")
    args = parser.parse_args()

    result = _install(args.target, args.project_name, args.date, args.language, claude=args.claude)
    if any(Path(name) == Path(args.target).resolve() / "docs/README.md" for name in result["migration_review"]):
        print("Existing docs/ contract preserved. Preview v3 moves with review_ssot.py migration TARGET.", file=sys.stderr)
    for key in ("created", "updated", "skipped", "migration_review"):
        print(f"{key}:")
        for path in result[key]:
            print(f"  - {path}")


if __name__ == "__main__":
    main()
