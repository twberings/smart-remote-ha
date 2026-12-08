"""Thin async CoAP client wrapper around aiocoap."""

from __future__ import annotations

import asyncio
import ipaddress
import logging
from dataclasses import dataclass

from aiocoap import CON, NON, Code, Context, Message
from aiocoap import error as coap_error

from .const import DEFAULT_TIMEOUT

_LOGGER = logging.getLogger(__name__)

METHODS: dict[str, Code] = {
    "GET": Code.GET,
    "POST": Code.POST,
    "PUT": Code.PUT,
    "DELETE": Code.DELETE,
}


class CoapClientError(Exception):
    """Raised when a CoAP request fails (timeout, network, bad input)."""


@dataclass(frozen=True)
class CoapResponse:
    """Result of a CoAP request."""

    code: str
    success: bool
    payload: bytes

    @property
    def text(self) -> str:
        return self.payload.decode("utf-8", errors="replace")


def _format_host(host: str) -> str:
    """Wrap IPv6 literals in brackets so they are valid in a URI."""
    host = host.strip().strip("[]")
    try:
        if ipaddress.ip_address(host).version == 6:
            return f"[{host}]"
    except ValueError:
        pass  # a hostname such as my-device.local
    return host


class CoapClient:
    """One client per config entry (i.e. per Thread device)."""

    def __init__(self, host: str, port: int, timeout: float = DEFAULT_TIMEOUT) -> None:
        self._host = _format_host(host)
        self._port = port
        self._timeout = timeout
        self._ctx: Context | None = None

    async def async_start(self) -> None:
        self._ctx = await Context.create_client_context()

    async def async_stop(self) -> None:
        if self._ctx is not None:
            await self._ctx.shutdown()
            self._ctx = None

    def _uri(self, path: str) -> str:
        return f"coap://{self._host}:{self._port}/{path.lstrip('/')}"

    async def async_request(
        self,
        method: str,
        path: str,
        payload: bytes | str | None = None,
        confirmable: bool = True,
    ) -> CoapResponse:
        """Send a CoAP request and wait for the response."""
        if self._ctx is None:
            raise CoapClientError("CoAP client not started")

        code = METHODS.get(method.upper())
        if code is None:
            raise CoapClientError(f"Unsupported method: {method}")

        if isinstance(payload, str):
            payload = payload.encode()

        request = Message(
            code=code,
            mtype=CON if confirmable else NON,
            uri=self._uri(path),
            payload=payload or b"",
        )
        _LOGGER.debug("CoAP %s %s", method, request.get_request_uri())

        try:
            response = await asyncio.wait_for(
                self._ctx.request(request).response, timeout=self._timeout
            )
        except TimeoutError as err:
            raise CoapClientError(f"Timeout talking to {self._host}") from err
        except (coap_error.Error, OSError) as err:
            raise CoapClientError(f"CoAP error: {err}") from err

        return CoapResponse(
            code=str(response.code),
            success=response.code.is_successful(),
            payload=response.payload,
        )
