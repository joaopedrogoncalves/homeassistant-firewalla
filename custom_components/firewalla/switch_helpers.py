"""Helper functions for Firewalla switch entities."""
from typing import Any, Dict


def generate_rule_name(
    rule: Dict[str, Any],
    device_info: Dict[str, Any],
    device_groups: Dict[str, str],
) -> str:
    """Generate a descriptive name for a Firewalla rule.

    Args:
        rule: Rule dictionary containing rule information
        device_info: Device dictionary containing device information
        device_groups: Mapping of group IDs to group names

    Returns:
        Formatted rule name string

    Example:
        >>> rule = {"notes": "Block social media", "target": {...}}
        >>> name = generate_rule_name(rule, device_info, {})
        >>> print(name)
        "Rule: Block social media"
    """
    # Extract rule notes first - most descriptive
    rule_notes = rule.get("notes", "").strip()
    if rule_notes:
        return f"Rule: {rule_notes}"

    # Build name from target
    target = rule.get("target", {})
    if isinstance(target, dict):
        target_type = target.get("type", "")
        target_value = target.get("value", "unknown")

        if target_type == "category":
            name = f"category: {target_value}"
        elif target_type and target_value != "unknown":
            name = f"{target_type}: {target_value}"
        else:
            name = target_value
    else:
        name = str(target) if target != "unknown" else "Unknown target"

    # Prefix with group if available
    scope = rule.get("scope", {})
    if isinstance(scope, dict) and scope.get("type") == "group":
        group_id = scope.get("value")
        group_name = device_groups.get(group_id, "")
        if group_name:
            name = f"group: {group_name} - {name}"

    return f"Rule: {name}"


def get_rule_icon(action: str) -> str:
    """Get an appropriate icon for a rule based on its action.

    Args:
        action: The rule action (e.g., "allow", "block", "deny", "timelimit")

    Returns:
        Material Design Icon string

    Example:
        >>> icon = get_rule_icon("block")
        >>> print(icon)
        "mdi:block-helper"
    """
    action_lower = action.lower() if action else ""

    if action_lower == "allow":
        return "mdi:checkbox-multiple-marked-circle"
    elif action_lower in ("block", "deny"):
        return "mdi:block-helper"
    elif action_lower == "timelimit":
        return "mdi:clock"
    else:
        return "mdi:shield"
