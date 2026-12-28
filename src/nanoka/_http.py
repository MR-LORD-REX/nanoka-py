"""Lazy transport for public JSON endpoints."""

from __future__ import annotations

import asyncio
import math
from dataclasses import dataclass
from urllib.parse import urlsplit

import aiohttp

from ._logging import logger
from .errors import ClientClosedError, DataError, HTTPError, InvalidArgumentError
from .version import __version__


@dataclass(frozen=True, slots=True)
class Response:
    status: int
    body: bytes
    etag: str | None = None


class JsonHTTP:
    def __init__(self, base_url: str, timeout: float, retries: int, concurrency: int) -> None:
        if not isinstance(base_url, str):
            raise InvalidArgumentError("base_url must be a string.")
        try:
            url = urlsplit(base_url)
            # The port is parsed lazily by urllib.
            if url.port == 0:
                raise ValueError("Port zero is not a valid destination.")
        except ValueError as exc:
            raise InvalidArgumentError(f"Invalid base_url: {exc}") from exc
        if (
            url.scheme not in {"http", "https"}
            or not url.hostname
            or url.username is not None
            or url.query
            or url.fragment
        ):
            raise InvalidArgumentError("base_url must be an HTTP(S) origin or path.")
        if (
            type(timeout) not in (int, float)
            or not math.isfinite(timeout)
            or timeout <= 0
            or type(concurrency) is not int
            or concurrency < 1
            or type(retries) is not int
            or retries < 0
        ):
            raise InvalidArgumentError("Use a positive timeout and concurrency, and retries >= 0.")
        self.base_url = base_url.rstrip("/")
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self.retries = retries
        self.concurrency = concurrency
        self._gate = asyncio.Semaphore(concurrency)
        self._session: aiohttp.ClientSession | None = None
        self._closed = False

    async def close(self) -> None:
        self._closed = True
        if self._session is not None:
            await self._session.close()

    def ensure_open(self) -> None:
        if self._closed:
            raise ClientClosedError("This client is closed. Create a new client.")

    def _client(self) -> aiohttp.ClientSession:
        self.ensure_open()
        if self._session is None:
            self._session = aiohttp.ClientSession(
                timeout=self.timeout,
                headers={
                    "User-Agent": f"nanoka-py/{__version__} (HSR JSON data client)",
                    "Accept": "application/json",
                },
            )
        return self._session

    async def get(self, path: str, *, etag: str | None = None) -> Response:
        if not path.endswith(".json") or path.startswith("/") or ".." in path:
            raise InvalidArgumentError(f"Expected a relative JSON path, got {path!r}.")
        url = f"{self.base_url}/{path}"
        headers = {"If-None-Match": etag} if etag else {}
        for attempt in range(self.retries + 1):
            delay = min(0.5 * 2 ** min(attempt, 5), 15.0)
            try:
                async with (
                    self._gate,
                    self._client().get(url, headers=headers, allow_redirects=False) as response,
                ):
                    status = response.status
                    logger.debug("GET %s returned %s", path, status)
                    if status == 200:
                        if response.content_type.startswith("image/"):
                            raise DataError(f"Expected JSON at {url}, got {response.content_type}.")
                        return Response(status, await response.read(), response.headers.get("ETag"))
                    if status == 404 or (status == 304 and etag):
                        return Response(status, b"", etag)
                    if status not in {408, 429, 500, 502, 503, 504} or attempt == self.retries:
                        raise HTTPError(url, status, response.reason or "unexpected status")
                    retry_after = response.headers.get("Retry-After", "")
                    if retry_after.isdigit():
                        delay = max(delay, float(retry_after))
            except (aiohttp.ClientError, TimeoutError) as exc:
                if attempt == self.retries:
                    raise HTTPError(url, None, str(exc) or "timeout") from exc
            logger.warning("Retrying %s in %.1f seconds", path, delay)
            await asyncio.sleep(delay)
        raise AssertionError("Unreachable retry state")
