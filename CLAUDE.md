@README.md

## 지켜야 할 것

- 이 레포는 모델을 직접 부르지 않는다. LLM·이미지 SDK(langchain, google-genai 등)를 의존성에 넣지 않는다. AI는 회사 GCP의 Vertex AI만 쓰고, 그 설정은 AI 서버에 있다.
- 테스트는 AI 서버 코드를 mock 모드로 같은 프로세스에 띄워 돈다. `tests/conftest.py`가 app을 가져오기 전에 환경 변수로 mock·임시 폴더를 강제한다. 테스트에서 실제 모델을 부르지 않는다.
- `.env`와 `data/`는 읽거나 커밋하지 않는다.
- API 요청·응답 모양을 바꾸면 `openapi.json`을 다시 만들어 같은 변경에 넣는다.

## 설계 원칙

- 생성은 AI, 조립은 코드. 최종 HTML은 Jinja2 템플릿(`app/templates/crm.html.j2`)으로 만든다. 모델에게 HTML을 쓰게 하지 않는다.
- 안 만들기·규칙 검사·경고는 AI 서버가 한다. 사람이 고친 안도 백엔드가 판단하지 않고 AI 서버 `/steps/{step}/options`로 검사받는다.
- 앞 단계를 고쳐도 뒤 단계 결과는 남기고 영향받은 Pod에만 `stale`을 붙인다. 다시 생성할 때만 초기화한다 (`runs/transitions.py`).
- 폭주는 서버가 막는다: 실행당 작업 1개(409), 분당 생성 상한(429), 하루 이미지 상한 (`core/guard.py`).
- 생성·수정은 백그라운드 작업이다 (`runs/jobs.py`). Cloudflare 100초 제한 때문에 요청 안에서 오래 돌리지 않는다.
- AI 서버 호출은 `app/ai.py`의 `AIClient` 하나를 거친다. 연결 실패는 사람이 읽을 메시지로 바꾼다.

## AI 서버 경계

- AI 서버는 API(`app/ai.py`)로만 부른다. `crm_ai`는 테스트에서만 가져온다 (`tests/`).
- `core/contracts.py`, `state.py`, `profile.py`, `domain.py`, `seed.py`, `feedback.py`의 모델·상수는 AI 서버와 같아야 한다. 바꾸면 AI 레포에도 같은 변경을 넣고, `tests/test_contracts.py`로 확인한다.
- 두 서버는 같은 `data/` 폴더를 본다. 실행 폴더 구조(`runs/{id}/images`, `uploads/`, `usage.json`)를 바꾸면 AI 서버도 같이 바꾼다.

## 검사

파일을 고치면 `.claude/hooks/lint.py`가 그 파일에 `ruff check --fix`를 돌리고, 고치지 못한 오류는 바로 돌려준다. 변경을 마치기 전에 README의 검사 명령 네 개를 돌린다. pyright는 CI에서 `continue-on-error`라 기존 오류는 남아 있지만, 새 오류는 만들지 않는다.

## 작업 규칙

- 작업은 GitHub 이슈로 나눈다 (`.github/ISSUE_TEMPLATE/task.md`).
- 브랜치는 `type/#이슈번호` (예: `feat/#12`, `fix/#7`).
- 커밋 메시지는 `type: 한국어로 한 일` (예: `fix: 로그인 시도 제한 추가`). type은 `feat` `fix` `refactor` `perf` `docs` `test` `chore` `ci`.
- PR 본문은 `.github/pull_request_template.md`를 따르고 `close #이슈번호`를 적는다.
- 커밋할 때 `.githooks/pre-commit`(gitleaks)이 돈다. `--no-verify`로 건너뛰지 않는다. 걸리면 그 값을 지우고 다시 커밋한다.
- 코드에 주석을 남기지 않는다. 이름과 구조로 뜻이 드러나게 쓴다.
