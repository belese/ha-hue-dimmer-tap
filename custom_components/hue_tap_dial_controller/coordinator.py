"""Runtime controller for Hue Tap Dial events."""

from __future__ import annotations

import json
import logging

from homeassistant.core import callback
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers import target as target_helpers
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
    MODE_BRIGHTNESS,
    MODE_COLOR,
    SOURCE_Z2M,
    SOURCE_ZHA,
)

_LOGGER = logging.getLogger(__name__)

# Philips Hue Tap Dial scene IDs, in physical button order.
SCENE_TO_BUTTON = {1: "button_1", 0: "button_2", 5: "button_3", 4: "button_4"}
CLICK_DELAY = 0.32


class TapDialController:
    """Translate ZHA or Zigbee2MQTT events into light actions."""

    def __init__(self, hass, entry):
        self.hass = hass
        self.entry = entry
        self.options = entry.options
        self.active_zone = "default"
        self.mode = MODE_BRIGHTNESS
        self._hue = 0
        self._cancel_reset = None
        self._cancel_click = {}
        self._hold_index = {}
        self._unsubscribers = []
        self._listeners = []

    @property
    def zones(self):
        configured = self.options.get(CONF_ZONES, {})
        return {
            key: configured.get(key, default)
            for key, default in DEFAULT_ZONES.items()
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
            unsub = await mqtt.async_subscribe(
                self.hass,
                self.entry.data[CONF_MQTT_TOPIC],
                self._handle_mqtt,
            )
            self._unsubscribers.append(unsub)

    async def async_stop(self):
        for unsub in self._unsubscribers:
            unsub()
        self._unsubscribers.clear()
        for cancel in self._cancel_click.values():
            cancel()
        self._cancel_click.clear()
        if self._cancel_reset:
            self._cancel_reset()
            self._cancel_reset = None

    @callback
    def _notify(self):
        for listener in tuple(self._listeners):
            listener()

    @callback
    def add_listener(self, listener):
        self._listeners.append(listener)

        @callback
        def remove():
            if listener in self._listeners:
                self._listeners.remove(listener)

        return remove

    @callback
    def _handle_zha(self, event):
        data = event.data
        if data.get("device_id") != self.entry.data.get(CONF_DEVICE_ID):
            return

        command = data.get("command")
        params = data.get("params") or {}
        args = data.get("args") or []

        if command == "recall":
            scene_id = params.get("scene_id")
            if scene_id is None and len(args) > 1:
                scene_id = args[1]
            zone = SCENE_TO_BUTTON.get(scene_id)
            if zone:
                self._queue_click(zone)
            return

        if command in ("step", "step_with_on_off"):
            step_size = params.get("step_size", args[1] if len(args) > 1 else 0)
            # ZHA reports a held button as a large step, but does not identify
            # which of the four buttons generated it. Do not mistake it for dial rotation.
            try:
                if int(step_size) >= 255:
                    _LOGGER.debug("Ignoring unidentified ZHA button-hold event")
                    return
            except (TypeError, ValueError):
                pass
            step_mode = params.get("step_mode", args[0] if args else 0)
            direction = 1 if str(step_mode).lower() in (
                "0", "up", "stepmode.up"
            ) else -1
            self.hass.async_create_task(
                self.async_rotate(direction, step_size or 10)
            )

    @callback
    def _handle_mqtt(self, msg):
        try:
            payload = json.loads(msg.payload)
        except (TypeError, ValueError):
            return
        if not isinstance(payload, dict):
            return

        action = payload.get("action")
        if isinstance(action, str):
            for index in range(1, 5):
                zone = f"button_{index}"
                if action == f"{zone}_press":
                    self._queue_click(zone)
                    return
                if action == f"{zone}_hold":
                    cancel = self._cancel_click.pop(zone, None)
                    if cancel:
                        cancel()
                    self.hass.async_create_task(self.async_hold(zone))
                    return

            if action.startswith("dial_rotate_"):
                direction = -1 if "_left_" in action else 1
                scale = 1 if action.endswith("_step") else 3 if action.endswith("_slow") else 7
                self.hass.async_create_task(self.async_rotate(direction, scale))
                return

            if action in ("brightness_step_up", "brightness_step_down"):
                direction = 1 if action.endswith("_up") else -1
                self.hass.async_create_task(self.async_rotate(direction, 10))

    def _queue_click(self, zone):
        old = self._cancel_click.pop(zone, None)
        if old:
            old()
            self.hass.async_create_task(
                self.async_select_zone(zone, double=True)
            )
            return

        self._cancel_click[zone] = async_call_later(
            self.hass, CLICK_DELAY, self._finish_click(zone)
        )

    def _finish_click(self, zone):
        @callback
        def finish(_now):
            self._cancel_click.pop(zone, None)
            self.hass.async_create_task(self.async_select_zone(zone, turn_on=True))
        return finish

    async def async_select_zone(self, zone, turn_on=False, double=False):
        self.active_zone = zone
        self.mode = MODE_COLOR if double else MODE_BRIGHTNESS
        self._arm_reset()
        self._notify()
        if turn_on or double:
            await self._turn_on(self.zones[zone].get("target", {}))

    async def async_hold(self, zone):
        self.active_zone = zone
        self.mode = MODE_BRIGHTNESS
        self._arm_reset()
        self._notify()

        services = self.zones[zone].get("hold_services", [])
        if isinstance(services, str):
            services = [item.strip() for item in services.split(",") if item.strip()]
        if not services:
            return

        index = self._hold_index.get(zone, 0) % len(services)
        self._hold_index[zone] = index + 1
        service = services[index]
        if "." not in service:
            _LOGGER.warning("Ignoring invalid hold service %s", service)
            return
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
                "light",
                "turn_on",
                {**target},
                blocking=False,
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

        try:
            step = max(1, min(int(amount), 100))
        except (TypeError, ValueError):
            step = 10

        if self.mode == MODE_BRIGHTNESS:
            await self.hass.services.async_call(
                "light",
                "turn_on",
                {
                    **target,
                    "brightness_step_pct": direction * step,
                },
                blocking=False,
            )
        else:
            await self._async_rotate_color(target, direction, step)

    async def _async_rotate_color(self, target, direction, step):
        """Adjust hue on the color-capable lights selected by a target."""
        selection = target_helpers.TargetSelection(target)
        referenced = target_helpers.async_extract_referenced_entity_ids(
            self.hass, selection
        )
        entity_ids = referenced.referenced | referenced.indirectly_referenced

        for entity_id in entity_ids:
            if not entity_id.startswith("light."):
                continue
            state = self.hass.states.get(entity_id)
            if state is None:
                continue

            attributes = state.attributes
            current_hs = attributes.get("hs_color")
            supported_modes = attributes.get("supported_color_modes") or set()
            if current_hs is None and not supported_modes.intersection(
                {"hs", "xy", "rgb", "rgbw", "rgbww"}
            ):
                continue

            current_hue, saturation = current_hs or (self._hue, 100)
            hue = (float(current_hue) + direction * max(2, step)) % 360
            await self.hass.services.async_call(
                "light",
                "turn_on",
                {
                    "entity_id": entity_id,
                    "hs_color": [hue, float(saturation)],
                },
                blocking=False,
            )
