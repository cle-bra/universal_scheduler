"""Friendly state comparators."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .models import Condition, ConditionSet


def _number(value: Any) -> float:
    return float(str(value).replace(",", "."))


def condition_matches(hass: HomeAssistant, condition: Condition) -> tuple[bool, str]:
    state = hass.states.get(condition.entity_id)
    if state is None:
        return False, f"{condition.entity_id} ist nicht verfügbar"
    if condition.source == "attribute":
        actual: Any = state.attributes.get(condition.attribute)
    else:
        actual = state.state
    # Vergleich gegen feste Zahl/Wert oder gegen den Zustand einer anderen Entität.
    if condition.value_entity:
        other = hass.states.get(condition.value_entity)
        if other is None:
            return False, f"{condition.value_entity} ist nicht verfügbar"
        expected: Any = other.state
    else:
        expected = condition.value
    comparator = condition.canonical_comparator()
    try:
        match comparator:
            case "eq": result = str(actual) == str(expected)
            case "ne": result = str(actual) != str(expected)
            case "gt": result = _number(actual) > _number(expected)
            case "gte": result = _number(actual) >= _number(expected)
            case "lt": result = _number(actual) < _number(expected)
            case "lte": result = _number(actual) <= _number(expected)
            case "on": result = str(actual).lower() in {"on", "true", "1"}
            case "off": result = str(actual).lower() in {"off", "false", "0"}
            case "available": result = state.state not in {"unknown", "unavailable"}
            case _: return False, f"Unbekannter Vergleicher {condition.comparator}"
    except (TypeError, ValueError):
        return False, f"{actual!r} kann nicht mit {expected!r} verglichen werden"
    return result, f"{condition.entity_id}: {actual!r} {condition.comparator} {expected!r}"


def condition_set_allows(hass: HomeAssistant, conditions: ConditionSet) -> tuple[bool, str]:
    """Wertet eine ConditionSet (Zeilenebene) aus."""
    if not conditions.active:
        return True, "keine Bedingungen"
    results = [condition_matches(hass, item) for item in conditions.items]
    if conditions.mode == "any":
        allowed = any(ok for ok, _ in results)
    else:
        allowed = all(ok for ok, _ in results)
    return allowed, "; ".join(reason for _, reason in results)
