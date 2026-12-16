# CRM-Studio-backend

삼성 제품 CRM 시안을 AI가 단계마다 3개 안으로 만들고, 사람이 골라 다음 단계로 넘기는 도구의 백엔드다.

```
입력 → ① Pod 순서·레이아웃 3안 → ② 카피 3안 → ③ Pod별 이미지 3안 → ④ HTML 조립·ZIP
          사람이 고름              사람이 고름     Pod마다 고름        최종 화면에서 편집
```

화면은 [CRM-Studio-frontend](https://github.com/PTKOREA-DIVISION-2/CRM-Studio-frontend), AI 생성은 [CRM-Studio-ai](https://github.com/PTKOREA-DIVISION-2/CRM-Studio-ai) 서버가 맡는다.

## 스택

FastAPI · uv · Jinja2 · SQLite. 로그인, 실행 상태, 작업 잠금, 전이 규칙, HTML 조립, 파일 서빙을 맡는다.
생성·수정·규칙 검사는 AI 서버를 HTTP로 부른다 (`app/ai.py`). 모델 설정(Vertex AI 등)은 AI 서버에 있다.

```
브라우저 → Next.js(프론트) → 백엔드 :8000 → AI 서버 :8100 → Vertex AI
                                  └──── data/ (같은 폴더를 두 서버가 본다)
```

## 실행

준비물: uv 0.5 이상 (Python 3.11 이상은 uv가 받는다). **AI 서버를 먼저 켠다** (CRM-Studio-ai README). 두 레포를 같은 폴더 아래에 클론하면 AI 서버가 이 레포의 `data/`를 따로 설정 없이 쓴다.

```bash
cp .env.example .env                        # 처음 한 번
uv run python scripts/add_user.py <아이디>   # 로그인 계정. 비밀번호는 실행 뒤 묻고 10자 이상
uv run uvicorn app.main:app --reload        # http://localhost:8000/docs
curl http://localhost:8000/api/health       # "ai": "ok"면 AI 서버와 연결됨
```

AI 서버가 mock 모드면 모델 없이 고정 예시 안과 자리표시 이미지로 ①~④ 흐름 전체를 돌린다. 실제 생성으로 바꾸는 것은 AI 서버의 `.env`에서 한다.

## 커밋 전 비밀값 검사

레포가 public이라 비밀값은 올라가기 전에 막는다. 처음 한 번 설치하면 커밋할 때마다 gitleaks가 스테이징된 내용을 검사한다.

```bash
brew install gitleaks
git config core.hooksPath .githooks
```

## 설정 (`.env`)

| 이름 | 기본값 | 설명 |
|---|---|---|
| `AI_URL` | `http://127.0.0.1:8100` | AI 서버 주소 |
| `AI_TIMEOUT` | `600` | AI 서버 응답을 기다리는 시간(초). 이미지는 한 장이 끝날 때마다 소식이 와서 그 사이 간격에 적용된다 |
| `NUM_OPTIONS` | `3` | 단계마다 만드는 안 개수. AI 서버와 같게 둔다 (이미지 한도 계산·진행 표시에 쓴다) |
| `GENERATE_LIMIT_PER_MINUTE` | `10` | 1분당 생성 요청 상한 |
| `IMAGE_DAILY_LIMIT` | `100` | 하루 Vertex 이미지 호출 상한 (재시도 포함). AI 서버가 `data/usage.json`에 센 값을 생성 전에 확인한다 |
| `UPLOAD_MAX_MB` | `10` | 올리는 제품 사진 한 장의 최대 크기 |
| `APP_ENV` | `dev` | `prod`면 `/docs`·`/openapi.json`을 닫고 쿠키에 `Secure`를 붙인다 |

## 폴더

```
app/
  main.py config.py ai.py   앱, 설정, AIClient(AI 서버 호출을 한곳에서)
  api/        auth · runs · templates · feedback · profiles · product_pages · product_images · files
  runs/       transitions(전이 규칙) · jobs(JobManager) · generation · selection · page · template · steps
  core/       state(RunState) · store · db · guard · render · errors · auth · templates · feedback · image_check · uploads · page_fetch
              contracts · profile · domain · seed  (AI 서버와 같은 계약 모델)
  templates/  crm.html.j2
assets/       product/(공식 제품 사진) · fonts/
scripts/      add_user · import_runs · export_openapi
tests/        pytest
data/         app.db · runs/ · uploads/ · usage.json (git 제외, AI 서버와 함께 씀)
openapi.json  프론트가 받아 쓰는 API 스키마
```

④ HTML 템플릿은 `app/templates/crm.html.j2`다 (LLM을 쓰지 않는다). 프롬프트는 AI 서버 레포에 있다.

## AI 서버와의 계약

- `app/ai.py`가 AI 서버의 API를 부른다. 이미지 생성은 NDJSON 스트림으로 한 장씩 받아 실행에 바로 붙인다.
- `app/core/contracts.py`, `state.py`, `profile.py`, `domain.py`, `seed.py`는 AI 서버에도 같은 내용으로 있다. `tests/test_contracts.py`가 두 쪽 스키마·상수가 같은지 확인한다.
- 테스트는 AI 서버 코드(`crm-ai`, dev 의존성)를 같은 프로세스에서 mock 모드로 띄워 연결한다. AI 레포가 바뀌면 `uv lock --upgrade-package crm-ai`로 맞추고 테스트를 돌린다.
- AI 서버가 꺼져 있으면 생성은 작업 오류로, 사람이 고친 안의 검사는 502로 "AI 서버에 연결하지 못했습니다"를 돌려준다.

## 프론트와의 API 계약

FastAPI의 OpenAPI 스키마가 원본이다. 프론트는 이 레포의 `openapi.json`으로 타입·요청 함수·Query 훅을 만든다.

1. API를 바꾸면 `uv run python scripts/export_openapi.py`로 `openapi.json`을 다시 만들어 같은 PR에 넣는다. CI가 `--check`로 확인한다.
2. main에 합쳐진 뒤 프론트 레포에서 `pnpm api:pull`로 받는다.

## 검사

```bash
uv run ruff check .
uv run pytest
uv run python scripts/export_openapi.py --check
uv run pyright
```

CI(`.github/workflows/ci.yml`)가 같은 순서로 돈다. pyright는 남은 타입 오류 때문에 아직 실패해도 막지 않는다.

## 문서

설계 원칙, 흐름도, 데이터 형식, 배포·운영은 아직 이전 레포에 있다: [harinsd404/ptk-crm-studio/docs](https://github.com/harinsd404/ptk-crm-studio/tree/main/docs). 배포는 AI 서버(8100)가 추가된 구성으로 아직 바뀌지 않았다.
