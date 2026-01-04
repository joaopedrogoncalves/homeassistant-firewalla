"""Home Assistant integration for Firewalla devices.

This integration allows you to monitor and control your Firewalla firewall
devices through Home Assistant. It provides sensors for device counts, rule
counts, and alarms, as well as switches to control individual rules.

For more information about this integration, please visit:
https://github.com/joaopedrogoncalves/homeassistant-firewalla
"""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import Any, Dict, List

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    CONF_API_KEY,
    CONF_HOST,
    Platform,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .api import FirewallaAPI
from .const import (
    DEFAULT_SCAN_INTERVAL,
    DEVICE_GROUPS_CACHE_TTL,
    DOMAIN,
    FIREWALLA_COORDINATOR,
)
from .services import async_setup_services, async_unload_services

_LOGGER = logging.getLogger(__name__)

SCAN_INTERVAL = timedelta(seconds=DEFAULT_SCAN_INTERVAL)

CONFIG_SCHEMA = vol.Schema(
    {
        DOMAIN: vol.Schema(
            {
                vol.Required(CONF_HOST): cv.string,
                vol.Required(CONF_API_KEY): cv.string,
            }
        )
    },
    extra=vol.ALLOW_EXTRA,
)

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.SWITCH]


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up the Firewalla component from YAML configuration.

    Args:
        hass: Home Assistant instance
        config: Configuration dictionary

    Returns:
        True if setup was successful
    """
    hass.data.setdefault(DOMAIN, {})
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Firewalla from a config entry.

    Args:
        hass: Home Assistant instance
        entry: Config entry containing host and API key

    Returns:
        True if setup was successful

    Raises:
        ConfigEntryNotReady: If the API is not reachable or returns no devices
    """
    host = entry.data[CONF_HOST]
    api_key = entry.data[CONF_API_KEY]

    session = async_get_clientsession(hass)
    api = FirewallaAPI(session, host, api_key)

    # Test API connection
    try:
        devices = await api.get_devices()
        if not devices:
            raise ConfigEntryNotReady("No Firewalla devices found")
    except Exception as ex:
        raise ConfigEntryNotReady(f"Cannot connect to Firewalla API: {ex}") from ex

    coordinator = FirewallaDataUpdateCoordinator(hass, api)
    await coordinator.async_config_entry_first_refresh()

    hass.data[DOMAIN][entry.entry_id] = {
        FIREWALLA_COORDINATOR: coordinator,
    }

    # Register services
    await async_setup_services(hass, api, coordinator)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry.

    Args:
        hass: Home Assistant instance
        entry: Config entry to unload

    Returns:
        True if unload was successful
    """
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)
        # Unload services only if this was the last entry
        if not hass.data[DOMAIN]:
            await async_unload_services(hass)

    return unload_ok


class FirewallaDataUpdateCoordinator(DataUpdateCoordinator[Dict[str, Any]]):
    """Class to manage fetching Firewalla data.

    This coordinator fetches data from the Firewalla MSP API at regular intervals
    and makes it available to all entities. It handles parallel API requests for
    improved performance and caches device group information.

    Attributes:
        api: Firewalla API client
        devices: List of Firewalla devices (boxes)
        rules: List of all rules across all devices
        network_devices: List of network devices
        device_groups: Mapping of group IDs to group names
        _device_groups_cache_time: Timestamp of last device groups cache update
    """

    def __init__(self, hass: HomeAssistant, api: FirewallaAPI) -> None:
        """Initialize the coordinator.

        Args:
            hass: Home Assistant instance
            api: Firewalla API client
        """
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.api = api
        self.devices: List[Dict[str, Any]] = []
        self.rules: List[Dict[str, Any]] = []
        self.network_devices: List[Dict[str, Any]] = []
        self.device_groups: Dict[str, str] = {}
        self._device_groups_cache_time: float = 0

    async def _async_update_data(self) -> Dict[str, Any]:
        """Fetch data from Firewalla.

        This method fetches data from multiple API endpoints in parallel for
        improved performance. Device and rule data is required, while network
        device data is optional.

        Returns:
            Dictionary containing devices, rules, and optionally network devices

        Raises:
            UpdateFailed: If critical data (devices or rules) cannot be fetched
        """
        try:
            # Get devices first - this is critical for all other functionality
            devices = await self.api.get_devices()
            if not devices:
                raise UpdateFailed("Failed to fetch Firewalla devices")

            # Validate devices response
            if isinstance(devices, str):
                _LOGGER.error("Received unexpected string response for devices: %s", devices)
                raise UpdateFailed("Unexpected response format from API")

            self.devices = devices

            # Get device GIDs for parallel requests
            device_gids = [device.get("gid") for device in devices if device.get("gid")]

            if not device_gids:
                raise UpdateFailed("No valid device GIDs found")

            # Fetch rules and network devices in parallel for all devices
            rule_tasks = [self.api.get_rules(gid) for gid in device_gids]
            network_device_tasks = [self.api.get_network_devices(gid) for gid in device_gids]

            # Execute all tasks concurrently
            _LOGGER.debug("Fetching data for %d devices in parallel", len(device_gids))
            all_results = await asyncio.gather(
                *rule_tasks,
                *network_device_tasks,
                return_exceptions=True,
            )

            # Process rules (first half of results)
            all_rules: List[Dict[str, Any]] = []
            for i, result in enumerate(all_results[:len(rule_tasks)]):
                if isinstance(result, Exception):
                    _LOGGER.warning(
                        "Failed to fetch rules for device %s: %s",
                        device_gids[i],
                        result,
                    )
                    continue

                if isinstance(result, list):
                    all_rules.extend(result)
                else:
                    _LOGGER.error(
                        "Received unexpected format for rules from device %s: %s",
                        device_gids[i],
                        type(result),
                    )

            self.rules = all_rules
            _LOGGER.debug("Successfully retrieved %d rules", len(all_rules))

            # Initial data structure with critical components
            result: Dict[str, Any] = {
                "devices": devices,
                "rules": all_rules,
            }

            # Process network devices (second half of results) - optional
            try:
                all_network_devices: List[Dict[str, Any]] = []
                for i, net_result in enumerate(all_results[len(rule_tasks):]):
                    if isinstance(net_result, Exception):
                        _LOGGER.debug(
                            "Failed to fetch network devices for device %s: %s",
                            device_gids[i],
                            net_result,
                        )
                        continue

                    if isinstance(net_result, list):
                        all_network_devices.extend(net_result)

                self.network_devices = all_network_devices

                # Build/update device groups mapping (with caching)
                import time
                current_time = time.time()

                # Only rebuild device groups cache if expired or doesn't exist
                if (
                    not self.device_groups
                    or current_time - self._device_groups_cache_time > DEVICE_GROUPS_CACHE_TTL
                ):
                    self.device_groups = self._build_device_groups_map(all_network_devices)
                    self._device_groups_cache_time = current_time
                    _LOGGER.debug(
                        "Updated device groups cache with %d groups",
                        len(self.device_groups),
                    )

                # Add network device data to result
                result["network_devices"] = all_network_devices
                result["device_groups"] = self.device_groups

                _LOGGER.debug(
                    "Successfully retrieved %d network devices, %d groups",
                    len(all_network_devices),
                    len(self.device_groups),
                )

            except Exception as ex:
                _LOGGER.warning(
                    "Error processing network devices, continuing without them: %s",
                    ex,
                )
                # Don't re-raise - we want to continue even if network devices fail

            return result

        except Exception as ex:
            _LOGGER.error("Error updating Firewalla data: %s", ex)
            raise UpdateFailed(f"Error communicating with Firewalla API: {ex}") from ex

    @staticmethod
    def _build_device_groups_map(
        network_devices: List[Dict[str, Any]]
    ) -> Dict[str, str]:
        """Build a mapping of group IDs to group names from network devices.

        Args:
            network_devices: List of network device dictionaries

        Returns:
            Dictionary mapping group IDs to group names
        """
        device_groups = {}

        for device in network_devices:
            if "group" in device and isinstance(device["group"], dict):
                group_id = device["group"].get("id")
                group_name = device["group"].get("name")
                if group_id and group_name:
                    device_groups[group_id] = group_name

        return device_groups
