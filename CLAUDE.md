@README.md

## 지켜야 할 것

- AI는 회사 GCP의 Vertex AI만 쓴다. OpenAI, Gemini Developer API 같은 외부 LLM API를 제안하거나 추가하지 않는다. 인증은 ADC이고 API 키는 없다.
- 테스트는 mock 모드로만 돈다. `tests/conftest.py`가 app을 가져오기 전에 환경 변수로 mock·임시 폴더를 강제한다. 테스트에서 실제 모델을 부르지 않는다.
- `.env`와 `data/`는 읽거나 커밋하지 않는다. `.env`에는 회사 GCP 프로젝트 ID가 들어 있다.
- API 요청·응답 모양을 바꾸면 `openapi.json`을 다시 만들어 같은 변경에 넣는다.

## 설계 원칙

- 생성은 AI, 조립은 코드. 최종 HTML은 Jinja2 템플릿(`app/templates/crm.html.j2`)으로 만든다. 모델에게 HTML을 쓰게 하지 않는다.
- 3안은 안마다 방향(angle)을 달리해 3번 병렬로 부른다. 한 호출에 여러 안을 쓰게 하지 않는다.
- 자가 점검 대신 코드 검사. 글자 수, 헤드카피 유형, 레이아웃 연속, 스펙 근거 대조는 `steps/*.py`, `core/domain.py`가 하고 카드에 경고로 보인다.
- 넘친 것만 다시 줄인다. 헤드 20자·바디 110자를 넘긴 안만 줄이기 호출을 하고, 수치·조건이 빠지면 버린다.
- 앞 단계를 고쳐도 뒤 단계 결과는 남기고 영향받은 Pod에만 `stale`을 붙인다. 다시 생성할 때만 초기화한다 (`runs/transitions.py`).
- 이미지에 글자를 넣지 않는다. 제품 모양은 공식 제품 사진을 참조 이미지로 함께 보내 고정한다.
- 폭주는 서버가 막는다: 실행당 작업 1개(409), 분당 생성 상한(429), 하루 이미지 상한 (`core/guard.py`).
- 생성·수정은 백그라운드 작업이다 (`runs/jobs.py`). Cloudflare 100초 제한 때문에 요청 안에서 오래 돌리지 않는다.
- 텍스트 모델 호출은 `app/llm.py`의 `LLMClient` 하나를 거친다. 시간 제한·재시도·동시 요청 수·mock이 여기 있다.

## AI 코드 경계

`app/prompts/`, `app/steps/`, `app/providers/`, `app/llm.py`, `eval/`은 나중에 CRM-Studio-ai로 옮긴다. 이 코드에서 `app.core.state`, `app.core.db`, `app.api` 의존을 새로 늘리지 않는다.

## 검사

파일을 고치면 `.claude/hooks/lint.py`가 그 파일에 `ruff check --fix`를 돌리고, 고치지 못한 오류는 바로 돌려준다. 변경을 마치기 전에 README의 검사 명령 네 개를 돌린다. pyright는 CI에서 `continue-on-error`라 기존 오류는 남아 있지만, 새 오류는 만들지 않는다.

## 작업 규칙

- 작업은 GitHub 이슈로 나눈다 (`.github/ISSUE_TEMPLATE/task.md`).
- 브랜치는 `type/#이슈번호` (예: `feat/#12`, `fix/#7`).
- 커밋 메시지는 `type: 한국어로 한 일` (예: `fix: 로그인 시도 제한 추가`). type은 `feat` `fix` `refactor` `perf` `docs` `test` `chore` `ci`.
- PR 본문은 `.github/pull_request_template.md`를 따르고 `close #이슈번호`를 적는다.
- 커밋할 때 `.githooks/pre-commit`(gitleaks)이 돈다. `--no-verify`로 건너뛰지 않는다. 걸리면 그 값을 지우고 다시 커밋한다.
- 코드에 주석을 남기지 않는다. 이름과 구조로 뜻이 드러나게 쓴다.
