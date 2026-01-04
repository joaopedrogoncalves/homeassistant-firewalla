"""Firewalla API client.

This client provides methods to interact with Firewalla devices through
the MSP (Managed Service Provider) API v2. It handles authentication,
request/response processing, error handling, and retries.
"""
import asyncio
import logging
from typing import Any, Dict, List, Optional

import aiohttp

from .api_utils import (
    parse_devices_response,
    parse_network_devices_response,
    parse_rules_response,
)
from .const import (
    DEFAULT_MAX_RETRIES,
    DEFAULT_RETRY_DELAY,
    DEFAULT_TIMEOUT,
)
from .exceptions import (
    FirewallaAPIError,
    FirewallaAuthError,
    FirewallaConnectionError,
    FirewallaRateLimitError,
)
from .logger import log_api_error, log_exception

_LOGGER = logging.getLogger(__name__)


class FirewallaAPI:
    """Client for interacting with the Firewalla MSP API.

    This client provides methods to interact with Firewalla devices through
    the MSP (Managed Service Provider) API v2. It handles authentication,
    request/response processing, and error handling.

    Attributes:
        session: aiohttp client session for HTTP requests
        host: MSP domain (e.g., 'api.firewalla.com')
        api_key: Personal access token for authentication
        base_url: Full base URL for API requests
        headers: HTTP headers including authentication
        timeout: Timeout configuration for requests
        max_retries: Maximum number of retry attempts
        retry_delay: Base delay between retries (exponential backoff)

    Example:
        >>> session = aiohttp.ClientSession()
        >>> api = FirewallaAPI(session, "api.firewalla.com", "your_token")
        >>> devices = await api.get_devices()
    """

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        api_key: str,
        timeout: int = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        retry_delay: int = DEFAULT_RETRY_DELAY,
    ):
        """Initialize the API client.

        Args:
            session: The aiohttp client session
            host: The Firewalla MSP domain (e.g., 'api.firewalla.com')
            api_key: Personal access token for authentication
            timeout: Request timeout in seconds (default: 30)
            max_retries: Maximum number of retry attempts (default: 3)
            retry_delay: Base delay between retries in seconds (default: 2)
        """
        self.session = session
        self.host = host
        self.api_key = api_key
        self.base_url = f"https://{host}"
        self.headers = {"Authorization": f"Token {api_key}"}
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self.max_retries = max_retries
        self.retry_delay = retry_delay

    async def _make_request(
        self,
        method: str,
        endpoint: str,
        **kwargs: Any,
    ) -> Any:
        """Make an HTTP request with retry logic and error handling.

        Args:
            method: HTTP method (GET, POST, PATCH, etc.)
            endpoint: API endpoint path
            **kwargs: Additional arguments to pass to the request

        Returns:
            Parsed JSON response data

        Raises:
            FirewallaAuthError: Authentication failed
            FirewallaRateLimitError: Rate limit exceeded
            FirewallaConnectionError: Connection failed
            FirewallaAPIError: Other API errors
        """
        url = f"{self.base_url}{endpoint}"

        for attempt in range(self.max_retries):
            try:
                async with self.session.request(
                    method,
                    url,
                    headers=self.headers,
                    timeout=self.timeout,
                    **kwargs,
                ) as response:
                    response_text = await response.text()

                    # Handle authentication errors
                    if response.status == 401:
                        raise FirewallaAuthError("Invalid API token")

                    # Handle rate limiting
                    elif response.status == 429:
                        retry_after = int(response.headers.get("Retry-After", 60))
                        if attempt < self.max_retries - 1:
                            _LOGGER.warning(
                                "Rate limit exceeded, retrying after %d seconds",
                                retry_after,
                            )
                            await asyncio.sleep(retry_after)
                            continue
                        raise FirewallaRateLimitError(
                            f"Rate limit exceeded. Retry after {retry_after}s"
                        )

                    # Handle other error status codes
                    elif response.status != 200:
                        log_api_error(_LOGGER, endpoint, response.status, response_text)
                        raise FirewallaAPIError(
                            f"API request failed with status {response.status}: {response_text}"
                        )

                    # Success - parse and return JSON
                    try:
                        return await response.json()
                    except Exception as json_ex:
                        # Some endpoints return 200 with non-JSON responses
                        _LOGGER.debug(
                            "Could not parse JSON response for %s: %s",
                            endpoint,
                            json_ex,
                        )
                        return {}

            except aiohttp.ClientError as ex:
                if attempt < self.max_retries - 1:
                    delay = self.retry_delay * (2 ** attempt)
                    _LOGGER.warning(
                        "Request to %s failed (attempt %d/%d), retrying in %ds: %s",
                        endpoint,
                        attempt + 1,
                        self.max_retries,
                        delay,
                        ex,
                    )
                    await asyncio.sleep(delay)
                    continue
                raise FirewallaConnectionError(
                    f"Failed to connect to Firewalla API: {ex}"
                ) from ex

            except asyncio.TimeoutError as ex:
                if attempt < self.max_retries - 1:
                    delay = self.retry_delay * (2 ** attempt)
                    _LOGGER.warning(
                        "Request to %s timed out (attempt %d/%d), retrying in %ds",
                        endpoint,
                        attempt + 1,
                        self.max_retries,
                        delay,
                    )
                    await asyncio.sleep(delay)
                    continue
                raise FirewallaConnectionError(
                    f"Request to {endpoint} timed out"
                ) from ex

        # Should not reach here, but just in case
        raise FirewallaAPIError(f"Request to {endpoint} failed after {self.max_retries} attempts")

    async def get_devices(self) -> List[Dict[str, Any]]:
        """Get Firewalla devices (boxes).

        Returns:
            List of device dictionaries containing device information.
            Returns empty list if the request fails.

        Example:
            >>> devices = await api.get_devices()
            >>> for device in devices:
            ...     print(device['name'], device['model'])
        """
        endpoint = "/v2/boxes"
        try:
            data = await self._make_request("GET", endpoint)
            _LOGGER.debug("Devices API response received")
            return parse_devices_response(data)
        except Exception as ex:
            log_exception(_LOGGER, "Failed to get Firewalla devices", ex)
            return []

    async def get_network_devices(
        self,
        device_gid: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Get network devices from Firewalla.

        A device is the basic unit that most of Firewalla's feature set,
        including monitoring, alarms, and traffic filtering, is built with.

        Args:
            device_gid: Optional Firewalla box GID to filter devices

        Returns:
            List of network device dictionaries.
            Returns empty list if the request fails.

        Example:
            >>> devices = await api.get_network_devices("box123")
            >>> for device in devices:
            ...     print(device['name'], device['mac'])
        """
        endpoint = "/v2/devices"
        params = {}
        if device_gid:
            params["gid"] = device_gid

        _LOGGER.debug("Fetching network devices with params: %s", params)

        try:
            data = await self._make_request("GET", endpoint, params=params)
            return parse_network_devices_response(data)
        except Exception as ex:
            log_exception(_LOGGER, "Failed to get network devices", ex)
            return []

    async def get_rules(
        self,
        device_gid: Optional[str] = None,
        status: Optional[str] = None,
        action: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Get rules from Firewalla.

        Args:
            device_gid: Optional Firewalla box GID to filter rules
            status: Optional status filter ("active" or "paused")
            action: Optional action filter ("allow", "block", etc.)

        Returns:
            List of rule dictionaries.
            Returns empty list if the request fails.

        Example:
            >>> rules = await api.get_rules(device_gid="box123", status="active")
            >>> for rule in rules:
            ...     print(rule['id'], rule['action'])
        """
        endpoint = "/v2/rules"
        params = {}

        if device_gid:
            params["gid"] = device_gid
        if status:
            params["status"] = status
        if action:
            params["action"] = action

        try:
            data = await self._make_request("GET", endpoint, params=params)
            _LOGGER.debug("Rules API response for device %s", device_gid)
            return parse_rules_response(data)
        except Exception as ex:
            log_exception(_LOGGER, "Failed to get rules", ex)
            return []

    async def get_alarms(
        self,
        device_gid: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Get alarms from Firewalla.

        Args:
            device_gid: Optional Firewalla box GID to filter alarms

        Returns:
            List of alarm dictionaries.
            Returns empty list if the request fails.

        Example:
            >>> alarms = await api.get_alarms("box123")
            >>> for alarm in alarms:
            ...     print(alarm['type'], alarm['timestamp'])
        """
        endpoint = "/v2/alarms"
        params = {}

        if device_gid:
            params["gid"] = device_gid

        try:
            data = await self._make_request("GET", endpoint, params=params)
            _LOGGER.debug("Alarms API response for device %s", device_gid)

            # Parse alarms response (similar to rules)
            if isinstance(data, list):
                return data
            elif isinstance(data, dict):
                # Try common keys
                for key in ["alarms", "data", "items", "results"]:
                    if key in data and isinstance(data[key], list):
                        return data[key]

            return []
        except Exception as ex:
            log_exception(_LOGGER, "Failed to get alarms", ex)
            return []

    async def _rule_operation(self, rule_id: str, operation: str) -> bool:
        """Execute a rule operation (pause or resume).

        Args:
            rule_id: The ID of the rule to operate on
            operation: The operation to perform ("pause" or "resume")

        Returns:
            True if the operation succeeded, False otherwise
        """
        endpoint = f"/v2/rules/{rule_id}/{operation}"

        try:
            await self._make_request("POST", endpoint)
            _LOGGER.debug("Successfully %sd rule: %s", operation, rule_id)
            return True
        except Exception as ex:
            log_exception(_LOGGER, f"Failed to {operation} rule {rule_id}", ex)
            return False

    async def pause_rule(self, rule_id: str) -> bool:
        """Pause a Firewalla rule.

        Args:
            rule_id: The ID of the rule to pause

        Returns:
            True if the rule was paused successfully, False otherwise

        Example:
            >>> success = await api.pause_rule("rule_abc123")
            >>> if success:
            ...     print("Rule paused")
        """
        return await self._rule_operation(rule_id, "pause")

    async def resume_rule(self, rule_id: str) -> bool:
        """Resume a paused Firewalla rule.

        Args:
            rule_id: The ID of the rule to resume

        Returns:
            True if the rule was resumed successfully, False otherwise

        Example:
            >>> success = await api.resume_rule("rule_abc123")
            >>> if success:
            ...     print("Rule resumed")
        """
        return await self._rule_operation(rule_id, "resume")

    async def update_device_name(
        self,
        box_gid: str,
        device_id: str,
        new_name: str,
    ) -> bool:
        """Update a network device's name.

        Args:
            box_gid: The Firewalla box GID
            device_id: The device MAC address
            new_name: New name for the device

        Returns:
            True if the name was updated successfully, False otherwise

        Example:
            >>> success = await api.update_device_name(
            ...     "box123",
            ...     "AA:BB:CC:DD:EE:FF",
            ...     "My Laptop"
            ... )
        """
        endpoint = f"/v2/boxes/{box_gid}/devices/{device_id}"
        payload = {"name": new_name}

        try:
            await self._make_request("PATCH", endpoint, json=payload)
            _LOGGER.debug("Successfully updated device %s name to '%s'", device_id, new_name)
            return True
        except Exception as ex:
            log_exception(_LOGGER, f"Failed to update device {device_id}", ex)
            return False
