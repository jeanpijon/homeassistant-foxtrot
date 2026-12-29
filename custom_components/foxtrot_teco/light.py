from __future__ import annotations

from typing import Any

from homeassistant.components.light import ColorMode, LightEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import make_unique_id
from .const import DOMAIN, KIND_LIGHT


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]

    entities = []
    for var_path, face in coordinator.data.items():
        # faces shaped like {"name": "...", "kind": 4, "state": bool, "key": "...", "_serial": "..."}
        try:
            kind = int(face.get("kind", 0))
        except Exception:
            continue
        if kind == KIND_LIGHT:
            entities.append(TecoLight(coordinator, var_path))

    if entities:
        async_add_entities(entities)


class TecoLight(CoordinatorEntity, LightEntity):
    """On/off light: the PLC's ``state`` is the truth; a wall switch in the PLC flips it too."""

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_color_mode = ColorMode.ONOFF
    _attr_supported_color_modes = {ColorMode.ONOFF}

    def __init__(self, coordinator, var_path: str):
        super().__init__(coordinator)
        self._path = var_path
        self._update_from_face()

    def _face(self) -> dict[str, Any]:
        return self.coordinator.data[self._path]

    def _update_from_face(self) -> None:
        face = self._face()
        self._attr_name = str(face.get("name") or self._path)

        serial = face.get("_serial", "unknown")
        self._attr_unique_id = make_unique_id(serial, KIND_LIGHT, face.get("key"), self._path)
        self._attr_device_info = {
            "identifiers": {(DOMAIN, serial)},
            "manufacturer": "TECO",
            "name": f"Foxtrot {serial}",
        }

    @property
    def available(self) -> bool:
        return super().available and self._path in self.coordinator.data

    @property
    def is_on(self) -> bool:
        val = self._face().get("state", False)
        if isinstance(val, (int, float)):
            return float(val) >= 0.5
        return bool(val)

    async def async_turn_on(self, **kwargs):
        # The PLC confirms with a push, which updates the entity.
        await self.coordinator.async_write(self._path, "state", True)

    async def async_turn_off(self, **kwargs):
        await self.coordinator.async_write(self._path, "state", False)

    def _handle_coordinator_update(self) -> None:
        self._update_from_face()
        self.async_write_ha_state()
