"""Service handling for Firewalla integration."""
import logging

import voluptuous as vol

from homeassistant.core import HomeAssistant, ServiceCall
import homeassistant.helpers.config_validation as cv

from .api import FirewallaAPI
from .const import DOMAIN, SERVICE_PAUSE_RULE, SERVICE_RESUME_RULE

_LOGGER = logging.getLogger(__name__)

RULE_SERVICE_SCHEMA = vol.Schema({vol.Required("rule_id"): cv.string})


async def async_setup_services(
    hass: HomeAssistant,
    api: FirewallaAPI,
    coordinator,
) -> None:
    """Set up services for Firewalla integration.

    Args:
        hass: Home Assistant instance
        api: Firewalla API client
        coordinator: Data update coordinator

    Services registered:
        - firewalla.pause_rule: Pause a specific rule
        - firewalla.resume_rule: Resume a paused rule
    """

    async def handle_pause_rule(call: ServiceCall) -> None:
        """Handle pause rule service call.

        Args:
            call: Service call with rule_id parameter
        """
        rule_id = call.data.get("rule_id")
        if not rule_id:
            _LOGGER.error("No rule_id provided to pause_rule service")
            return

        _LOGGER.info("Pausing rule via service: %s", rule_id)
        success = await api.pause_rule(rule_id)

        if success:
            _LOGGER.info("Successfully paused rule: %s", rule_id)
            await coordinator.async_request_refresh()
        else:
            _LOGGER.error("Failed to pause rule: %s", rule_id)

    async def handle_resume_rule(call: ServiceCall) -> None:
        """Handle resume rule service call.

        Args:
            call: Service call with rule_id parameter
        """
        rule_id = call.data.get("rule_id")
        if not rule_id:
            _LOGGER.error("No rule_id provided to resume_rule service")
            return

        _LOGGER.info("Resuming rule via service: %s", rule_id)
        success = await api.resume_rule(rule_id)

        if success:
            _LOGGER.info("Successfully resumed rule: %s", rule_id)
            await coordinator.async_request_refresh()
        else:
            _LOGGER.error("Failed to resume rule: %s", rule_id)

    # Register the services
    hass.services.async_register(
        DOMAIN,
        SERVICE_PAUSE_RULE,
        handle_pause_rule,
        RULE_SERVICE_SCHEMA,
    )

    hass.services.async_register(
        DOMAIN,
        SERVICE_RESUME_RULE,
        handle_resume_rule,
        RULE_SERVICE_SCHEMA,
    )

    _LOGGER.info("Registered Firewalla services: %s, %s", SERVICE_PAUSE_RULE, SERVICE_RESUME_RULE)


async def async_unload_services(hass: HomeAssistant) -> None:
    """Unload Firewalla services.

    Args:
        hass: Home Assistant instance
    """
    hass.services.async_remove(DOMAIN, SERVICE_PAUSE_RULE)
    hass.services.async_remove(DOMAIN, SERVICE_RESUME_RULE)
    _LOGGER.info("Unloaded Firewalla services")
