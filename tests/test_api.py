"""Tests for the Firewalla API client."""
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest

from custom_components.firewalla.api import FirewallaAPI
from custom_components.firewalla.exceptions import (
    FirewallaAPIError,
    FirewallaAuthError,
    FirewallaConnectionError,
    FirewallaRateLimitError,
)


@pytest.fixture
def api_client():
    """Create a test API client."""
    session = AsyncMock(spec=aiohttp.ClientSession)
    return FirewallaAPI(session, "api.firewalla.com", "test_token")


@pytest.mark.asyncio
async def test_get_devices_success(api_client, mock_devices_response):
    """Test successful device retrieval."""
    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.json = AsyncMock(return_value=mock_devices_response)
    mock_response.text = AsyncMock(return_value="")
    mock_response.__aenter__ = AsyncMock(return_value=mock_response)
    mock_response.__aexit__ = AsyncMock(return_value=None)

    api_client.session.request = MagicMock(return_value=mock_response)

    devices = await api_client.get_devices()

    assert len(devices) == 1
    assert devices[0]["gid"] == "device_123"
    assert devices[0]["name"] == "Test Firewalla"


@pytest.mark.asyncio
async def test_get_devices_auth_error(api_client):
    """Test authentication error handling."""
    mock_response = AsyncMock()
    mock_response.status = 401
    mock_response.text = AsyncMock(return_value="Unauthorized")
    mock_response.__aenter__ = AsyncMock(return_value=mock_response)
    mock_response.__aexit__ = AsyncMock(return_value=None)

    api_client.session.request = MagicMock(return_value=mock_response)

    devices = await api_client.get_devices()
    assert devices == []


@pytest.mark.asyncio
async def test_get_rules_with_filters(api_client, mock_rules_response):
    """Test rule retrieval with filters."""
    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.json = AsyncMock(return_value=mock_rules_response)
    mock_response.text = AsyncMock(return_value="")
    mock_response.__aenter__ = AsyncMock(return_value=mock_response)
    mock_response.__aexit__ = AsyncMock(return_value=None)

    api_client.session.request = MagicMock(return_value=mock_response)

    rules = await api_client.get_rules(
        device_gid="device_123",
        status="active",
        action="block",
    )

    assert len(rules) == 2
    api_client.session.request.assert_called_once()


@pytest.mark.asyncio
async def test_pause_rule_success(api_client):
    """Test successful rule pause."""
    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.json = AsyncMock(return_value={})
    mock_response.text = AsyncMock(return_value="")
    mock_response.__aenter__ = AsyncMock(return_value=mock_response)
    mock_response.__aexit__ = AsyncMock(return_value=None)

    api_client.session.request = MagicMock(return_value=mock_response)

    result = await api_client.pause_rule("rule_abc123")
    assert result is True


@pytest.mark.asyncio
async def test_resume_rule_success(api_client):
    """Test successful rule resume."""
    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.json = AsyncMock(return_value={})
    mock_response.text = AsyncMock(return_value="")
    mock_response.__aenter__ = AsyncMock(return_value=mock_response)
    mock_response.__aexit__ = AsyncMock(return_value=None)

    api_client.session.request = MagicMock(return_value=mock_response)

    result = await api_client.resume_rule("rule_abc123")
    assert result is True


@pytest.mark.asyncio
async def test_rate_limit_retry(api_client):
    """Test rate limit handling with retry."""
    # First call returns rate limit, second succeeds
    mock_response_429 = AsyncMock()
    mock_response_429.status = 429
    mock_response_429.headers = {"Retry-After": "1"}
    mock_response_429.text = AsyncMock(return_value="Rate limited")
    mock_response_429.__aenter__ = AsyncMock(return_value=mock_response_429)
    mock_response_429.__aexit__ = AsyncMock(return_value=None)

    mock_response_200 = AsyncMock()
    mock_response_200.status = 200
    mock_response_200.json = AsyncMock(return_value=[])
    mock_response_200.text = AsyncMock(return_value="")
    mock_response_200.__aenter__ = AsyncMock(return_value=mock_response_200)
    mock_response_200.__aexit__ = AsyncMock(return_value=None)

    api_client.session.request = MagicMock(
        side_effect=[mock_response_429, mock_response_200]
    )

    # Override sleep to speed up test
    with patch("asyncio.sleep", return_value=None):
        devices = await api_client.get_devices()

    assert devices == []
    assert api_client.session.request.call_count == 2


@pytest.mark.asyncio
async def test_timeout_retry(api_client):
    """Test timeout handling with retry."""
    # First call times out, second succeeds
    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.json = AsyncMock(return_value=[])
    mock_response.text = AsyncMock(return_value="")
    mock_response.__aenter__ = AsyncMock(return_value=mock_response)
    mock_response.__aexit__ = AsyncMock(return_value=None)

    api_client.session.request = MagicMock(
        side_effect=[asyncio.TimeoutError(), mock_response]
    )

    # Override sleep to speed up test
    with patch("asyncio.sleep", return_value=None):
        devices = await api_client.get_devices()

    assert devices == []
    assert api_client.session.request.call_count == 2


@pytest.mark.asyncio
async def test_update_device_name_success(api_client):
    """Test successful device name update."""
    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.json = AsyncMock(return_value={})
    mock_response.text = AsyncMock(return_value="")
    mock_response.__aenter__ = AsyncMock(return_value=mock_response)
    mock_response.__aexit__ = AsyncMock(return_value=None)

    api_client.session.request = MagicMock(return_value=mock_response)

    result = await api_client.update_device_name(
        "box_123",
        "AA:BB:CC:DD:EE:FF",
        "New Device Name",
    )

    assert result is True
    api_client.session.request.assert_called_once()


@pytest.mark.asyncio
async def test_get_alarms(api_client, mock_alarms_response):
    """Test alarm retrieval."""
    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.json = AsyncMock(return_value=mock_alarms_response)
    mock_response.text = AsyncMock(return_value="")
    mock_response.__aenter__ = AsyncMock(return_value=mock_response)
    mock_response.__aexit__ = AsyncMock(return_value=None)

    api_client.session.request = MagicMock(return_value=mock_response)

    alarms = await api_client.get_alarms("device_123")

    assert len(alarms) == 1
    assert alarms[0]["type"] == "vulnerability"
