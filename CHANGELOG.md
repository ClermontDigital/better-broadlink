# Changelog

## 0.1.7 (28 Dec 2026)

- **No change to the integration.** The automatic tests now use Home Assistant's own test package
  (`pytest-homeassistant`) in place of `pytest-homeassistant-custom-component`, which has been discontinued. They
  run against the current Home Assistant (2026.12) again, and the habluetooth pin is gone.
- The tests use broadlink-async 1.4.1, the version Home Assistant 2026.12 ships (was 1.2.1).

## 0.1.6 (21 Dec 2026)

- **No change to the integration.** The automatic tests now keep habluetooth below version 10. Version 10
  removed something Home Assistant's test tools patch before every test, so every test run failed.

## 0.1.5 (8 Dec 2026)

- New `better_broadlink.mark` action: sets an on/off pair's switch to on or off without sending anything, for when
  the device was changed with its own remote, so Home Assistant shows what it's really doing. With `is_on` left out
  the switch flips. The next turn on or turn off sends its code as before.

## 0.1.4 (22 Nov 2026)

- Asks for broadlink-async 1.2.1 or newer instead of exactly 1.2.1, so it follows Home Assistant's own Broadlink
  integration when that moves to a newer version of the library. Home Assistant's validator rejects an exact pin on a
  package it already depends on, and a later Home Assistant release would have clashed with it. Nothing else changes.

## 0.1.3 (18 Nov 2026)

- `cancel_recording` now stops only the wait for a press: the record action fails with "cancelled" instead of
  stopping whatever called it, so a script recording several buttons (with `continue_on_error`) skips to the next.
  It also works between the two presses of an on/off pair.

## 0.1.2 (18 Nov 2026)

- Moved to github.com/ClermontDigital/better-broadlink (the old address redirects). If you added the old address
  as a custom repository, add the new one.

## 0.1.1 (18 Nov 2026)

- The Recording sensor goes back to Idle a minute after a recording is recorded, heard nothing or is cancelled,
  so a dashboard banner keyed on it doesn't stay up.

## 0.1.0 (18 Nov 2026)

First release.

- Add a Broadlink universal remote by its address (the one Home Assistant's Broadlink integration has is offered).
- `better_broadlink.record`: one press becomes a button, two (on, off) a switch; waits 45 s a press, re-arming the
  remote every 10 s; a Recording sensor with the prompt and deadline for dashboards.
- `better_broadlink.add`, `send`, `forget` and `cancel_recording`.
- Diagnostics without the codes.
