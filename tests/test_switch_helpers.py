"""Tests for switch helper functions."""
import pytest

from custom_components.firewalla.switch_helpers import (
    generate_rule_name,
    get_rule_icon,
)


def test_generate_rule_name_with_notes():
    """Test rule name generation with notes."""
    rule = {
        "notes": "Block social media",
        "target": {"type": "category", "value": "social"},
    }
    device_info = {"name": "Firewalla"}
    device_groups = {}

    name = generate_rule_name(rule, device_info, device_groups)
    assert name == "Rule: Block social media"


def test_generate_rule_name_with_category_target():
    """Test rule name generation with category target."""
    rule = {
        "notes": "",
        "target": {"type": "category", "value": "gaming"},
    }
    device_info = {"name": "Firewalla"}
    device_groups = {}

    name = generate_rule_name(rule, device_info, device_groups)
    assert name == "Rule: category: gaming"


def test_generate_rule_name_with_domain_target():
    """Test rule name generation with domain target."""
    rule = {
        "notes": "",
        "target": {"type": "domain", "value": "example.com"},
    }
    device_info = {"name": "Firewalla"}
    device_groups = {}

    name = generate_rule_name(rule, device_info, device_groups)
    assert name == "Rule: domain: example.com"


def test_generate_rule_name_with_group():
    """Test rule name generation with group."""
    rule = {
        "notes": "",
        "target": {"type": "category", "value": "social"},
        "scope": {"type": "group", "value": "group_123"},
    }
    device_info = {"name": "Firewalla"}
    device_groups = {"group_123": "Family Devices"}

    name = generate_rule_name(rule, device_info, device_groups)
    assert name == "Rule: group: Family Devices - category: social"


def test_generate_rule_name_string_target():
    """Test rule name generation with string target."""
    rule = {
        "notes": "",
        "target": "192.168.1.1",
    }
    device_info = {"name": "Firewalla"}
    device_groups = {}

    name = generate_rule_name(rule, device_info, device_groups)
    assert name == "Rule: 192.168.1.1"


def test_get_rule_icon_allow():
    """Test icon for allow action."""
    assert get_rule_icon("allow") == "mdi:checkbox-multiple-marked-circle"


def test_get_rule_icon_block():
    """Test icon for block action."""
    assert get_rule_icon("block") == "mdi:block-helper"


def test_get_rule_icon_deny():
    """Test icon for deny action."""
    assert get_rule_icon("deny") == "mdi:block-helper"


def test_get_rule_icon_timelimit():
    """Test icon for timelimit action."""
    assert get_rule_icon("timelimit") == "mdi:clock"


def test_get_rule_icon_unknown():
    """Test icon for unknown action."""
    assert get_rule_icon("unknown") == "mdi:shield"


def test_get_rule_icon_empty():
    """Test icon for empty action."""
    assert get_rule_icon("") == "mdi:shield"
