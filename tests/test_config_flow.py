"""Adding a remote."""
from unittest.mock import patch

from broadlink_async.exceptions import NetworkTimeoutError
from pytest_homeassistant.common import MockConfigEntry

from custom_components.better_broadlink.const import CONF_DEVTYPE, CONF_MAC, CONF_MODEL, DOMAIN
from homeassistant.config_entries import SOURCE_DHCP, SOURCE_USER, ConfigEntryState
from homeassistant.const import CONF_HOST
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

from .conftest import HOST, MAC, FakeRemote, make_entry

NEW_HOST = "192.168.1.61"


async def test_the_core_integrations_remote_is_offered(hass, remote):
    MockConfigEntry(domain="broadlink", data={CONF_HOST: HOST}).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    host = next(k for k in result["data_schema"].schema if k == CONF_HOST)
    assert host.default() == HOST


async def test_a_remote_is_added(hass, remote):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: f" {HOST} "})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "RainbowRemote"
    assert result["data"] == {CONF_HOST: HOST, CONF_MAC: MAC, CONF_DEVTYPE: 0x520B, CONF_MODEL: "RM4 pro"}
    assert result["result"].unique_id == MAC
    assert remote.auths >= 1 and remote.closed   # checked in the flow (and again when the entry sets up)


async def test_nothing_at_the_address(hass):
    with patch("custom_components.better_broadlink.config_flow.blk.hello",
               side_effect=NetworkTimeoutError(-4000, "Network timeout", "no answer")):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: "192.168.1.99"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_a_broadlink_that_cant_record_is_refused(hass, remote):
    plug = type("Plug", (), {"mac": remote.mac, "devtype": 0x7547, "model": "SP4", "name": "Plug",
                              "auth": remote.auth, "aclose": remote.aclose})()
    with patch("custom_components.better_broadlink.config_flow.blk.hello", return_value=plug):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: HOST})
    assert result["errors"] == {"base": "not_a_remote"}


async def test_the_same_remote_twice_is_refused(hass, remote):
    make_entry().add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: HOST})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


# A new address for a remote that's already set up


async def test_the_address_can_be_changed(hass, entry, remote):
    old_hub = entry.runtime_data
    result = await entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "reconfigure"
    host = next(k for k in result["data_schema"].schema if k == CONF_HOST)
    assert host.default() == HOST

    with patch("custom_components.better_broadlink.hub.blk.gendevice", return_value=remote) as gendevice:
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: f" {NEW_HOST} "})
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "reconfigure_successful"
    assert entry.data == {CONF_HOST: NEW_HOST, CONF_MAC: MAC, CONF_DEVTYPE: 0x520B, CONF_MODEL: "RM4 pro"}
    assert entry.state is ConfigEntryState.LOADED
    assert gendevice.call_count == 1 and gendevice.call_args.args[1] == (NEW_HOST, 80)   # reloaded once, there
    assert entry.runtime_data is not old_hub


async def test_another_broadlink_at_the_new_address_is_refused(hass, entry, remote):
    other = FakeRemote()
    other.mac = bytes.fromhex("e81656000001")
    result = await entry.start_reconfigure_flow(hass)
    with patch("custom_components.better_broadlink.config_flow.blk.hello", return_value=other):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: NEW_HOST})
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "reconfigure"
    assert result["errors"] == {"base": "another_device"}
    assert entry.data[CONF_HOST] == HOST and entry.unique_id == MAC


async def test_nothing_at_the_new_address(hass, entry, remote):
    hub = entry.runtime_data
    result = await entry.start_reconfigure_flow(hass)
    with patch("custom_components.better_broadlink.config_flow.blk.hello",
               side_effect=NetworkTimeoutError(-4000, "Network timeout", "no answer")):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_HOST: NEW_HOST})
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "reconfigure"
    assert result["errors"] == {"base": "cannot_connect"}
    host = next(k for k in result["data_schema"].schema if k == CONF_HOST)
    assert host.default() == NEW_HOST   # what was typed stays in the box
    assert entry.data[CONF_HOST] == HOST and entry.runtime_data is hub   # left alone


def lease(ip=NEW_HOST, mac=MAC):
    return DhcpServiceInfo(ip=ip, hostname="broadlink_rm4pro", macaddress=mac)


async def test_a_new_lease_moves_the_remote(hass, entry, remote):
    with patch("custom_components.better_broadlink.hub.blk.gendevice", return_value=remote) as gendevice:
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_DHCP}, data=lease())
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "already_configured"
    assert entry.data[CONF_HOST] == NEW_HOST and entry.state is ConfigEntryState.LOADED
    assert gendevice.call_count == 1 and gendevice.call_args.args[1] == (NEW_HOST, 80)


async def test_a_new_lease_brings_back_a_remote_that_setup_was_waiting_for(hass, remote):
    remote.offline = True   # it moved: nothing answers at the old address
    entry = make_entry()
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY

    remote.offline = False
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_DHCP}, data=lease())
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert entry.data[CONF_HOST] == NEW_HOST and entry.state is ConfigEntryState.LOADED


async def test_the_same_lease_again_changes_nothing(hass, entry, remote):
    hub = entry.runtime_data
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_DHCP}, data=lease(ip=HOST))
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert entry.runtime_data is hub


async def test_a_remote_set_up_by_host_name_keeps_it(hass, remote):
    entry = make_entry()
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_HOST: "rainbowremote.lan"})
    assert await hass.config_entries.async_setup(entry.entry_id)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_DHCP}, data=lease())
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "already_configured"
    assert entry.data[CONF_HOST] == "rainbowremote.lan"


async def test_a_broadlink_that_isnt_set_up_is_never_offered(hass, entry, remote):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_DHCP}, data=lease(mac="e81656000001"))
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "not_set_up"
    assert not hass.config_entries.flow.async_progress()
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1 and entry.data[CONF_HOST] == HOST
