"""Datenmigration alter Speicherstände (reines Modul, ohne HA)."""

from __future__ import annotations

from typing import Any


def migrate_v1_to_v2(old: dict[str, Any]) -> dict[str, Any]:
    """Altes funktions-zentriertes Format (0.1–0.3) -> entitäts-zentriert (0.4).

    Jede alte Aktion wird ihrer Ziel-Entität zugeordnet; mehrere Aktionen auf
    dieselbe Entität landen als getrennte Zeilen in deren Zeitplan.
    """
    schedules: dict[str, dict[str, Any]] = {}
    for func in old.get("functions", []):
        f_name = func.get("name", "")
        f_enabled = func.get("enabled", True)
        for entry in func.get("entries", []):
            time_spec = {
                "weekdays": entry.get("weekdays", []),
                "time_mode": entry.get("time_mode", "clock"),
                "time": entry.get("at", "00:00"),
                "solar_offset_minutes": entry.get("solar_offset_minutes", 0),
                "random_offset_minutes": entry.get("random_offset_minutes", 0),
            }
            day_opts = {
                "holiday_mode": entry.get("holiday_mode", "ignore"),
                "vacation_mode": entry.get("vacation_mode", "ignore"),
                "holidays_as_sunday": entry.get("holidays_as_sunday", False),
            }
            for action in entry.get("actions", []):
                service = action.get("service") or action.get("action")
                if not service:
                    continue
                target = action.get("target", {}) or {}
                eids = target.get("entity_id")
                if isinstance(eids, str):
                    eids = [eids]
                if not eids:
                    continue  # ohne Ziel-Entität nicht migrierbar
                cond_items = action.get("conditions", []) or []
                cset = {
                    "enabled": bool(cond_items),
                    "mode": action.get("condition_mode", "all"),
                    "items": [
                        {
                            "entity_id": c.get("entity_id"),
                            "comparator": c.get("comparator", "eq"),
                            "value": c.get("value"),
                            "source": "attribute" if c.get("attribute") else "state",
                            "attribute": c.get("attribute"),
                        }
                        for c in cond_items
                    ],
                }
                extra = {k: v for k, v in target.items() if k != "entity_id"}
                for eid in eids:
                    sched = schedules.setdefault(
                        eid,
                        {"entity_id": eid, "name": f_name, "enabled": f_enabled, "entries": []},
                    )
                    sched["entries"].append(
                        {
                            "name": entry.get("name", ""),
                            "enabled": entry.get("enabled", True),
                            "schedule": dict(time_spec),
                            **day_opts,
                            "conditions": cset,
                            "action": {"service": service, "data": action.get("data", {}), "extra_target": extra},
                        }
                    )
    return {"schedules": list(schedules.values())}
