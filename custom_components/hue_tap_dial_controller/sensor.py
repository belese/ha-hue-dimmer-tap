"""Dial mode sensor."""

from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityCategory

from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    controller = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([DialModeSensor(controller, entry)])


class DialModeSensor(SensorEntity):
    """Expose the current dial mode."""

    _attr_has_entity_name = True
    _attr_name = "Dial mode"
    _attr_icon = "mdi:rotate-3d-variant"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, controller, entry):
        self.controller = controller
        self._attr_unique_id = f"{entry.entry_id}_dial_mode"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Hue Tap Dial",
            manufacturer="Signify",
            model="Hue Tap Dial Switch",
        )
        self._remove_listener = None

    @property
    def native_value(self):
        return self.controller.mode

    async def async_added_to_hass(self):
        self._remove_listener = self.controller.add_listener(self.async_write_ha_state)

    async def async_will_remove_from_hass(self):
        if self._remove_listener:
            self._remove_listener()
