from typing import Any

from app.ai import AIError, ai
from app.core import store
from app.core.errors import BadGateway, BadRequest, Conflict, Unprocessable
from app.core.state import STEP_ORDER, Option, RunState
from app.runs.transitions import apply_change, snapshot


def edited_option(step: str, run: RunState, slot: str, angle: str, content: dict[str, Any]) -> Option:
    try:
        return ai.options(step, run, slot, [(angle, content, True)])[0]
    except AIError as e:
        if e.status == 422:
            raise Unprocessable(e.detail) from e
        raise BadGateway(f"수정한 안을 검사하지 못했습니다.\n{e.detail}") from e


def ensure_idle(run: RunState, message: str) -> None:
    if run.job is not None and run.job.error is None:
        raise Conflict(message)


def select(run_id: str, step: str, slot_name: str, index: int, edited: dict[str, Any] | None) -> RunState:
    def apply(run: RunState) -> None:
        job = run.job
        if job is not None and job.error is None and STEP_ORDER.index(step) < STEP_ORDER.index(job.step):
            raise Conflict("뒤 단계 생성·수정 작업이 도는 중에는 앞 단계 선택을 바꿀 수 없습니다. 작업이 끝난 뒤에 골라 주세요.")
        slot = run.steps[step].slots.get(slot_name)
        if slot is None:
            raise BadRequest(f"'{step}' 단계에 생성된 '{slot_name}' 슬롯이 없습니다.")
        if not 0 <= index < len(slot.options):
            raise BadRequest(f"선택할 수 있는 안은 0~{len(slot.options) - 1}번입니다.")
        before = snapshot(run)
        option = None if edited is None else edited_option(step, run, slot_name, slot.options[index].angle, edited)
        slot.choose(index, option)
        apply_change(run, step, before)

    return store.mutate_run(run_id, apply)


def undo(run_id: str) -> RunState:
    def apply(run: RunState) -> None:
        ensure_idle(run, "생성·수정 작업이 도는 중입니다. 작업이 끝난 뒤에 되돌려 주세요.")
        point = run.undo
        if point is None:
            raise Conflict("되돌릴 작업이 없습니다.")
        run.steps.update(point.steps)
        run.html = point.html
        run.undo = None

    return store.mutate_run(run_id, apply)


def keep_image(run_id: str, slot_name: str) -> RunState:
    def apply(run: RunState) -> None:
        state = run.steps["image"].slots.get(slot_name)
        if state is None:
            raise BadRequest(f"이미지 단계에 생성된 '{slot_name}' 슬롯이 없습니다.")
        state.stale = []

    return store.mutate_run(run_id, apply)


def rename(run_id: str, fields: set[str], name: str | None, archived: bool | None) -> RunState:
    def apply(run: RunState) -> None:
        if "name" in fields:
            run.name = (name or "").strip() or None
        if archived is not None:
            run.archived = archived

    return store.mutate_run(run_id, apply)
