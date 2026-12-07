"""Constants for Hue Dimmer Tap."""

from typing import Final

DOMAIN: Final = "hue_tap_dial_controller"

CONF_SOURCE: Final = "source"
CONF_DEVICE_ID: Final = "device_id"
CONF_MQTT_TOPIC: Final = "mqtt_topic"
CONF_DEFAULT_TARGET: Final = "default_target"
CONF_TIMEOUT: Final = "timeout"
CONF_ZONES: Final = "zones"

SOURCE_ZHA: Final = "zha"
SOURCE_Z2M: Final = "zigbee2mqtt"

MODE_BRIGHTNESS: Final = "brightness"
MODE_COLOR: Final = "color"

DEFAULT_TIMEOUT: Final = 5
DEFAULT_ZONES: Final = {
    "button_1": {"name": "Zone 1", "target": {}, "hold_services": []},
    "button_2": {"name": "Zone 2", "target": {}, "hold_services": []},
    "button_3": {"name": "Zone 3", "target": {}, "hold_services": []},
    "button_4": {"name": "Zone 4", "target": {}, "hold_services": []},
}
