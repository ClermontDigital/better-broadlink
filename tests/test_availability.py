"""The remote dropping off the network and coming back."""
import asyncio
from datetime import timedelta
import logging

import pytest
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.better_broadlink.const import CHECK_INTERVAL, CHECK_INTERVAL_OFFLINE, DOMAIN
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from .conftest import TURBO_ON, WAIT, b64, make_entry

BUTTON = "button.rainbowremote_aircon_display"
SENSOR = "sensor.rainbowremote_recording"


@pytest.fixture
async def button(hass, entry):
    await hass.services.async_call(DOMAIN, "add", {"name": "Aircon display", "codes": [b64(TURBO_ON)]}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(BUTTON).state != "unavailable"


async def later(hass, seconds):
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
    await hass.async_block_till_done(wait_background_tasks=True)
    await hass.async_block_till_done(wait_background_tasks=True)


def said(caplog, text):
    return sum(text in r.getMessage() for r in caplog.records)


async def test_a_send_that_gets_no_answer_makes_everything_unavailable(hass, entry, remote, button, caplog):
    caplog.set_level(logging.INFO)
    remote.offline = True
    for _ in range(2):
        with pytest.raises(HomeAssistantError, match="Couldn't send the code"):
            await hass.services.async_call(DOMAIN, "send", {"name": "Aircon display"}, blocking=True)
    assert hass.states.get(BUTTON).state == "unavailable"
    assert hass.states.get(SENSOR).state == "unavailable"
    assert said(caplog, "isn't answering") == 1   # once, not for every failed send

    remote.offline = False
    await hass.services.async_call(DOMAIN, "send", {"name": "Aircon display"}, blocking=True)
    assert hass.states.get(BUTTON).state != "unavailable"
    assert hass.states.get(SENSOR).state == "idle"
    assert remote.sent == [TURBO_ON]
    assert said(caplog, "answering again") == 1


async def test_a_check_now_and_then_notices_it_gone_and_back(hass, entry, remote, button, caplog):
    caplog.set_level(logging.INFO)
    await later(hass, CHECK_INTERVAL + 1)
    assert remote.hellos == 1 and hass.states.get(BUTTON).state != "unavailable"

    remote.offline = True
    await later(hass, CHECK_INTERVAL + 1)
    assert hass.states.get(BUTTON).state == "unavailable"
    await later(hass, CHECK_INTERVAL_OFFLINE + 1)   # still gone: looked again sooner, said nothing more
    assert remote.hellos == 3 and said(caplog, "isn't answering") == 1

    remote.offline = False
    await later(hass, CHECK_INTERVAL_OFFLINE + 1)
    assert hass.states.get(BUTTON).state != "unavailable"
    assert said(caplog, "answering again") == 1


async def test_an_error_from_the_remote_itself_leaves_it_available(hass, entry, remote, button):
    from broadlink_async.exceptions import StorageError

    remote.fail_next_send_with = StorageError(-5, "Storage error", "full")
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(DOMAIN, "send", {"name": "Aircon display"}, blocking=True)
    assert hass.states.get(BUTTON).state != "unavailable"


async def test_no_check_while_recording(hass, entry, remote):
    remote.heard = [WAIT]
    task = hass.async_create_task(
        hass.services.async_call(DOMAIN, "record", {"name": "Aircon turbo"}, blocking=True))
    await asyncio.sleep(0.05)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=CHECK_INTERVAL + 1))
    await asyncio.sleep(0.05)
    assert remote.hellos == 0

    entry.runtime_data.async_cancel_recording()
    with pytest.raises(HomeAssistantError, match="cancelled"):
        await task
    await later(hass, 2 * CHECK_INTERVAL + 2)   # put off, not dropped
    assert remote.hellos == 1


async def test_setup_waits_while_the_remote_is_down(hass, remote):
    remote.offline = True
    entry = make_entry()
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert remote.closed and hass.states.get(SENSOR) is None

    remote.offline = False
    await later(hass, 10)
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(SENSOR).state == "idle"


async def test_unloading_stops_a_recording(hass, entry, remote):
    remote.heard = [WAIT]
    task = hass.async_create_task(
        hass.services.async_call(DOMAIN, "record", {"name": "Aircon turbo"}, blocking=True))
    await asyncio.sleep(0.05)
    assert hass.states.get(SENSOR).state == "waiting"

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert entry.state is ConfigEntryState.NOT_LOADED and remote.closed

    await later(hass, CHECK_INTERVAL + 1)
    assert remote.hellos == 0   # nothing left running
