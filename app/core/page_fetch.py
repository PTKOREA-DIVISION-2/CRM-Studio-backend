import logging
from urllib.parse import urljoin, urlsplit

import httpx

logger = logging.getLogger(__name__)

PAGE_HOSTS = ("www.samsung.com", "samsung.com")
_REDIRECT_HOST_SUFFIXES = (".samsung.com", ".queue-it.net")
IMAGE_HOST = "images.samsung.com"
_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/130.0 Safari/537.36"
)
_MAX_REDIRECTS = 8
_MAX_IMAGE_BYTES = 10 * 1024 * 1024
_HEAD_BYTES = 256 * 1024


async def _get(
    client: httpx.AsyncClient, url: str, max_bytes: int, truncate: bool = False
) -> tuple[str, bytes] | None:
    for _ in range(_MAX_REDIRECTS):
        async with client.stream("GET", url) as response:
            if response.is_redirect:
                url = urljoin(url, response.headers.get("location", ""))
                host = (urlsplit(url).hostname or "").lower()
                if urlsplit(url).scheme != "https" or not (host in PAGE_HOSTS or host.endswith(_REDIRECT_HOST_SUFFIXES)):
                    logger.warning("허용하지 않은 곳으로 리다이렉트: %s", url)
                    return None
                continue
            if response.status_code != 200:
                return None
            body = b""
            async for chunk in response.aiter_bytes():
                body += chunk
                if len(body) > max_bytes:
                    return (url, body[:max_bytes]) if truncate else None
            return url, body
    return None


def page_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        headers={"User-Agent": _USER_AGENT, "Accept-Language": "ko-KR,ko;q=0.9"},
        timeout=httpx.Timeout(20, connect=10),
        follow_redirects=False,
    )


async def download_image(client: httpx.AsyncClient, url: str, head_only: bool = False) -> bytes | None:
    if (urlsplit(url).hostname or "").lower() != IMAGE_HOST or urlsplit(url).scheme != "https":
        return None
    if head_only:
        result = await _get(client, url, _HEAD_BYTES, truncate=True)
    else:
        result = await _get(client, url, _MAX_IMAGE_BYTES)
    if result is None or (urlsplit(result[0]).hostname or "").lower() != IMAGE_HOST:
        return None
    return result[1]
