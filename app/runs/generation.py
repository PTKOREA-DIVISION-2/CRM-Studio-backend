import asyncio
import logging
from typing import cast

from app.ai import ai
from app.config import settings
from app.core import store
from app.core.errors import BadRequest
from app.core.state import Option, RunState, SlotState, StepName
from app.runs.jobs import JobFailed, check_basis, jobs, mutate
from app.runs.steps import check_revisable, step_slots
from app.runs.transitions import apply_change, basis_changed, snapshot

logger = logging.getLogger(__name__)


def target_slots(run: RunState, step: str, slot: str | None, requested: list[str] | None) -> list[str]:
    previous = run.previous_step(step)
    if previous and not run.is_complete(previous):
        raise BadRequest(f"먼저 '{previous}' 단계에서 안을 선택해야 합니다.")
    all_slots = step_slots(run, step)
    names = requested or ([slot] if slot is not None else [])
    if len(names) > 1 and step != "image":
        raise BadRequest("여러 슬롯을 한 번에 만드는 것은 이미지 단계만 됩니다.")
    for name in names:
        if name not in all_slots:
            raise BadRequest(f"'{step}' 단계에 없는 슬롯입니다: {name} (가능: {', '.join(all_slots)})")
    return list(dict.fromkeys(names)) or all_slots


def single(slots: list[str], requested: bool) -> str | None:
    return slots[0] if requested and len(slots) == 1 else None


async def generate(run: RunState, step: str, slots: list[str], requested: bool, feedback: str | None) -> RunState:
    if step == "image":
        return await _generate_images(run, slots, feedback)
    step_name = cast(StepName, step)
    slot = single(slots, requested)

    async def work() -> None:
        try:
            generated = await ai.generate(step_name, run, slots, feedback)
        except Exception as e:
            logger.exception("%s 단계 생성 실패", step_name)
            raise JobFailed(f"'{step_name}' 생성에 실패했습니다. 다시 생성해 주세요.\n{e}") from e

        def apply(fresh: RunState) -> None:
            check_basis(fresh)
            state = fresh.steps[step_name]
            if slot is None:
                state.slots = generated
            else:
                state.slots[slot] = generated[slot]
            fresh.reset_after(step_name)

        store.mutate_run(run.id, apply)

    return await jobs.start(run.id, "generate", step_name, work, slot=slot)


async def _generate_images(run: RunState, slots: list[str], feedback: str | None) -> RunState:
    backup: dict[str, SlotState | None] = {}
    html_backup: list[str | None] = [None]

    def start(fresh: RunState) -> None:
        state = fresh.steps["image"]
        backup.update({s: state.slots.get(s) for s in slots})
        html_backup[0] = fresh.html
        for s in slots:
            state.slots[s] = SlotState(pending=settings.num_options)
        fresh.reset_after("image")

    async def on_option(slot: str, option: Option | None, failure: str | None) -> None:
        def add(fresh: RunState) -> None:
            current = fresh.steps["image"].slots.get(slot)
            if current is None or basis_changed(fresh):
                return
            current.pending = max(0, current.pending - 1)
            if option is not None:
                current.options.append(option)
            if failure:
                current.failures.append(failure)

        await mutate(run.id, add)

    def restore(fresh: RunState) -> None:
        state = fresh.steps["image"]
        fresh.html = html_backup[0]
        for s, old in backup.items():
            if old is None:
                state.slots.pop(s, None)
            else:
                state.slots[s] = old

    def finish(fresh: RunState) -> None:
        for s in slots:
            if current := fresh.steps["image"].slots.get(s):
                current.pending = 0

    async def work() -> None:
        try:
            await ai.generate_images(run, slots, feedback, on_option)
            store.mutate_run(run.id, check_basis)
        except asyncio.CancelledError:
            store.mutate_run(run.id, restore)
            raise
        except JobFailed:
            await mutate(run.id, restore)
            raise
        except Exception as e:
            logger.exception("image 단계 생성 실패")
            await mutate(run.id, restore)
            raise JobFailed(f"이미지 생성에 실패했습니다. 다시 생성해 주세요.\n{e}") from e
        store.mutate_run(run.id, finish)

    return await jobs.start(run.id, "generate", "image", work, slot=single(slots, True), targets=slots, on_start=start)


def revision_base(run: RunState, step: str, slot_name: str, index: int, pods: list[str]) -> Option:
    check_revisable(step)
    slot = run.steps[step].slots.get(slot_name)
    if slot is None:
        raise BadRequest(f"'{step}' 단계에 생성된 '{slot_name}' 슬롯이 없습니다.")
    if not 0 <= index < len(slot.options):
        raise BadRequest(f"고칠 수 있는 안은 0~{len(slot.options) - 1}번입니다.")
    if step == "image":
        return slot.options[index]
    if not pods:
        raise BadRequest("카피 수정 요청에는 고칠 Pod(pods)가 필요합니다.")
    base = slot.edited if slot.selected == index and slot.edited else slot.options[index]
    if unknown := set(pods) - {p["pod"] for p in base.content["pods"]}:
        raise BadRequest(f"이 카피안에 없는 Pod입니다: {', '.join(sorted(unknown))}")
    return base


async def revise(run: RunState, step: str, slot_name: str, index: int, pods: list[str], request: str) -> RunState:
    base = revision_base(run, step, slot_name, index, pods)
    if step == "image":
        return await _revise_image(run, slot_name, index, base, request)
    return await _revise_copy(run, slot_name, index, base, pods, request)


async def _revise_image(run: RunState, slot_name: str, index: int, base: Option, request: str) -> RunState:
    async def work() -> None:
        try:
            option = await ai.revise_image(run, slot_name, f"{index + 1}번 수정 · {request}", base.content, request)
        except Exception as e:
            logger.exception("image 수정 요청 실패")
            raise JobFailed(f"수정 요청을 처리하지 못했습니다. 다시 시도해 주세요.\n{e}") from e

        def add(fresh: RunState) -> None:
            check_basis(fresh)
            target = fresh.steps["image"].slots.get(slot_name)
            if target is None:
                raise JobFailed(f"수정하는 사이 '{slot_name}' 이미지가 다시 생성되었습니다.")
            before = snapshot(fresh)
            target.options.append(option)
            target.choose(len(target.options) - 1)
            apply_change(fresh, "image", before)

        store.mutate_run(run.id, add)

    return await jobs.start(run.id, "revise", "image", work, slot=slot_name)


async def _revise_copy(run: RunState, slot_name: str, index: int, base: Option, pods: list[str], request: str) -> RunState:
    async def work() -> None:
        try:
            edited = await ai.revise_copy(run, slot_name, base.angle, base.content, pods, request)
        except Exception as e:
            logger.exception("copy 수정 요청 실패")
            raise JobFailed(f"수정 요청을 처리하지 못했습니다. 다시 시도해 주세요.\n{e}") from e

        def apply(fresh: RunState) -> None:
            check_basis(fresh)
            target = fresh.steps["copy"].slots.get(slot_name)
            if target is None or index >= len(target.options):
                raise JobFailed("수정하는 사이 카피안이 다시 생성되었습니다.")
            before = snapshot(fresh)
            target.choose(index, edited)
            apply_change(fresh, "copy", before)

        store.mutate_run(run.id, apply)

    return await jobs.start(run.id, "revise", "copy", work, slot=slot_name)
