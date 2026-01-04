"""Utility functions for Firewalla API response parsing and validation."""
import logging
from typing import Any, Dict, List, Optional, Set

_LOGGER = logging.getLogger(__name__)

# Required fields for validation
REQUIRED_DEVICE_FIELDS: Set[str] = {"gid", "name", "model", "version", "online"}
REQUIRED_RULE_FIELDS: Set[str] = {"id"}
REQUIRED_NETWORK_DEVICE_FIELDS: Set[str] = {"mac"}


def parse_devices_response(data: Any) -> List[Dict[str, Any]]:
    """Parse and validate API response for devices into a standardized format.

    Args:
        data: The raw response data from the API

    Returns:
        A list of validated device dictionaries

    Example:
        >>> data = [{"gid": "123", "name": "Firewalla", ...}]
        >>> devices = parse_devices_response(data)
        >>> print(len(devices))
        1
    """
    if not isinstance(data, list):
        _LOGGER.error("Expected list of devices but got: %s", type(data))
        return []

    validated_devices = []
    for device in data:
        if not isinstance(device, dict):
            _LOGGER.warning("Skipping invalid device: %s", device)
            continue

        # Validate required fields
        missing_fields = REQUIRED_DEVICE_FIELDS - set(device.keys())
        if missing_fields:
            _LOGGER.warning(
                "Device %s missing required fields: %s",
                device.get("gid", "unknown"),
                missing_fields,
            )
            continue

        validated_devices.append(device)

    _LOGGER.debug("Validated %d/%d devices", len(validated_devices), len(data))
    return validated_devices


def parse_network_devices_response(data: Any) -> List[Dict[str, Any]]:
    """Parse and validate API response for network devices into a standardized format.

    Args:
        data: The raw response data from the API

    Returns:
        A list of validated network device dictionaries

    Example:
        >>> data = [{"mac": "AA:BB:CC:DD:EE:FF", "name": "Laptop", ...}]
        >>> devices = parse_network_devices_response(data)
        >>> print(len(devices))
        1
    """
    # Ensure we have a list
    if not isinstance(data, list):
        _LOGGER.error("Expected list of network devices but got: %s", type(data))
        return []

    validated_devices = []
    for device in data:
        if not isinstance(device, dict):
            _LOGGER.warning("Skipping invalid network device: %s", device)
            continue

        # Validate required fields
        missing_fields = REQUIRED_NETWORK_DEVICE_FIELDS - set(device.keys())
        if missing_fields:
            _LOGGER.warning(
                "Network device %s missing required fields: %s",
                device.get("mac", "unknown"),
                missing_fields,
            )
            continue

        validated_devices.append(device)

    device_count = len(validated_devices)
    _LOGGER.debug("Validated %d/%d network devices", device_count, len(data))

    # Log a sample for debugging (first device only)
    if validated_devices:
        _LOGGER.debug("Sample network device: %s", validated_devices[0])

    return validated_devices


def parse_rules_response(data: Any) -> List[Dict[str, Any]]:
    """Parse and validate API response for rules into a standardized format.

    This utility function handles various response formats from the Firewalla API
    and converts them into a consistent list of rule dictionaries.

    Args:
        data: The raw response data from the API

    Returns:
        A list of validated rule dictionaries

    Example:
        >>> data = {"rules": [{"id": "rule1", "action": "block"}]}
        >>> rules = parse_rules_response(data)
        >>> print(len(rules))
        1
    """
    rules = _extract_rules_from_response(data)

    # Validate rules
    validated_rules = []
    for rule in rules:
        if not isinstance(rule, dict):
            _LOGGER.warning("Skipping invalid rule: %s", rule)
            continue

        # Validate required fields
        missing_fields = REQUIRED_RULE_FIELDS - set(rule.keys())
        if missing_fields:
            _LOGGER.warning(
                "Rule missing required fields: %s. Rule data: %s",
                missing_fields,
                rule,
            )
            continue

        validated_rules.append(rule)

    _LOGGER.debug("Validated %d/%d rules", len(validated_rules), len(rules))
    return validated_rules


def _extract_rules_from_response(data: Any) -> List[Dict[str, Any]]:
    """Extract rules list from various response formats.

    Args:
        data: The raw response data

    Returns:
        A list of rule dictionaries (may be empty)
    """
    # If it's already a list, use it directly
    if isinstance(data, list):
        return data

    # If it's a dictionary, try to find the rules
    if isinstance(data, dict):
        # Log structure for debugging
        _LOGGER.debug("Dictionary keys in rules response: %s", list(data.keys()))

        # Try common wrapper keys
        for key in ["rules", "data", "items", "results"]:
            if key in data and isinstance(data[key], list):
                _LOGGER.debug("Found rules under key '%s'", key)
                return data[key]

        # Try to find any list value
        for key, value in data.items():
            if isinstance(value, list) and value and isinstance(value[0], dict):
                _LOGGER.debug("Using list value from key '%s' as rules", key)
                return value

        # Try to convert dictionary entries to rules
        rules = _convert_dict_to_rules(data)
        if rules:
            return rules

        # Last resort: treat whole dict as a single rule if it has rule-like fields
        if _is_rule_like(data):
            _LOGGER.debug("Treating whole dictionary as a single rule")
            # Ensure the rule has an ID
            if "id" not in data and "gid" in data:
                rule_copy = data.copy()
                rule_copy["id"] = f"rule_{data['gid']}"
                return [rule_copy]
            return [data]

        _LOGGER.error("Could not extract rules from dictionary: %s", list(data.keys()))
        return []

    _LOGGER.error("Unexpected rules data format: %s", type(data))
    return []


def _convert_dict_to_rules(data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Try to convert a dictionary to a list of rules.

    Args:
        data: Dictionary that might contain rule entries

    Returns:
        List of rule dictionaries, or empty list if conversion fails
    """
    rules = []

    for key, value in data.items():
        # If the value is a dict with an ID, it might be a rule
        if isinstance(value, dict) and "id" in value:
            rules.append(value)
        # If the key looks like a rule ID and value is a dict
        elif key.startswith("rule_") and isinstance(value, dict):
            rule = value.copy()
            rule["id"] = key
            rules.append(rule)

    if rules:
        _LOGGER.debug("Converted %d dictionary entries to rules", len(rules))

    return rules


def _is_rule_like(data: Dict[str, Any]) -> bool:
    """Check if a dictionary looks like a rule.

    Args:
        data: Dictionary to check

    Returns:
        True if the dictionary has rule-like fields
    """
    rule_fields = {"id", "target", "action", "type", "scope"}
    return bool(rule_fields.intersection(data.keys()))


def validate_device_data(device: Dict[str, Any]) -> bool:
    """Validate that a device has all required fields.

    Args:
        device: Device dictionary to validate

    Returns:
        True if valid, False otherwise
    """
    if not isinstance(device, dict):
        return False

    return all(field in device for field in REQUIRED_DEVICE_FIELDS)


def validate_rule_data(rule: Dict[str, Any]) -> bool:
    """Validate that a rule has all required fields.

    Args:
        rule: Rule dictionary to validate

    Returns:
        True if valid, False otherwise
    """
    if not isinstance(rule, dict):
        return False

    return all(field in rule for field in REQUIRED_RULE_FIELDS)
