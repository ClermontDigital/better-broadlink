"""Set up a Broadlink remote by its address."""
from __future__ import annotations

from ipaddress import ip_address
from typing import Any

import broadlink_async as blk
from broadlink_async.exceptions import BroadlinkException
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

from .const import CONF_DEVTYPE, CONF_MAC, CONF_MODEL, DOMAIN

CORE_DOMAIN = "broadlink"


class BetterBroadlinkConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ask for the remote's address (offering the ones Home Assistant's Broadlink integration already has)."""

    VERSION = 1

    async def _async_find(self, host: str) -> tuple[blk.Device | None, str | None]:
        """Look for a remote that can record infrared at an address: the device, or what went wrong."""
        try:
            device = await blk.hello(host, timeout=5)
        except (BroadlinkException, OSError):
            return None, "cannot_connect"
        try:
            if not hasattr(device, "capture"):
                return None, "not_a_remote"
            await device.auth()
        except (BroadlinkException, OSError):
            return None, "cannot_connect"
        finally:
            await device.aclose()
        return device, None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Find the remote, check it can record infrared, and add it."""
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            device, error = await self._async_find(host)
            if error:
                errors["base"] = error
            if device is not None:
                await self.async_set_unique_id(device.mac.hex())
                self._abort_if_unique_id_configured(updates={CONF_HOST: host})
                return self.async_create_entry(
                    title=user_input.get(CONF_NAME) or device.name or device.model or host,
                    data={CONF_HOST: host, CONF_MAC: device.mac.hex(), CONF_DEVTYPE: device.devtype, CONF_MODEL: device.model},
                )

        configured = {e.data.get(CONF_HOST) for e in self._async_current_entries()}
        suggested = next(
            (h for e in self.hass.config_entries.async_entries(CORE_DOMAIN) if (h := e.data.get(CONF_HOST)) not in configured),
            "",
        )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({
                vol.Required(CONF_HOST, default=(user_input or {}).get(CONF_HOST, suggested)): str,
                vol.Optional(CONF_NAME): str,
            }),
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Give a remote that's already set up a new address, once the same remote answers there."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            device, error = await self._async_find(host)
            if error:
                errors["base"] = error
            elif device.mac.hex() != entry.unique_id:
                errors["base"] = "another_device"
            else:
                return self.async_update_reload_and_abort(entry, data_updates={CONF_HOST: host})
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema({
                vol.Required(CONF_HOST, default=(user_input or entry.data)[CONF_HOST]): str,
            }),
            errors=errors,
            description_placeholders={"name": entry.title},
        )

    async def async_step_dhcp(self, discovery_info: DhcpServiceInfo) -> ConfigFlowResult:
        """The network gave a Broadlink an address: if it's a remote set up here, follow it. Never offers a new one."""
        await self.async_set_unique_id(discovery_info.macaddress.lower().replace(":", ""))
        entry = self.hass.config_entries.async_entry_for_domain_unique_id(DOMAIN, self.unique_id)
        if entry is None:
            return self.async_abort(reason="not_set_up")
        try:
            ip_address(entry.data[CONF_HOST])
        except ValueError:
            # Set up by host name, which follows the remote by itself: leave it. (This still loads an entry
            # that was waiting for the remote to turn up.)
            self._abort_if_unique_id_configured()
        self._abort_if_unique_id_configured(updates={CONF_HOST: discovery_info.ip})
        return self.async_abort(reason="already_configured")
