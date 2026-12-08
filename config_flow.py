"""Config flow for CoAP Thread Device."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.helpers import config_validation as cv

from .coap import CoapClientError, CoapClient
from .const import (
    CONF_PATH,
    DEFAULT_PORT,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME, default="Smart Remote"): str,
        vol.Required(CONF_HOST): str,
        vol.Required(CONF_PORT, default=DEFAULT_PORT): cv.port,
        vol.Required(CONF_PATH, default="Hello"): str,
    }
)


async def _async_probe(data: dict[str, Any]) -> None:
    """Send a GET; ANY CoAP response (even 4.04) proves the device is reachable."""
    client = CoapClient(data[CONF_HOST], data[CONF_PORT])
    await client.async_start()
    try:
        await client.async_request("GET", data[CONF_PATH])
    finally:
        await client.async_stop()


class SmartRemoteConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            await self.async_set_unique_id(
                f"{user_input[CONF_HOST].lower()}:{user_input[CONF_PORT]}"
                f"/{user_input[CONF_PATH]}"
            )
            self._abort_if_unique_id_configured()

            try:
                await _async_probe(user_input)
            except CoapClientError:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error")
                errors["base"] = "unknown"
            else:
                return self.async_create_entry(
                    title=user_input[CONF_NAME], data=user_input
                )

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                STEP_USER_SCHEMA, user_input
            ),
            errors=errors,
        )
