# Hue Dimmer Tap

Home Assistant custom integration for the **Philips Hue Tap Dial Switch** (RDM001/RDM002 family).

The integration provides four configurable light zones and a separate default target. It works without Home Assistant helpers.

## Features

- ZHA and Zigbee2MQTT event sources
- Four configurable button zones plus a default light target
- Single press: select the zone and turn its lights on
- Double press: select the zone and switch the dial to color mode
- Dial rotation: adjust brightness or hue, depending on the selected mode
- Hold: run a configurable service sequence (one service per hold, in order)
- Automatically return to the default target after an inactivity timeout (5 seconds by default)
- An Active zone select and a Dial mode sensor

Targets can be selected as lights/entities, areas, devices or labels in the Home Assistant options.

## Important protocol differences

**Zigbee2MQTT:** the integration listens to the configured device state topic and uses the Tap Dial `action` values documented by Zigbee2MQTT. Button hold actions are supported.

**ZHA:** button selection uses the Tap Dial scene IDs (1, 0, 5 and 4), and dial rotation uses the Level Control cluster step events. A double press is detected from two scene events close together. Current ZHA events do not identify which button generated a hold event, so per-button hold services cannot be supported reliably through ZHA; those are available with Zigbee2MQTT.

The exact events can vary with device firmware and Zigbee stack. If your device emits different events, open an issue with examples from Home Assistant's event listener.

## Installation

There is not yet a published stable release.

For manual HACS installation:

1. Open HACS → Integrations → ⋮ → Custom repositories.
2. Add `https://github.com/belese/ha-hue-dimmer-tap` and choose **Integration**.
3. Download **Hue Dimmer Tap** and restart Home Assistant.
4. Add it from Settings → Devices & services.

## Configuration

1. Choose **ZHA** or **Zigbee2MQTT** and select the ZHA device or enter the MQTT state topic.
2. Open the integration options.
3. Select the default lights, the target and name for each of the four buttons, and the reset timeout.
4. Optionally enter service names for each button's hold sequence, separated by commas (for example `scene.turn_on, script.goodnight`).

No helpers or YAML configuration are required.

## Development status

This is an initial implementation. It has not yet been tested against a physical Tap Dial on both ZHA and Zigbee2MQTT. Contributions and real event samples are welcome.
