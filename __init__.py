from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .coap import CoapClientError, CoapClient
from .const import (
    ATTR_CONFIG_ENTRY_ID,
    ATTR_CONFIRMABLE,
    ATTR_METHOD,
    ATTR_PATH,
    ATTR_PAYLOAD,
    DOMAIN,
)

PLATFORMS = [Platform.RADIO_FREQUENCY]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type SmartRemoteConfigEntry = ConfigEntry[CoapClient]

async def async_setup_entry(hass: HomeAssistant, entry: SmartRemoteConfigEntry) -> bool:
    client = CoapClient(entry.data[CONF_HOST], entry.data[CONF_PORT])
    await client.async_start()
    entry.runtime_data = client
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SmartRemoteConfigEntry) -> bool:
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.async_stop()
    return unload_ok
