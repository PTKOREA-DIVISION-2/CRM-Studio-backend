import json
from collections.abc import Awaitable, Callable
from contextlib import AbstractContextManager
from typing import Any

import httpx
from pydantic import TypeAdapter

from app.config import settings
from app.core.state import Option, RunState, SlotState

OnOption = Callable[[str, Option | None, str | None], Awaitable[None]]
AsyncClientFactory = Callable[[], httpx.AsyncClient]
ClientFactory = Callable[[], AbstractContextManager[Any]]

_SLOTS = TypeAdapter(dict[str, SlotState])
_OPTIONS = TypeAdapter(list[Option])


class AIError(Exception):
    def __init__(self, detail: str, status: int = 502) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status = status


def _timeout() -> httpx.Timeout:
    return httpx.Timeout(settings.ai_timeout, connect=5)


def _default_async() -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=settings.ai_url, timeout=_timeout())


def _default_sync() -> httpx.Client:
    return httpx.Client(base_url=settings.ai_url, timeout=_timeout())


def _unreachable(error: httpx.TransportError) -> AIError:
    return AIError(f"AI 서버에 연결하지 못했습니다 ({settings.ai_url}). AI 서버가 켜져 있는지 확인해 주세요. ({type(error).__name__})")


def _detail(response: httpx.Response) -> str:
    try:
        detail = response.json().get("detail")
    except ValueError:
        detail = None
    if isinstance(detail, str):
        return detail
    return json.dumps(detail, ensure_ascii=False) if detail else f"AI 서버 오류 ({response.status_code})"


def _check(response: httpx.Response) -> httpx.Response:
    if response.is_error:
        raise AIError(_detail(response), response.status_code)
    return response


def _run(run: RunState) -> dict[str, Any]:
    return run.model_dump(mode="json")


class AIClient:
    def __init__(self) -> None:
        self._async: AsyncClientFactory = _default_async
        self._sync: ClientFactory = _default_sync

    def use(self, async_factory: AsyncClientFactory, sync_factory: ClientFactory) -> None:
        self._async = async_factory
        self._sync = sync_factory

    async def _post(self, path: str, body: dict[str, Any]) -> Any:
        try:
            async with self._async() as client:
                return _check(await client.post(path, json=body)).json()
        except httpx.TransportError as e:
            raise _unreachable(e) from e

    async def generate(self, step: str, run: RunState, slots: list[str], feedback: str | None) -> dict[str, SlotState]:
        body = await self._post(f"/steps/{step}/generate", {"run": _run(run), "slots": slots, "feedback": feedback})
        return _SLOTS.validate_python(body["slots"])

    async def generate_images(self, run: RunState, slots: list[str], feedback: str | None, on_option: OnOption) -> None:
        body = {"run": _run(run), "slots": slots, "feedback": feedback}
        try:
            async with self._async() as client, client.stream("POST", "/steps/image/generate", json=body) as response:
                if response.is_error:
                    await response.aread()
                    raise AIError(_detail(response), response.status_code)
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    event = json.loads(line)
                    kind = event["type"]
                    if kind == "option":
                        await on_option(event["slot"], Option.model_validate(event["option"]), None)
                    elif kind == "failure":
                        await on_option(event["slot"], None, event.get("detail"))
                    elif kind == "error":
                        raise AIError(event.get("detail") or "이미지 생성에 실패했습니다.")
                    elif kind == "done":
                        return
        except httpx.TransportError as e:
            raise _unreachable(e) from e
        raise AIError("AI 서버가 이미지 생성을 끝까지 알리지 않고 연결을 끊었습니다.")

    async def revise_copy(self, run: RunState, slot: str, angle: str, content: dict[str, Any], pods: list[str], request: str) -> Option:
        body = {"run": _run(run), "slot": slot, "angle": angle, "content": content, "pods": pods, "request": request}
        return Option.model_validate(await self._post("/steps/copy/revise", body))

    async def revise_image(self, run: RunState, slot: str, angle: str, content: dict[str, Any], request: str) -> Option:
        body = {"run": _run(run), "slot": slot, "angle": angle, "content": content, "request": request}
        return Option.model_validate(await self._post("/steps/image/revise", body))

    def options(self, step: str, run: RunState, slot: str, items: list[tuple[str, dict[str, Any], bool]]) -> list[Option]:
        body = {
            "run": _run(run),
            "slot": slot,
            "items": [{"angle": angle, "content": content, "edited": edited} for angle, content, edited in items],
        }
        try:
            with self._sync() as client:
                return _OPTIONS.validate_python(_check(client.post(f"/steps/{step}/options", json=body)).json())
        except httpx.TransportError as e:
            raise _unreachable(e) from e

    async def import_product_page(self, body: dict[str, Any]) -> dict[str, Any]:
        return await self._post("/product-pages/import", body)

    async def generate_profile(self, body: dict[str, Any]) -> dict[str, Any]:
        return await self._post("/profiles/generate", body)

    async def propose(self, body: dict[str, Any]) -> dict[str, Any]:
        return await self._post("/profiles/propose", body)

    async def health(self) -> dict[str, Any]:
        try:
            async with self._async() as client:
                return _check(await client.get("/health", timeout=5)).json()
        except (httpx.HTTPError, AIError) as e:
            raise AIError(str(e) or type(e).__name__) from e


ai = AIClient()
