"""Hue Dimmer Tap integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .coordinator import TapDialController

PLATFORMS = ["select", "sensor"]


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up the integration."""
    hass.data.setdefault(DOMAIN, {})
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up a configured Tap Dial."""
    controller = TapDialController(hass, entry)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = controller
    await controller.async_start()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a Tap Dial."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    controller = hass.data[DOMAIN].pop(entry.entry_id)
    await controller.async_stop()
    return True
