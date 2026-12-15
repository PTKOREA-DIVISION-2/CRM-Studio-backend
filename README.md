# CRM-Studio-backend

삼성 제품 CRM 시안을 AI가 단계마다 3개 안으로 만들고, 사람이 골라 다음 단계로 넘기는 도구의 백엔드다.

```
입력 → ① Pod 순서·레이아웃 3안 → ② 카피 3안 → ③ Pod별 이미지 3안 → ④ HTML 조립·ZIP
          사람이 고름              사람이 고름     Pod마다 고름        최종 화면에서 편집
```

화면은 [CRM-Studio-frontend](https://github.com/PTKOREA-DIVISION-2/CRM-Studio-frontend), AI 코드를 옮겨 갈 곳은 [CRM-Studio-ai](https://github.com/PTKOREA-DIVISION-2/CRM-Studio-ai)다.

## 스택

FastAPI · uv · LangChain · Jinja2 · SQLite. AI는 회사 GCP의 Vertex AI Gemini만 쓴다 (텍스트 `gemini-3.5-flash`, 이미지 `gemini-3.1-flash-image`). 외부 LLM API는 회사 정책상 쓸 수 없다.

## 실행

준비물: uv 0.5 이상 (Python 3.11 이상은 uv가 받는다).

```bash
cp .env.example .env                        # 처음 한 번. LLM_PROVIDER=mock, IMAGE_PROVIDER=placeholder
uv run python scripts/add_user.py <아이디>   # 로그인 계정. 비밀번호는 실행 뒤 묻고 10자 이상
uv run uvicorn app.main:app --reload        # http://localhost:8000/docs
curl http://localhost:8000/api/health
```

mock 모드는 모델 없이 고정 예시 안과 자리표시 이미지로 ①~④ 흐름 전체를 돌린다.

### 실제 생성 (Vertex AI)

```bash
gcloud auth application-default login   # Vertex AI 권한이 있는 회사 계정
```

`.env`를 아래처럼 바꾸고 서버를 다시 켠다 (`--reload`는 `.env` 변경을 감지하지 않는다).

```env
LLM_PROVIDER=vertex
IMAGE_PROVIDER=vertex
GOOGLE_CLOUD_PROJECT=<회사 GCP 프로젝트 ID>
```

텍스트만 실제로 보려면 `IMAGE_PROVIDER=placeholder`로 둔다.

## 커밋 전 비밀값 검사

레포가 public이라 비밀값은 올라가기 전에 막는다. 처음 한 번 설치하면 커밋할 때마다 gitleaks가 스테이징된 내용을 검사한다.

```bash
brew install gitleaks
git config core.hooksPath .githooks
```

## 설정 (`.env`)

| 이름 | 기본값 | 설명 |
|---|---|---|
| `LLM_PROVIDER` | `mock` | `mock` / `vertex` / `openai`(Ollama·vLLM 같은 OpenAI 호환 서버) |
| `IMAGE_PROVIDER` | `placeholder` | `placeholder` / `pool`(`assets/image_pool`) / `vertex` |
| `GOOGLE_CLOUD_PROJECT` | | vertex일 때 필수 |
| `GOOGLE_CLOUD_LOCATION` | `global` | |
| `VERTEX_TEXT_MODEL` | `gemini-3.5-flash` | |
| `VERTEX_THINKING_LEVEL` | `low` | `low`/`medium`/`high`. 높일수록 느리다 |
| `VERTEX_IMAGE_MODEL` | `gemini-3.1-flash-image` | |
| `VERTEX_IMAGE_FALLBACK_MODEL` | `gemini-2.5-flash-image` | 위 모델이 계속 429면 대신 쓴다. 비우면 대체하지 않는다 |
| `IMAGE_FALLBACK_MINUTES` | `10` | 대체 모델로 넘어간 뒤 위 모델을 건너뛰는 시간 |
| `IMAGE_CONCURRENCY` | `1` | 동시 이미지 요청 수 |
| `NUM_OPTIONS` | `3` | 단계마다 만드는 안 개수 |
| `GENERATE_LIMIT_PER_MINUTE` | `10` | 1분당 생성 요청 상한 |
| `IMAGE_DAILY_LIMIT` | `100` | 하루 Vertex 이미지 호출 상한 (재시도 포함) |
| `UPLOAD_MAX_MB` | `10` | 올리는 제품 사진 한 장의 최대 크기 |
| `APP_ENV` | `dev` | `prod`면 `/docs`·`/openapi.json`을 닫고 쿠키에 `Secure`를 붙인다 |
| `LLM_BASE_URL`, `LLM_MODEL` | `http://localhost:11434/v1`, `qwen3:8b` | `LLM_PROVIDER=openai`일 때만 |

## 폴더

```
app/
  main.py config.py llm.py   앱, 설정, LLMClient(텍스트 AI 호출을 한곳에서)
  api/        auth · runs · templates · feedback · profiles · product_pages · product_images · files
  runs/       transitions(전이 규칙) · jobs(JobManager) · generation · selection · page · template
  core/       domain · state(RunState) · store · db · guard · render · prompts · errors · auth · templates · feedback · profile · image_check · seed · uploads
  steps/      base(3안 병렬 + 검사) · pod · copy · image · product_page · profile · improve
  providers/  이미지: placeholder / pool / vertex
  prompts/    단계별 프롬프트, original/(원본 P1·P2·P3)
  templates/  crm.html.j2
assets/       product/(공식 제품 사진) · image_pool/ · fonts/
scripts/      add_user · import_runs · save_pool · export_openapi
eval/         골든 입력·지표·LLM 심사·비교 (eval/README.md)
tests/        pytest
data/         app.db · runs/ · uploads/ (git 제외)
openapi.json  프론트가 받아 쓰는 API 스키마
```

## 프롬프트

| 파일 | 단계 |
|---|---|
| `app/prompts/pod.md` | ① Pod 순서·레이아웃 |
| `app/prompts/copy.md`, `copy_*.md` | ② 카피, 과장 보정·줄이기·수정 요청 |
| `app/prompts/image_brief.md` | ③ Pod별 이미지 연출안 |
| `app/prompts/image_model.md` | ③ 이미지 모델 프롬프트 (P2) |
| `app/prompts/product_page.md` | 삼성닷컴 페이지 → 입력 데이터 |
| `app/prompts/profile.md`, `improve.md` | 제품 규칙 만들기, 피드백 개선안 |
| `app/templates/crm.html.j2` | ④ HTML 조립 (LLM 사용 안 함) |

`## system` / `## human` 아래가 각각 시스템·사용자 메시지, `{input_data}` 같은 중괄호는 변수다. 중괄호 글자는 `{{ }}`로 쓴다.
`.md` 프롬프트는 처음 읽은 뒤 메모리에 두므로 고친 뒤 서버를 다시 켠다. `image_model.md`와 HTML 템플릿은 매번 다시 읽는다.

## API 계약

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

설계 원칙, 흐름도, 데이터 형식, 배포·운영은 아직 이전 레포에 있다: [harinsd404/ptk-crm-studio/docs](https://github.com/harinsd404/ptk-crm-studio/tree/main/docs).
