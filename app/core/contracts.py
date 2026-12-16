from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.core.domain import MAX_PODS, NO_SAFE_ZONE, Layout, Ratio
from app.core.profile import LEGACY_STATES, ProductProfile

HEADLINE_MAX = 20
BODY_MAX = 110
SCREEN_HIDDEN = "보이지 않음 (화면이 카메라를 향하지 않음)"
MAX_PROFILE_IMAGES = 10


class PodPlanItem(BaseModel):
    pod: str = Field(description="[입력 데이터]의 Pod 이름 그대로")
    layout: Layout
    reason: str = Field(description="이 순위에 둔 근거. 타겟 정의에 있는 표현만 사용")


class PodOption(BaseModel):
    target_summary: str = Field(description="타겟 요약 (한두 문장)")
    items: list[PodPlanItem] = Field(description="노출 순서대로 모든 Pod. 한 번씩")
    rationale: str = Field(description="이 순서와 레이아웃 조합을 고른 기획 의도")


class FactCheck(BaseModel):
    expression: str = Field(description="카피 내 표현")
    source: str = Field(description="입력 데이터 원문 구절")


class PodCopy(BaseModel):
    pod: str = Field(description="확정된 Pod 이름 그대로")
    eyebrow: str = Field(description="Pod명 그대로")
    headline: str = Field(description=f"헤드카피. 공백 포함 {HEADLINE_MAX}자 이내, 1줄")
    headline_type: Literal["a", "b", "c", "d", "e"] = Field(description="헤드카피 구조 유형")
    body: str = Field(description=f"바디카피. 2~3문장, 공백 포함 합계 {BODY_MAX}자 이내")
    ending_order: str = Field(description="바디카피 어미 배열. 예: 죠→보세요→습니다")
    target_scene: str = Field(
        default="",
        description="바디카피에 넣은 타겟 페르소나의 사용 장면 구절을 글자 그대로 (예: '등굣길 버스 안에서'). 장소·상황만",
    )
    factcheck: list[FactCheck]


class CopyOption(BaseModel):
    pods: list[PodCopy] = Field(description="확정된 Pod 순서와 같은 순서로 모든 Pod")
    rationale: str = Field(description="카피 소구 기획 의도")


class ImageBrief(BaseModel):
    """원본 P1의 '이미지 Input Data' 블록."""

    concept: str = Field(description="이미지 콘셉트를 한국어 한 줄로")
    image_type: Literal["Base", "Hand-held", "인물 포함", "배경 연출"]
    color: str = Field(description="입력 컬러 라인업 중 1개")
    state: str = Field(description="[제품 상태] 중 하나의 key 그대로")
    orientation: Literal["portrait", "landscape"] = Field(
        default="portrait",
        description="제품을 세로로 두면 portrait, 가로로 두면 landscape. 상태에 방향이 정해져 있으면 그 방향",
    )
    scene: str = Field(description="타겟 페르소나의 일상 속 장소, 시간대")
    props: str = Field(description="소품 2~3개")
    screen_content: str = Field(description=f"화면 콘텐츠. 글자 없는 추상적 UI 설명. 뒷면이면 '{SCREEN_HIDDEN}'")
    person_hand: str = Field(description="인물/손 묘사 또는 '없음'")
    face: Literal["visible", "hidden", "no person"] = Field(
        description="인물 얼굴이 보이면 visible, 손·팔이나 뒷모습만이면 hidden, 사람이 없으면 no person"
    )
    composition: str = Field(description="앵글, 촬영 거리, 화면 속 기기 위치, 제품 점유율 %")
    ratio: Ratio
    safe_zone: str = Field(description=f"L3만 장면 안의 조용한 영역으로 지정, 나머지는 '{NO_SAFE_ZONE}'")

    @model_validator(mode="before")
    @classmethod
    def _legacy_state(cls, data: Any) -> Any:
        if isinstance(data, dict) and data.get("state") in LEGACY_STATES:
            data = {**data, "state": LEGACY_STATES[data["state"]]}
        return data


class ImageOption(BaseModel):
    brief: ImageBrief
    prompt: str = Field(description="이미지 모델에 넣을 최종 프롬프트 (P2 + 이미지 Input Data)")
    image_url: str
    face_visible: bool | None = None
    product_mismatch: str | None = None


class ImageCandidate(BaseModel):
    url: str
    width: int
    height: int


class PagePod(BaseModel):
    name: str = Field(description="Pod 이름. [지금 Pod]가 있으면 그 이름 그대로")
    key: str = Field(description="영문 소문자·숫자·_ 이름 (예: design, camera)")
    spec: str = Field(description="이 Pod의 스펙(Fact). 페이지 원문에 있는 사실만, 수치·공식 표기는 원문 그대로")


class PageImportRequest(BaseModel):
    url: str = Field(min_length=1, max_length=500)
    pods: list[str] = Field(default=[], max_length=MAX_PODS, description="입력 화면의 지금 Pod 이름 (스펙을 이 Pod별로 나눈다)")


class PageImportResult(BaseModel):
    base_url: str
    product_name: str
    colors: str
    pods: list[PagePod]
    images: list[ImageCandidate]
    warnings: list[str]


class ProfilePod(BaseModel):
    name: str
    spec: str = ""


class ProfileRequest(BaseModel):
    product_name: str = Field(min_length=1)
    colors: str = ""
    pods: list[ProfilePod] = []
    images: list[str] = Field(min_length=1, max_length=MAX_PROFILE_IMAGES, description="올린 사진 파일 이름")


class ProfileResult(BaseModel):
    """입력 화면에 바로 채울 수 있는 모양."""

    profile: ProductProfile
    product_images: dict[str, str]
    extra_product_images: list[str]
    pod_visuals: dict[str, str]
    warnings: list[str]


class ProfileChange(BaseModel):
    field: str = Field(description="바꾼 항목. 예: copy_guide, states.closed_back.rules")
    summary: str = Field(description="무엇을 왜 바꿨는지 한국어 한 줄")


class Unaddressed(BaseModel):
    id: int
    reason: str = Field(description="프로필로 고칠 수 없는 이유 (한국어)")


class ProposalDraft(BaseModel):
    profile: ProductProfile
    changes: list[ProfileChange]
    addressed_feedback: list[int]
    unaddressed: list[Unaddressed] = []
