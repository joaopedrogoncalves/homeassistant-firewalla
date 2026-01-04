# Firewalla Integration Architecture

This document describes the architecture and design of the Firewalla Home Assistant integration.

## Overview

The Firewalla integration allows Home Assistant to monitor and control Firewalla firewall devices through the Firewalla MSP (Managed Service Provider) API v2. It provides sensors, binary sensors, and switches for comprehensive device management.

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                      Home Assistant                          │
│  ┌───────────────────────────────────────────────────────┐  │
│  │              Config Entry (YAML/UI)                    │  │
│  └───────────────────────────────────────────────────────┘  │
│                           │                                  │
│                           ▼                                  │
│  ┌───────────────────────────────────────────────────────┐  │
│  │          FirewallaDataUpdateCoordinator               │  │
│  │  - Manages periodic data updates                      │  │
│  │  - Parallel API calls (asyncio.gather)                │  │
│  │  - Caches device groups (1 hour TTL)                  │  │
│  └───────────────────────────────────────────────────────┘  │
│                           │                                  │
│                           ▼                                  │
│  ┌───────────────────────────────────────────────────────┐  │
│  │              FirewallaAPI Client                       │  │
│  │  - HTTP requests with retry logic                     │  │
│  │  - Exponential backoff                                │  │
│  │  - Authentication & error handling                    │  │
│  └───────────────────────────────────────────────────────┘  │
│                           │                                  │
└───────────────────────────┼──────────────────────────────────┘
                            │
                            ▼
                    ┌───────────────┐
                    │  Firewalla    │
                    │   MSP API     │
                    │  (REST/JSON)  │
                    └───────────────┘
```

## Components

### 1. Configuration Flow (`config_flow.py`)

Handles the setup wizard for adding the integration:
- Validates MSP domain and API token
- Tests connection to the API
- Stores credentials securely

### 2. API Client (`api.py`)

The `FirewallaAPI` class provides methods to interact with the Firewalla MSP API:

**Key Features:**
- Retry logic with exponential backoff
- Timeout handling (default 30s)
- Rate limit detection and retry
- Custom exceptions for different error types
- Support for all major API endpoints

**Endpoints:**
- `GET /v2/boxes` - Get Firewalla devices
- `GET /v2/devices` - Get network devices
- `GET /v2/rules` - Get firewall rules (with filters)
- `GET /v2/alarms` - Get security alarms
- `POST /v2/rules/{id}/pause` - Pause a rule
- `POST /v2/rules/{id}/resume` - Resume a rule
- `PATCH /v2/boxes/{gid}/devices/{id}` - Update device name

### 3. Data Update Coordinator (`__init__.py`)

The `FirewallaDataUpdateCoordinator` manages data fetching:

**Update Cycle:**
1. Fetch devices (critical) - sequential
2. Fetch rules and network devices - parallel using `asyncio.gather`
3. Process and cache device groups (1 hour TTL)
4. Return consolidated data to entities

**Performance Optimizations:**
- Parallel API calls for multiple devices
- Device groups caching to reduce processing
- Graceful degradation (network devices are optional)

**Default Update Interval:** 60 seconds

### 4. Entities

#### Sensors (`sensor.py`)
Per Firewalla device:
- `sensor.firewalla_device_count` - Connected devices count
- `sensor.firewalla_rule_count` - Active rules count
- `sensor.firewalla_alarm_count` - Current alarms count

#### Binary Sensors (`binary_sensor.py`)
Per Firewalla device:
- `binary_sensor.firewalla_online` - Device online status

#### Switches (`switch.py`)
Per firewall rule:
- `switch.firewalla_rule_{id}` - Control rule pause/resume state
- Dynamic naming based on rule notes, target, or group
- Icons based on action type (allow, block, timelimit)

### 5. Services (`services.py`)

**Registered Services:**
- `firewalla.pause_rule` - Pause a specific rule by ID
- `firewalla.resume_rule` - Resume a paused rule by ID

**Service Call Example:**
```yaml
service: firewalla.pause_rule
data:
  rule_id: 75489c5b-e8e2-4ab8-b0f1-c2558be1e1d2
```

### 6. API Utilities (`api_utils.py`)

Response parsing and validation:
- `parse_devices_response()` - Validate device data
- `parse_rules_response()` - Handle various rule response formats
- `parse_network_devices_response()` - Validate network device data
- Required field validation for all data types

### 7. Exception Handling (`exceptions.py`)

Custom exception hierarchy:
```
FirewallaError (base)
├── FirewallaAPIError
│   ├── FirewallaAuthError (401)
│   ├── FirewallaRateLimitError (429)
│   └── FirewallaConnectionError (timeouts, network errors)
└── FirewallaValidationError
```

## Data Flow

### Entity Creation Flow

```
1. Config Entry Setup
   └─> Create FirewallaAPI client
   └─> Create Coordinator
   └─> First refresh (validate connection)
   └─> Setup platforms (sensor, binary_sensor, switch)

2. Platform Setup (e.g., switch.py)
   └─> Get coordinator data
   └─> Create mapping of devices
   └─> For each rule:
       └─> Create FirewallaRuleSwitch entity
       └─> Generate name and icon
       └─> Register with Home Assistant

3. Entity Updates
   └─> Coordinator triggers update (every 60s)
   └─> Entities pull latest data from coordinator
   └─> Update state and attributes
```

### Rule Control Flow

```
1. User toggles switch or calls service
   └─> async_turn_on() or async_turn_off()
   └─> API call to pause/resume endpoint
   └─> Update local state (optimistic)
   └─> Request coordinator refresh
   └─> Coordinator fetches latest data
   └─> All entities update from new data
```

## Error Handling Strategy

### Retry Logic

All API requests use retry logic:
- **Max retries:** 3 attempts
- **Backoff:** Exponential (2^attempt seconds)
- **Timeout:** 30 seconds per request
- **Rate limiting:** Respects Retry-After header

### Graceful Degradation

- Device and rule data is critical - failures raise `UpdateFailed`
- Network device data is optional - failures are logged but don't stop updates
- Individual rule operation failures don't affect coordinator updates

### Error Reporting

- API errors logged with full context
- Custom exceptions provide specific error information
- Validation errors log problematic data for debugging

## Configuration

### Constants (`const.py`)

**API Configuration:**
- `DEFAULT_TIMEOUT` = 30 seconds
- `DEFAULT_MAX_RETRIES` = 3
- `DEFAULT_RETRY_DELAY` = 2 seconds

**Update Intervals:**
- `DEFAULT_SCAN_INTERVAL` = 60 seconds
- `FAST_SCAN_INTERVAL` = 30 seconds (reserved for future use)
- `SLOW_SCAN_INTERVAL` = 300 seconds (reserved for future use)

**Caching:**
- `DEVICE_GROUPS_CACHE_TTL` = 3600 seconds (1 hour)

**Limits:**
- `MAX_DEVICES_PER_BOX` = 1000
- `MAX_RULES_PER_BOX` = 500

## Testing

### Test Structure

```
tests/
├── __init__.py
├── conftest.py              # Fixtures and test configuration
├── test_api.py              # API client tests
├── test_api_utils.py        # Utility function tests
├── test_switch_helpers.py   # Switch helper tests
└── fixtures/                # Test data and mocks
```

### Test Coverage Areas

1. **API Client Tests:**
   - Successful requests
   - Authentication errors
   - Rate limiting and retries
   - Timeout handling
   - All endpoint methods

2. **Validation Tests:**
   - Response parsing
   - Field validation
   - Error handling

3. **Helper Function Tests:**
   - Rule name generation
   - Icon selection
   - Data transformations

### Running Tests

```bash
pytest
pytest -v                    # Verbose output
pytest tests/test_api.py     # Specific test file
pytest -k "test_retry"       # Run tests matching pattern
```

## Performance Considerations

### Parallel API Calls

The coordinator uses `asyncio.gather()` to fetch data from multiple devices simultaneously:

```python
# Fetch rules for all devices in parallel
rule_tasks = [api.get_rules(gid) for gid in device_gids]
network_device_tasks = [api.get_network_devices(gid) for gid in device_gids]

all_results = await asyncio.gather(
    *rule_tasks,
    *network_device_tasks,
    return_exceptions=True,
)
```

**Benefits:**
- Reduces total update time significantly
- Scales well with multiple Firewalla devices
- Handles individual failures gracefully

### Caching Strategy

Device groups are cached for 1 hour:
- Reduces processing on every update
- Groups don't change frequently
- Cache invalidation based on time

### Memory Efficiency

- Only store necessary data in coordinator
- No duplication in entities (reference coordinator data)
- Validation filters out invalid/incomplete records

## Security

### Authentication

- API token stored securely in Home Assistant's config entry storage
- Token transmitted via HTTPS only
- Authorization header: `Authorization: Token {token}`

### Best Practices

- Never log sensitive data (API tokens)
- Validate all API responses before processing
- Use HTTPS for all API communication
- Follow principle of least privilege

## Future Enhancements

Potential improvements for future versions:

1. **Alarm Entities:** Create sensors/binary sensors for individual alarms
2. **Network Device Entities:** Track individual network devices as device_tracker entities
3. **Statistics Sensors:** Add bandwidth usage sensors
4. **Rule Creation:** Service to create new rules
5. **Webhook Support:** Real-time updates via webhooks
6. **Custom Update Intervals:** Per-entity update interval configuration
7. **Diagnostic Data:** Export diagnostic information for troubleshooting

## Dependencies

### Required
- `aiohttp` - Async HTTP client
- `voluptuous` - Configuration validation
- Home Assistant Core >= 2024.1.0

### Development/Testing
- `pytest` >= 7.0
- `pytest-asyncio` >= 0.21.0
- `pytest-homeassistant-custom-component`

## Contributing

When contributing to this integration:

1. Follow Home Assistant coding standards
2. Add tests for new functionality
3. Update this documentation for architectural changes
4. Ensure all tests pass
5. Use type hints
6. Add comprehensive docstrings

## Troubleshooting

### Enable Debug Logging

```yaml
logger:
  default: info
  logs:
    custom_components.firewalla: debug
```

### Common Issues

1. **No devices found:** Check API token permissions and MSP domain
2. **Frequent updates failing:** Check rate limits and network connectivity
3. **Entities not updating:** Check coordinator logs for API errors
4. **Missing rules:** Verify rules are not disabled in Firewalla

## Version History

- **0.2.0** - Major refactoring with improved error handling, testing, and performance
- **0.1.0** - Initial release

## References

- [Firewalla MSP API Documentation](https://docs.firewalla.net/)
- [Home Assistant Developer Documentation](https://developers.home-assistant.io/)
- [Integration GitHub Repository](https://github.com/joaopedrogoncalves/homeassistant-firewalla)
