{
  "path": "/connector_76869538009648d5b282a4bb21c3d157/link_6b1706660ed081918895b928de6640ab/create_file",
  "args": {
    "repository_full_name": "belese/ha-hue-dimmer-tap",
    "path": "README.md",
    "content": "# Hue Dimmer Tap\n\nHome Assistant custom integration for the Philips Hue Tap Dial Switch.\n\n> **Work in progress:** the first public version is being developed. ZHA and Zigbee2MQTT support, configuration flow and runtime behavior are being validated against real device events. Do not treat this repository as a stable release yet.\n\n## Planned features\n\n- ZHA and Zigbee2MQTT support\n- Four configurable light zones and a default zone\n- Single press to select a zone; double press to select color mode\n- Hold actions configurable per button\n- Dial rotation for brightness, color or color temperature\n- Automatic return to the default zone after an adjustable timeout\n- One `select` entity for the active zone and one `sensor` for the dial mode\n- No Home Assistant helpers required\n\n## Installation\n\nOnce a release is published, install **Hue Dimmer Tap** through HACS:\n\n1. HACS → Integrations → ⋮ → Custom repositories\n2. Add `https://github.com/belese/ha-hue-dimmer-tap` as an Integration.\n3. Install **Hue Dimmer Tap** and restart Home Assistant.\n4. Add the integration from Settings → Devices & services.\n\nThere is no stable release yet.\n\n## Development\n\nThe integration lives in `custom_components/hue_tap_dial_controller`.\n",
    "message": "Add README.md"
  }
}
