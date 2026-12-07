"""Runtime controller for Hue Tap Dial events."""

from __future__ import annotations

import json
import logging

from homeassistant.core import callback
from homeassistant.helpers.event import async_call_later
from homeassistant.components import mqtt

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
    MODE_BRIGHTNESS,
    MODE_COLOR,
    SOURCE_Z2M,
    SOURCE_ZHA,
)

_LOGGER = logging.getLogger(__name__)


class TapDialController:
    """Translate ZHA or Zigbee2MQTT events into light actions."""

    def __init__(self, hass, entry):
        self.hass = hass
        self.entry = entry
        self.options = entry.options
        self.active_zone = "default"
        self.mode = MODE_BRIGHTNESS
        self._cancel_reset = None
        self._cancel_click = {}
        self._unsubscribers = []
        self._listeners = []

    @property
    def zones(self):
        configured = self.options.get(CONF_ZONES, {})
        return {
            key: configured.get(key, value)
            for key, value in DEFAULT_ZONES.items()
        }

    @property
    def active_name(self):
        if self.active_zone == "default":
            return "Default"
        return self.zones[self.active_zone].get("name", self.active_zone)

    async def async_start(self):
        if self.entry.data[CONF_SOURCE] == SOURCE_ZHA:
            self._unsubscribers.append(
                self.hass.bus.async_listen("zha_event", self._handle_zha)
            )
        else:
            await mqtt.async_subscribe(
                self.hass,
                self.entry.data[CONF_MQTT_TOPIC],
                self._handle_mqtt,
            )

    async def async_stop(self):
        for unsub in self._unsubscribers:
            unsub()
        for cancel in self._cancel_click.values():
            cancel()
        if self._cancel_reset:
            self._cancel_reset()

    @callback
    def _notify(self):
        for listener in self._listeners:
            listener()

    @callback
    def add_listener(self, listener):
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener) if listener in self._listeners else None

    @callback
    def _handle_zha(self, event):
        data = event.data
        if data.get("device_id") != self.entry.data.get(CONF_DEVICE_ID):
            return
        command = data.get("command")
        args = data.get("args") or []
        params = data.get("params") or {}

        if command == "recall" and len(args) > 1:
            # Hue Tap Dial scene IDs reported by ZHA: 1, 0, 5, 4.
            zone = {1: "button_1", 0: "button_2", 5: "button_3", 4: "button_4"}.get(args[1])
            if zone:
                self.hass.async_create_task(self.async_select_zone(zone, click=True))
        elif command in ("step", "step_with_on_off"):
            step_mode = params.get("step_mode", args[0] if args else 0)
            step_size = params.get("step_size", args[1] if len(args) > 1 else 10)
            direction = 1 if str(step_mode).lower() in ("0", "up", "stepmode.up") else -1
            self.hass.async_create_task(self.async_rotate(direction, step_size))

    @callback
    def _handle_mqtt(self, msg):
        try:
            payload = json.loads(msg.payload)
        except (TypeError, ValueError):
            return
        action = payload.get("action")
        if not isinstance(action, str):
            return

        for index in range(1, 5):
            zone = f"button_{index}"
            if action == f"{zone}_press":
                # Delay a short press so a second press can be detected.
                old = self._cancel_click.pop(zone, None)
                if old:
                    old()
                    self.hass.async_create_task(self.async_select_zone(zone, color=True))
                else:
                    self._cancel_click[zone] = async_call_later(
                        self.hass, 0.32, self._finish_click(zone)
                    )
                return
            if action == f"{zone}_hold":
                cancel = self._cancel_click.pop(zone, None)
                if cancel:
                    cancel()
                self.hass.async_create_task(self.async_hold(zone))
                return
            if action == f"{zone}_press_release":
                return

        if action.startswith("dial_rotate_"):
            direction = -1 if "_left_" in action else 1
            scale = 1 if action.endswith("_step") else 3 if action.endswith("_slow") else 7
            self.hass.async_create_task(self.async_rotate(direction, scale))

    def _finish_click(self, zone):
        @callback
        def finish(_now):
            self._cancel_click.pop(zone, None)
            self.hass.async_create_task(self.async_select_zone(zone, click=True))
        return finish

    async def async_select_zone(self, zone, click=False, color=False):
        self.active_zone = zone
        self.mode = MODE_COLOR if color else MODE_BRIGHTNESS
        self._arm_reset()
        self._notify()
        if click:
            await self._turn_on(self.zones[zone].get("target", {}))

    async def async_hold(self, zone):
        self.active_zone = zone
        self._arm_reset()
        self._notify()
        services = self.zones[zone].get("hold_services", [])
        if isinstance(services, str):
            services = [item.strip() for item in services.split(",") if item.strip()]
        for service in services:
            if "." not in service:
                _LOGGER.warning("Ignoring invalid hold service %s", service)
                continue
            domain, name = service.split(".", 1)
            await self.hass.services.async_call(domain, name, {}, blocking=False)

    def _arm_reset(self):
        if self._cancel_reset:
            self._cancel_reset()
        timeout = self.options.get(CONF_TIMEOUT, DEFAULT_TIMEOUT)
        self._cancel_reset = async_call_later(
            self.hass, timeout, self._reset_default
        )

    @callback
    def _reset_default(self, _now):
        self.active_zone = "default"
        self.mode = MODE_BRIGHTNESS
        self._cancel_reset = None
        self._notify()

    async def _turn_on(self, target):
        if target:
            await self.hass.services.async_call(
                "light", "turn_on", {"brightness_pct": 100}, target=target, blocking=False
            )

    async def async_rotate(self, direction, amount):
        self._arm_reset()
        target = (
            self.options.get(CONF_DEFAULT_TARGET, {})
            if self.active_zone == "default"
            else self.zones[self.active_zone].get("target", {})
        )
        if not target:
            return

        if self.mode == MODE_BRIGHTNESS:
            await self.hass.services.async_call(
                "light",
                "turn_on",
                {"brightness_step_pct": direction * max(1, min(int(amount), 100))},
                target=target,
                blocking=False,
            )
        else:
            states = self.hass.states.async_all("light")
            selected = []
            entity_ids = target.get("entity_id", [])
            for state in states:
                if entity_ids and state.entity_id in entity_ids:
                    selected.append(state)
            for state in selected:
                attrs = state.attributes
                hs = attrs.get("hs_color")
                if not hs:
                    continue
                hue = (float(hs[0]) + direction * 8) % 360
                await self.hass.services.async_call(
                    "light",
                    "turn_on",
                    {"hs_color": [hue, float(hs[1])]},
                    target={"entity_id": state.entity_id},
                    blocking=False,
                )
