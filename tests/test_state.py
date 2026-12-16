import pytest
from conftest import fold_input
from pydantic import ValidationError

from app.core.state import Option, RunInput, SlotState


def test_empty_spec_is_instruction_not_placeholder():
    pods = fold_input()["pods"]
    pods[1]["spec"] = ""
    text = RunInput.model_validate(fold_input(pods=pods)).format()
    assert "입력 데이터 없음" not in text
    assert f"{pods[1]['name']} : 스펙 미입력" in text


def test_run_input_rejects_duplicate_pods():
    pods = fold_input()["pods"]
    pods[1]["name"] = pods[0]["name"]
    with pytest.raises(ValidationError):
        RunInput.model_validate(fold_input(pods=pods))


def _option(text: str) -> Option:
    return Option(angle="-", content={"text": text})


def _chosen(slot: SlotState) -> str:
    option = slot.selected_option
    assert option is not None
    return option.content["text"]


def test_slot_choose_restores_edit():
    slot = SlotState(options=[_option("a"), _option("b")])
    slot.choose(0, _option("a 고침"))
    slot.choose(1)
    assert _chosen(slot) == "b"
    slot.choose(0)
    assert _chosen(slot) == "a 고침"


def test_slot_choose_same_index_without_edit_drops_edit():
    slot = SlotState(options=[_option("a")])
    slot.choose(0, _option("a 고침"))
    slot.choose(0)
    assert _chosen(slot) == "a"
