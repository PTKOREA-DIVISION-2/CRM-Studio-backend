import pytest
from crm_ai.core import domain as ai_domain
from crm_ai.core import feedback as ai_feedback
from crm_ai.core import profile as ai_profile
from crm_ai.core import seed as ai_seed
from crm_ai.core import state as ai_state
from crm_ai.steps import copy as ai_copy
from crm_ai.steps import image as ai_image
from crm_ai.steps import improve as ai_improve
from crm_ai.steps import pod as ai_pod
from crm_ai.steps import product_page as ai_page
from crm_ai.steps import profile as ai_profile_step
from pydantic import BaseModel

from app.core import contracts, domain, feedback, profile, seed, state

PAIRS: list[tuple[type[BaseModel], type[BaseModel]]] = [
    (state.RunState, ai_state.RunState),
    (state.RunInput, ai_state.RunInput),
    (state.Option, ai_state.Option),
    (state.SlotState, ai_state.SlotState),
    (profile.ProductProfile, ai_profile.ProductProfile),
    (feedback.FeedbackOut, ai_feedback.FeedbackOut),
    (contracts.PodOption, ai_pod.PodOption),
    (contracts.CopyOption, ai_copy.CopyOption),
    (contracts.ImageOption, ai_image.ImageOption),
    (contracts.PageImportRequest, ai_page.PageImportRequest),
    (contracts.PageImportResult, ai_page.PageImportResult),
    (contracts.ProfileRequest, ai_profile_step.ProfileRequest),
    (contracts.ProfileResult, ai_profile_step.ProfileResult),
    (contracts.ProposalDraft, ai_improve.ProposalDraft),
]


@pytest.mark.parametrize(("ours", "theirs"), PAIRS, ids=[ours.__name__ for ours, _ in PAIRS])
def test_model_matches_ai_server(ours, theirs):
    for mode in ("validation", "serialization"):
        assert ours.model_json_schema(mode=mode) == theirs.model_json_schema(mode=mode), f"{ours.__name__} ({mode})"


def _constants(module) -> dict:
    return {name: getattr(module, name) for name in dir(module) if name.isupper()}


@pytest.mark.parametrize(("ours", "theirs"), [(domain, ai_domain), (seed, ai_seed)], ids=["domain", "seed"])
def test_constants_match_ai_server(ours, theirs):
    assert _constants(ours) == _constants(theirs)


def test_default_profile_matches_ai_server():
    assert profile.FOLD_PROFILE.model_dump() == ai_profile.FOLD_PROFILE.model_dump()


def test_labels_match_ai_server():
    assert feedback.STEP_LABELS == ai_feedback.STEP_LABELS
    assert feedback.SOURCE_LABELS == ai_feedback.SOURCE_LABELS
