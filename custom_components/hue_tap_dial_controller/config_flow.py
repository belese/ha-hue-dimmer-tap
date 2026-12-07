"""Config flow for Hue Dimmer Tap."""

from __future__ import annotations

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_DEVICE_ID,
    CONF_DEFAULT_TARGET,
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


class HueTapDialConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Set up a Hue Tap Dial controller."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            await self.async_set_unique_id(
                user_input.get(CONF_DEVICE_ID) or user_input[CONF_MQTT_TOPIC]
            )
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title="Hue Tap Dial",
                data=user_input,
            )

        schema = vol.Schema({
            vol.Required(CONF_SOURCE, default=SOURCE_ZHA): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        {"value": SOURCE_ZHA, "label": "ZHA"},
                        {"value": SOURCE_Z2M, "label": "Zigbee2MQTT"},
                    ],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(CONF_DEVICE_ID): selector.DeviceSelector(
                selector.DeviceSelectorConfig(integration="zha")
            ),
            vol.Optional(CONF_MQTT_TOPIC, default="zigbee2mqtt/hue_tap_dial"): str,
        })
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return HueTapDialOptionsFlow(config_entry)


class HueTapDialOptionsFlow(config_entries.OptionsFlow):
    """Configure light targets and behavior."""

    def __init__(self, config_entry):
        self.config_entry = config_entry

    async def async_step_init(self, user_input=None):
        if user_input is not None:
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
        for key, default in DEFAULT_ZONES.items():
            current = options.get(CONF_ZONES, {}).get(key, default)
            schema = schema.extend({
                vol.Required(f"{key}_name", default=current.get("name", default["name"])): str,
                vol.Required(f"{key}_target", default=current.get("target", {})): target_selector,
                vol.Optional(
                    f"{key}_hold_services",
                    default=", ".join(current.get("hold_services", [])),
                ): str,
            })
        return self.async_show_form(step_id="init", data_schema=schema)
