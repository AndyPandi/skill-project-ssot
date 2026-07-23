# Project SSOT Skill

`project-ssot`은 프로젝트의 문서 체계와 `AGENTS.md` 규칙을 설정하고 유지하는 Codex Skill입니다.

이 스킬은 프로젝트 문서를 다음 원칙으로 정리합니다.

- `AGENTS.md`: Codex와 AI 에이전트가 따를 작업 규칙과 SSOT 문서 탐색·업데이트 라우팅
- `docs/README.md`: 문서 체계의 헌법
- `docs/project-state.md`: 현재 프로젝트 상태의 유일한 Single Source of Truth
- `docs/architecture/*`: 현재 시스템 구조와 동작 방식
- `docs/decisions/ADR-XXX-*.md`: 중요한 의사결정과 이유
- `docs/journal/YYYY-MM.md`: 완료된 작업 이력
- `docs/ideas/YYYY-MM-*.md`: 공식 현재 상태가 아닌 후보 아이디어와 브레인스토밍 메모

스킬이 문서 체계를 설치한 뒤에는 생성된 `AGENTS.md`가 Codex에게 SSOT 규칙을 계속 지키도록 안내합니다.

## 핵심 원칙

- 현재 상태, 기능, 우선순위, 제약, 기술 부채는 `docs/project-state.md`에만 둡니다.
- 시스템 구조와 동작은 `docs/architecture/*`에 둡니다.
- 중요한 결정과 이유는 `docs/decisions/*`의 ADR로 남깁니다.
- 완료된 작업은 `docs/journal/*`에 기록합니다.
- 채택 전 아이디어는 `docs/ideas/*`에 분리합니다.
- `AGENTS.md`는 상세 프로젝트 지식의 복사본이 아니라 가벼운 작업 규칙과 문서 라우터로 유지합니다.

## AI 문서 라우팅

질문이나 작업 의도에 따라 AI는 다음 진입점을 사용합니다.

- 현재 상태 → `docs/project-state.md`
- 아키텍처 → `docs/architecture/system-overview.md`
- 결정 이유 → `docs/decisions/`
- 완료된 이력 → `docs/journal/`
- 미채택 아이디어 → `docs/ideas/`
- 문서 역할과 유지보수 규칙 → `docs/README.md`

아키텍처 세부 문서는 `docs/architecture/system-overview.md`에서 연결하며, AI는 현재 요청에 필요한 문서만 선택해서 읽습니다.

## 현재 상태 근거 표시

중요한 현재 기능, 제약, 기술 부채에는 코드·테스트 파일이나 배포 확인 번호를 연결하는 선택형 근거 표시를 추가할 수 있습니다.

```md
- 결제 API를 운영 환경에서 제공합니다.
  <!-- project-ssot:evidence {"claim_id":"payment-api","verified_on":"2026-07-20","sources":[{"kind":"repository","path":"src/payments/api.py"},{"kind":"external","reference":"deploy-2026-07-20"}]} -->
```

근거 검사기는 문서 속 명령이나 내용을 실행하지 않습니다. 표시 형식, 중복 JSON 키와 근거, 날짜, 저장소 경로의 존재·안전성, 흔한 비밀정보 형태를 확인합니다.

```bash
python3 project-ssot/scripts/check_ssot_evidence.py /path/to/target-project
```

기존 Contract v3 프로젝트에서는 근거 표시가 선택 사항입니다. 모든 현재 상태 주장에 근거를 요구하기로 한 프로젝트만 `--require`를 사용합니다.

## 저장소 구조

```text
.
├── README.md
└── project-ssot/
    ├── SKILL.md
    ├── agents/
    │   └── openai.yaml
    ├── assets/
    │   ├── *.template
    │   └── en/
    │       └── *.template
    ├── references/
    │   └── pythonless-install.md
    └── scripts/
        ├── check_ssot_evidence.py
        └── init_ssot_docs.py
```

## 생성되는 문서 구조

스킬 또는 installer를 대상 프로젝트에 적용하면 다음 구조가 생성됩니다.

```text
target-project/
├── AGENTS.md
└── docs/
    ├── README.md
    ├── project-state.md
    ├── ideas/
    │   └── YYYY-MM-brainstorming.md
    ├── architecture/
    │   └── system-overview.md
    ├── decisions/
    │   └── ADR-001-documentation-single-source-of-truth.md
    └── journal/
        └── YYYY-MM.md
```

## 안전 동작

installer는 기존 프로젝트에 적용해도 위험하지 않도록 보수적으로 동작합니다.

- 기존 문서는 보존하고 누락된 문서와 디렉터리만 생성합니다.
- 표식과 표준 SSOT 제목이 없는 custom `AGENTS.md`는 원문을 보존한 뒤 독립 v3 블록을 한 번 추가할 수 있습니다.
- 유효한 v3 계약은 재실행해도 변경하지 않습니다.
- legacy, outdated, future, invalid, ambiguous 계약은 자동 업그레이드하거나 다운그레이드하지 않고 `migration_review`에 보고합니다.
- `$project-ssot`을 명시적으로 호출한 의미 마이그레이션은 기존 내용을 역할별 문서로 분류하고, 모호한 내용은 보존한 채 보고합니다.
- POSIX lock, no-follow 검사, create-only publication으로 동시 실행과 symlink·hard-link·부분 쓰기 위험을 방어합니다.
- 호환되는 Python을 실행할 수 없거나 installer가 변경 전에 정확한 `ENOTSUP`을 반환하면 Python 없는 직접 설치 절차를 사용할 수 있습니다.
- 다른 installer 오류가 발생한 뒤에는 Pythonless 경로로 안전 검사를 우회하지 않습니다.

기존 문서가 많은 프로젝트라면 installer만 직접 실행하기보다 Codex에서 `$project-ssot`을 명시적으로 호출해 의미 보존 병합을 요청하는 것을 권장합니다.

## Codex Skill로 설치하기

저장소를 clone한 뒤 `project-ssot` 폴더를 사용자 skill 경로에 복사하거나 symlink로 연결합니다.

복사 방식:

```bash
git clone https://github.com/AndyPandi/skill-project-ssot.git
mkdir -p ~/.agents/skills
cp -R skill-project-ssot/project-ssot ~/.agents/skills/project-ssot
```

symlink 방식:

```bash
git clone https://github.com/AndyPandi/skill-project-ssot.git
mkdir -p ~/.agents/skills
ln -s "$(pwd)/skill-project-ssot/project-ssot" ~/.agents/skills/project-ssot
```

Windows PowerShell 복사 방식:

```powershell
git clone https://github.com/AndyPandi/skill-project-ssot.git
New-Item -ItemType Directory -Force "$HOME\.agents\skills"
Copy-Item -Recurse skill-project-ssot\project-ssot "$HOME\.agents\skills\project-ssot"
```

Codex에서 스킬이 바로 보이지 않으면 Codex를 재시작합니다.

## Codex에서 사용하기

설치 후 새 프로젝트에서 명시적으로 호출합니다. 생성 문서는 기본적으로 한국어입니다.

```text
$project-ssot 이 프로젝트에 SSOT 문서 체계를 적용해줘.
```

기존 문서를 보존하면서 추가하려면:

```text
$project-ssot 기존 문서는 덮어쓰지 말고, 이 repo에 SSOT 문서 체계를 추가해줘.
```

영어 문서가 필요하면 요청에 명시합니다.

```text
$project-ssot Apply the SSOT documentation system to this repository in English.
```

## Python 없는 직접 설치

`$project-ssot`은 Python 3가 없어도 설치된 스킬의 한국어·영어 템플릿을 AI가 직접 읽어 동일한 7개 SSOT artifact를 구성할 수 있습니다. 호환되는 Python 3를 실행할 수 있을 때는 deterministic installer를 우선 사용합니다.

직접 설치 fallback은 호환되는 Python을 찾거나 실행할 수 없을 때, 또는 installer가 대상 변경 전에 정확한 secure-capability `ENOTSUP`을 반환할 때만 사용합니다. 자세한 절차는 `project-ssot/references/pythonless-install.md`에 있습니다.

installer가 lock, symlink, hard-link, 파일 형식, 인코딩, 권한, 쓰기 또는 검증 오류를 보고한 뒤에는 직접 설치로 우회하지 않습니다.

## installer 직접 실행하기

installer와 선택형 근거 검사기를 직접 실행하려면 호환되는 Python 3가 필요합니다. native installer는 POSIX 전용이며 Windows에서는 WSL을 사용합니다.

```bash
python3 project-ssot/scripts/init_ssot_docs.py /path/to/target-project
```

프로젝트 표시 이름을 지정하려면:

```bash
python3 project-ssot/scripts/init_ssot_docs.py /path/to/target-project --project-name "my-app"
```

날짜를 고정하려면:

```bash
python3 project-ssot/scripts/init_ssot_docs.py /path/to/target-project --date 2026-06-22
```

영어 문서를 생성하려면:

```bash
python3 project-ssot/scripts/init_ssot_docs.py /path/to/target-project --language en
```
