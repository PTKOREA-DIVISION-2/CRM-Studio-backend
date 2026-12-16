import logging

from fastapi import APIRouter, HTTPException

from app.ai import AIError, ai
from app.api.auth import CurrentUser
from app.core import guard
from app.core.contracts import ProfileRequest, ProfileResult
from app.core.profile import FOLD_PROFILE, ProductProfile

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/profiles", tags=["profiles"])


@router.get("/default", response_model=ProductProfile)
def default_profile(user: CurrentUser) -> ProductProfile:
    """템플릿 없이 시작할 때 쓰는 기본 프로필 (Galaxy Z Fold)."""
    return FOLD_PROFILE


@router.post("/generate", response_model=ProfileResult)
async def generate_profile(body: ProfileRequest, user: CurrentUser) -> ProfileResult:
    """제품 정보와 올린 사진으로 제품 프로필(프롬프트의 제품별 블록)을 AI가 만든다.
    사진마다 자리를 정해 돌려주고, 사진이 부족하거나 흐리면 warnings로 알린다."""
    guard.check_generate_rate(user.id)
    try:
        return ProfileResult.model_validate(await ai.generate_profile(body.model_dump(mode="json")))
    except AIError as e:
        if e.status == 400:
            raise HTTPException(400, e.detail) from e
        logger.warning("제품 프로필 생성 실패: %s", e.detail)
        raise HTTPException(502, f"AI가 제품 규칙을 만들지 못했습니다. 잠시 뒤 다시 시도해 주세요.\n{e.detail}") from e
