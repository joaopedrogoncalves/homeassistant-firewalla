"""Pytest configuration and fixtures for Firewalla integration tests."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

# Constants (duplicated to avoid Home Assistant dependency in tests)
CONF_API_KEY = "api_key"
CONF_HOST = "host"
DOMAIN = "firewalla"


@pytest.fixture
def mock_aiohttp_session():
    """Mock aiohttp ClientSession."""
    session = MagicMock()
    return session


@pytest.fixture
def mock_config_entry():
    """Mock a config entry."""
    return MagicMock(
        data={
            CONF_HOST: "api.firewalla.com",
            CONF_API_KEY: "test_token_123",
        },
        entry_id="test_entry_id",
    )


@pytest.fixture
def mock_devices_response():
    """Mock devices API response."""
    return [
        {
            "gid": "device_123",
            "name": "Test Firewalla",
            "model": "gold",
            "version": "1.978",
            "online": True,
            "mode": "router",
            "license": "active",
            "publicIP": "192.0.2.1",
            "location": "Home",
            "deviceCount": 10,
            "ruleCount": 5,
            "alarmCount": 2,
        }
    ]


@pytest.fixture
def mock_rules_response():
    """Mock rules API response."""
    return [
        {
            "id": "rule_abc123",
            "gid": "device_123",
            "type": "block",
            "action": "block",
            "target": {
                "type": "category",
                "value": "social",
            },
            "scope": {
                "type": "network",
                "value": "all",
            },
            "status": "active",
            "paused": False,
            "disabled": False,
            "notes": "Block social media",
            "ts": 1640000000,
            "updateTs": 1640100000,
        },
        {
            "id": "rule_def456",
            "gid": "device_123",
            "type": "allow",
            "action": "allow",
            "target": {
                "type": "domain",
                "value": "example.com",
            },
            "scope": {
                "type": "group",
                "value": "group_123",
            },
            "status": "paused",
            "paused": True,
            "disabled": False,
            "notes": "",
            "ts": 1640000000,
            "updateTs": 1640100000,
        },
    ]


@pytest.fixture
def mock_network_devices_response():
    """Mock network devices API response."""
    return [
        {
            "mac": "AA:BB:CC:DD:EE:FF",
            "name": "Laptop",
            "vendor": "Apple",
            "ip": "192.168.1.100",
            "active": True,
            "group": {
                "id": "group_123",
                "name": "Family Devices",
            },
            "totalDownload": 1000000,
            "totalUpload": 500000,
        },
        {
            "mac": "11:22:33:44:55:66",
            "name": "Phone",
            "vendor": "Samsung",
            "ip": "192.168.1.101",
            "active": True,
            "group": {
                "id": "group_456",
                "name": "Guest Devices",
            },
            "totalDownload": 500000,
            "totalUpload": 250000,
        },
    ]


@pytest.fixture
def mock_alarms_response():
    """Mock alarms API response."""
    return [
        {
            "id": "alarm_123",
            "type": "vulnerability",
            "timestamp": 1640000000,
            "severity": "high",
            "device": "AA:BB:CC:DD:EE:FF",
        }
    ]


@pytest.fixture
async def mock_hass():
    """Mock Home Assistant instance."""
    hass = MagicMock()
    hass.data = {DOMAIN: {}}
    return hass
