"""Config flow for Hue Dimmer Tap."""

from __future__ import annotations

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import OptionsFlowWithReload
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_DEFAULT_TARGET,
    CONF_DEVICE_ID,
    CONF_MQTT_TOPIC,
    CONF_SOURCE,
    CONF_TIMEOUT,
    CONF_ZONES,
    DEFAULT_TIMEOUT,
    DEFAULT_ZONES,
    DOMAIN,
    SOURCE_Z2M,
    SOURCE_ZHA,
)


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Set up a Hue Tap Dial controller."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            self._source = user_input[CONF_SOURCE]
            if self._source == SOURCE_ZHA:
                return await self.async_step_zha()
            return await self.async_step_z2m()

        schema = vol.Schema({
            vol.Required(CONF_SOURCE, default=SOURCE_ZHA): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        {"value": SOURCE_ZHA, "label": "ZHA"},
                        {"value": SOURCE_Z2M, "label": "Zigbee2MQTT"},
                    ],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            )
        })
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_zha(self, user_input=None):
        if user_input is not None:
            device_id = user_input[CONF_DEVICE_ID]
            await self.async_set_unique_id(f"zha_{device_id}")
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title="Hue Tap Dial",
                data={CONF_SOURCE: SOURCE_ZHA, CONF_DEVICE_ID: device_id},
            )

        schema = vol.Schema({
            vol.Required(CONF_DEVICE_ID): selector.DeviceSelector(
                selector.DeviceSelectorConfig(integration="zha")
            )
        })
        return self.async_show_form(step_id="zha", data_schema=schema)

    async def async_step_z2m(self, user_input=None):
        if user_input is not None:
            topic = user_input[CONF_MQTT_TOPIC].strip().rstrip("/")
            await self.async_set_unique_id(f"z2m_{topic}")
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title="Hue Tap Dial",
                data={CONF_SOURCE: SOURCE_Z2M, CONF_MQTT_TOPIC: topic},
            )

        schema = vol.Schema({
            vol.Required(
                CONF_MQTT_TOPIC, default="zigbee2mqtt/hue_tap_dial"
            ): str
        })
        return self.async_show_form(step_id="z2m", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        # Home Assistant provides config_entry through the OptionsFlow property.
        return HueTapDialOptionsFlow()


class HueTapDialOptionsFlow(OptionsFlowWithReload):
    """Configure the default lights and four button zones, then reload."""

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            zones = {}
            for key, default in DEFAULT_ZONES.items():
                zones[key] = {
                    "name": user_input.pop(f"{key}_name"),
                    "target": user_input.pop(f"{key}_target"),
                    "hold_services": [
                        item.strip()
                        for item in user_input.pop(f"{key}_hold_services", "").split(",")
                        if item.strip()
                    ],
                }
            user_input[CONF_ZONES] = zones
            return self.async_create_entry(title="", data=user_input)

        options = self.config_entry.options
        target_selector = selector.TargetSelector(
            selector.TargetSelectorConfig(
                entity=selector.EntitySelectorConfig(domain="light", multiple=True),
                area=selector.AreaSelectorConfig(),
                device=selector.DeviceSelectorConfig(),
                label=selector.LabelSelectorConfig(),
            )
        )
        schema = vol.Schema({
            vol.Required(
                CONF_DEFAULT_TARGET,
                default=options.get(CONF_DEFAULT_TARGET, {}),
            ): target_selector,
            vol.Required(
                CONF_TIMEOUT,
                default=options.get(CONF_TIMEOUT, DEFAULT_TIMEOUT),
            ): vol.All(vol.Coerce(int), vol.Range(min=1, max=120)),
        })
        configured_zones = options.get(CONF_ZONES, {})
        for key, default in DEFAULT_ZONES.items():
            current = configured_zones.get(key, default)
            schema = schema.extend({
                vol.Required(
                    f"{key}_name",
                    default=current.get("name", default["name"]),
                ): str,
                vol.Required(
                    f"{key}_target",
                    default=current.get("target", {}),
                ): target_selector,
                vol.Optional(
                    f"{key}_hold_services",
                    default=", ".join(current.get("hold_services", [])),
                ): str,
            })
        return self.async_show_form(step_id="init", data_schema=schema)
