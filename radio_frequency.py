import json
import asyncio
from homeassistant.const import CONF_PATH
from homeassistant.core import DOMAIN, HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.components.radio_frequency import (
    RadioFrequencyCommand,
    RadioFrequencyTransmitterEntity,
)
from homeassistant.exceptions import HomeAssistantError

from . import SmartRemoteConfigEntry
from .coap import CoapClientError

RECONNECT_INTERVAL = 10

async def async_setup_entry(hass: HomeAssistant, entry: SmartRemoteConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([SmartRemoteTransmitter(entry)], update_before_add=True)

class SmartRemoteTransmitter(RadioFrequencyTransmitterEntity):
    _attr_has_entity_name = True
    _attr_name = None

    def __init__(self, entry: SmartRemoteConfigEntry) -> None:
        self._client = entry.runtime_data
        self._path: str = entry.data[CONF_PATH]
        self._attr_unique_id = entry.entry_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)}, name=entry.title
        )

    @property
    def supported_frequency_ranges(self) -> list[tuple[int, int]]:
        return [(433_000_000, 434_000_000)]

    async def async_send_command(self, command: RadioFrequencyCommand) -> None:
        data = json.dumps({"frequency": command.frequency, "modulation": command.modulation, "repeats": command.repeat_count, "timings": command.get_raw_timings()}).encode("utf-8")
        try:
            resp = await self._client.async_request("POST", self._path, data, confirmable=True)
        except CoapClientError:
            self._set_unavailable()
            return
        self._attr_available = True
        if not resp.success:
            raise HomeAssistantError(f"Failed to send command: {resp.code} {resp.text}")

    @callback
    def _set_unavailable(self) -> None:
        if not self._attr_available:
            return
        self._attr_available = False
        self.async_write_ha_state()
        self._reconnect_task = self.hass.async_create_background_task(
            self._async_reconnect(), name=f"{self.entity_id}_reconnect"
        )

    async def _async_reconnect(self) -> None:
        while True:
            await asyncio.sleep(RECONNECT_INTERVAL)
            try:
                await self._client.async_request("GET", self._path, confirmable=True)
            except CoapClientError:
                continue
            self._attr_available = True
            self.async_write_ha_state()
            return

    async def async_will_remove_from_hass(self) -> None:
        if self._reconnect_task is not None:
            self._reconnect_task.cancel()
            self._reconnect_task = None
