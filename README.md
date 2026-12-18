# Project SSOT

Codex와 Claude Code가 같은 프로젝트 기록을 읽고 갱신하도록 돕는 스킬입니다. **Contract v4**는 프로젝트 문서 규칙의 버전입니다. 현재 상태를 `ssot/project-state.md` 한 곳에 기록하고 공식 문서를 일반 자료와 분리합니다.

## 스킬 설치

저장소를 한 번 복제한 뒤 사용하는 도구의 명령만 실행하세요. 두 도구가 같은 패키지를 참조할 수 있습니다. 아래 예시는 macOS와 Linux용입니다.

```bash
git clone https://github.com/AndyPandi/skill-project-ssot.git
cd skill-project-ssot
```

**Codex**

```bash
mkdir -p ~/.agents/skills
ln -s "$PWD/project-ssot" ~/.agents/skills/project-ssot
```

**Claude Code**

```bash
mkdir -p ~/.claude/skills
ln -s "$PWD/project-ssot" ~/.claude/skills/project-ssot
```

이미 설치했다면 같은 경로에 중복 복사하지 마세요. 링크 방식은 복제한 저장소에서 `git pull --ff-only`로 갱신합니다. 복사 방식은 기존 사용자 변경을 먼저 보존하고 패키지 폴더만 교체하세요. 새 세션에서 스킬을 확인합니다.

## 내 프로젝트에서 사용하기

대상 프로젝트를 열고 사용하는 도구에 맞게 요청하세요.

```text
$project-ssot 이 프로젝트에 SSOT를 적용해줘.
/project-ssot 이 프로젝트에 SSOT를 적용하고 Claude Code를 연결해줘.
```

Codex와 Claude Code는 루트 `AGENTS.md`를 공유합니다. Claude 연결을 요청하면 `CLAUDE.md`의 기존 지침을 보존하면서 `@AGENTS.md`를 한 번만 추가합니다. Claude 연결이 필요 없으면 기본 설치를 사용하세요.

호환되는 Python 3와 POSIX 환경에서는 복제한 저장소에서 직접 실행할 수도 있습니다. 기본 언어는 한국어입니다. 영어는 `--language en`, Claude 연결은 `--claude`를 추가합니다.

```bash
python3 project-ssot/scripts/init_ssot_docs.py /path/to/project --claude
python3 project-ssot/scripts/review_ssot.py health /path/to/project
```

같은 옵션으로 재실행하면 기존 문서를 보존하고 빠진 문서를 준비합니다. `migration_review`에 나온 파일은 직접 확인하세요. Windows에서는 WSL을 사용하거나, Python을 실행할 수 없는 경우 스킬의 [직접 설치 절차](project-ssot/references/pythonless-install.md)를 따르세요. 잠금·권한·파일 안전성 오류는 먼저 원인을 해결하세요.

## v3에서 전환하기

스킬이 작업 중 기존 v3 규칙을 확인하면 요청한 작업을 마치면서 v4 전환을 제안합니다. 같은 대화에서는 프로젝트마다 한 번만 묻습니다. 거절하거나 답하지 않으면 기존 `docs/` 규칙을 유지합니다. 안내 여부를 파일에 저장하지 않아 새 대화에서는 다시 물을 수 있습니다.

스킬 업데이트와 프로젝트 문서 전환은 별개입니다. 기존 `docs/` 계약을 발견하면 설치기는 새 상태 문서를 만들지 않습니다. 아래 명령은 이동 후보와 유지할 항목만 표시합니다.

```bash
python3 project-ssot/scripts/review_ssot.py migration /path/to/project --json
```

복구할 수 있는 커밋이나 백업을 확보하고 스킬에 “기존 v3를 v4로 전환해줘. 일반 문서와 프로젝트 고유 규칙은 보존해줘”라고 요청하세요. 에이전트가 내용을 검토해 공식 문서만 옮기고 링크와 공통 지침을 갱신합니다. 대상이 이미 있거나 분류가 모호하면 수동 검토가 필요합니다. `docs/` 전체를 이동하지 마세요.

## 문서 경계

| 위치 | 내용 |
| --- | --- |
| `ssot/README.md` | 문서 관리 규칙 |
| `ssot/project-state.md` | 현재 기능, 우선순위, 제약과 기술 부채 |
| `ssot/architecture/system-overview.md` | 시스템 개요와 연결된 세부 문서의 시작점 |
| `ssot/decisions/ADR-XXX-*.md` | 중요한 결정과 이유 |
| `ssot/journal/YYYY-MM.md` | 완료 이력 |
| `ssot/ideas/YYYY-MM-*.md` | 미채택 아이디어 |

일반 문서와 작업 계획은 `docs/`에, 별도 보고서와 로그는 필요할 때 `artifacts/` 등에 보관합니다. 스킬은 예상 밖 항목을 경고합니다. 다른 프로그램의 쓰기를 차단하거나 파일을 자동으로 삭제하지 않습니다.

## 읽기 전용 검토

`review_ssot.py`의 첫 번째 인수를 바꿔 사용할 수 있습니다.

- `health`로 계약, 문서 경계, 개요의 상대 링크, 근거, 문서 크기와 반복 항목을 검사합니다.
- `drift`로 Git 변경과 검증일을 대조합니다. 같은 날의 변경 순서나 의미상 불일치는 직접 확인해야 합니다.
- `briefing`으로 현재 우선순위, 최근 기록과 미커밋 변경을 구분해 확인합니다.

`--json`으로 결과를 받을 수 있습니다. `pass`와 `review`는 종료 코드 0, 검사 실패는 1입니다. 근거 표식은 선택 사항입니다. 프로젝트가 엄격한 근거 검사를 채택한 경우에만 `--require`를 사용하세요. [스킬 지침](project-ssot/SKILL.md)에 검증 방법이 있습니다.
