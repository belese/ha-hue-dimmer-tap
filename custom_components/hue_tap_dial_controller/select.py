"""Active zone select entity."""

from homeassistant.components.select import SelectEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityCategory

from .const import DEFAULT_ZONES, DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    controller = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([ActiveZoneSelect(controller, entry)])


class ActiveZoneSelect(SelectEntity):
    """Expose the active light zone."""

    _attr_has_entity_name = True
    _attr_name = "Active zone"
    _attr_icon = "mdi:lightbulb-group"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, controller, entry):
        self.controller = controller
        self._attr_unique_id = f"{entry.entry_id}_active_zone"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Hue Tap Dial",
            manufacturer="Signify",
            model="Hue Tap Dial Switch",
        )
        self._remove_listener = None

    @property
    def options(self):
        return ["default"] + [
            self.controller.zones[key].get("name", key)
            for key in DEFAULT_ZONES
        ]

    @property
    def current_option(self):
        return self.controller.active_name

    async def async_select_option(self, option):
        if option == "Default":
            self.controller.active_zone = "default"
        else:
            for key, zone in self.controller.zones.items():
                if zone.get("name", key) == option:
                    self.controller.active_zone = key
                    break
        self.controller._arm_reset()
        self.controller._notify()

    async def async_added_to_hass(self):
        self._remove_listener = self.controller.add_listener(self.async_write_ha_state)

    async def async_will_remove_from_hass(self):
        if self._remove_listener:
            self._remove_listener()
