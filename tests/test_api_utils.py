"""Tests for API utility functions."""
import pytest

from custom_components.firewalla.api_utils import (
    parse_devices_response,
    parse_network_devices_response,
    parse_rules_response,
    validate_device_data,
    validate_rule_data,
)


def test_parse_devices_response_valid():
    """Test parsing valid devices response."""
    data = [
        {
            "gid": "123",
            "name": "Firewalla",
            "model": "gold",
            "version": "1.0",
            "online": True,
        }
    ]
    result = parse_devices_response(data)
    assert len(result) == 1
    assert result[0]["gid"] == "123"


def test_parse_devices_response_missing_field():
    """Test parsing devices with missing required field."""
    data = [
        {
            "gid": "123",
            "name": "Firewalla",
            # Missing model, version, online
        }
    ]
    result = parse_devices_response(data)
    assert len(result) == 0  # Should be filtered out


def test_parse_devices_response_invalid_type():
    """Test parsing invalid devices response type."""
    data = "not a list"
    result = parse_devices_response(data)
    assert result == []


def test_parse_rules_response_list():
    """Test parsing rules response as a list."""
    data = [
        {"id": "rule1", "action": "block"},
        {"id": "rule2", "action": "allow"},
    ]
    result = parse_rules_response(data)
    assert len(result) == 2
    assert result[0]["id"] == "rule1"


def test_parse_rules_response_dict_with_rules_key():
    """Test parsing rules response with 'rules' key."""
    data = {
        "rules": [
            {"id": "rule1", "action": "block"},
            {"id": "rule2", "action": "allow"},
        ]
    }
    result = parse_rules_response(data)
    assert len(result) == 2


def test_parse_rules_response_missing_id():
    """Test parsing rules with missing ID field."""
    data = [
        {"action": "block"},  # Missing ID
    ]
    result = parse_rules_response(data)
    assert len(result) == 0  # Should be filtered out


def test_parse_network_devices_response_valid():
    """Test parsing valid network devices response."""
    data = [
        {
            "mac": "AA:BB:CC:DD:EE:FF",
            "name": "Laptop",
            "ip": "192.168.1.100",
        }
    ]
    result = parse_network_devices_response(data)
    assert len(result) == 1
    assert result[0]["mac"] == "AA:BB:CC:DD:EE:FF"


def test_parse_network_devices_response_missing_mac():
    """Test parsing network devices with missing MAC address."""
    data = [
        {
            "name": "Laptop",
            "ip": "192.168.1.100",
            # Missing mac
        }
    ]
    result = parse_network_devices_response(data)
    assert len(result) == 0  # Should be filtered out


def test_validate_device_data_valid():
    """Test validating valid device data."""
    device = {
        "gid": "123",
        "name": "Firewalla",
        "model": "gold",
        "version": "1.0",
        "online": True,
    }
    assert validate_device_data(device) is True


def test_validate_device_data_missing_field():
    """Test validating device data with missing field."""
    device = {
        "gid": "123",
        "name": "Firewalla",
        # Missing model, version, online
    }
    assert validate_device_data(device) is False


def test_validate_device_data_invalid_type():
    """Test validating invalid device data type."""
    assert validate_device_data("not a dict") is False


def test_validate_rule_data_valid():
    """Test validating valid rule data."""
    rule = {
        "id": "rule1",
        "action": "block",
    }
    assert validate_rule_data(rule) is True


def test_validate_rule_data_missing_id():
    """Test validating rule data with missing ID."""
    rule = {
        "action": "block",
    }
    assert validate_rule_data(rule) is False
