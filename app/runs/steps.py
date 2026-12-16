from app.core.errors import BadRequest
from app.core.state import MAIN_SLOT, RunState


def step_slots(run: RunState, step: str) -> list[str]:
    if step == "image":
        return [item["pod"] for item in run.selected("pod")["items"]]
    return [MAIN_SLOT]


def check_revisable(step: str) -> None:
    if step not in ("copy", "image"):
        raise BadRequest("수정 요청은 카피와 이미지 단계에서만 할 수 있습니다.")
