"""Persistent models and validation helpers (entitäts-zentriert, ab 0.4.0).

Struktur:
    EntitySchedule            – ein Zeitplan, gehört zu genau EINER Ziel-Entität
      └─ ScheduleEntry[]      – beliebig viele "Zeilen", jede mit eigenen Optionen
           ├─ TimeSpec        – Wochentage + Uhrzeit oder Sonnenereignis
           ├─ ConditionSet    – optionale Bedingungen (Zeilenebene)
           └─ ActionSpec      – auszuführender HA-Service (Ziel = die Entität)
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time
from typing import Any
from uuid import uuid4

# --- Wochentage & Presets ---------------------------------------------------
DAY_KEYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
WEEKDAYS = set(DAY_KEYS)
WORKDAYS = ["mon", "tue", "wed", "thu", "fri"]
WEEKEND = ["sat", "sun"]
WEEKDAY_PRESETS = {
    "daily": list(DAY_KEYS),
    "workday": WORKDAYS,   # werktags Mo–Fr
    "weekend": WEEKEND,    # Wochenende Sa–So
}


def expand_weekdays(value: Any) -> list[str]:
    """Preset-Schlüsselwort ('workday'/'weekend'/'daily') oder Liste -> Wochentagsliste."""
    if isinstance(value, str):
        if value in WEEKDAY_PRESETS:
            return list(WEEKDAY_PRESETS[value])
        raise ValueError(f"Unbekanntes Wochentags-Preset: {value}")
    days = list(value or [])
    if not days or not set(days) <= WEEKDAYS:
        raise ValueError("Ungültige oder fehlende Wochentage")
    # in kanonischer Reihenfolge zurückgeben
    return [d for d in DAY_KEYS if d in set(days)]


# --- Zeitbasis --------------------------------------------------------------
CLOCK_MODE = "clock"
SOLAR_MODES = {"sunrise", "sunset", "dawn", "dusk", "noon"}
TIME_MODES = {CLOCK_MODE} | SOLAR_MODES

# --- Feiertags-/Urlaubsmodi -------------------------------------------------
DAY_FILTER_IGNORE = "ignore"
DAY_FILTER_ONLY = "only"
DAY_FILTER_NEVER = "never"
DAY_FILTERS = {DAY_FILTER_IGNORE, DAY_FILTER_ONLY, DAY_FILTER_NEVER}

# Wie eine Zeile mit Bedingungen auslöst.
TRIGGER_GATE = "gate"          # Tor: einmal zum Zeitpunkt prüfen
TRIGGER_WINDOW = "window"      # Fenster: ab Zeit beobachten, bei Erfüllung 1× ausführen
TRIGGER_CONTINUOUS = "continuous"  # Nachführung: jede steigende Flanke im Fenster
CONDITION_TRIGGERS = {TRIGGER_GATE, TRIGGER_WINDOW, TRIGGER_CONTINUOUS}


def conditional_should_fire(prev: bool | None, cond_true: bool, trigger: str, already_fired_today: bool) -> bool:
    """Auslöse-Entscheidung für Fenster/Nachführung (steigende Flanke).

    Feuert nur bei False/None -> True. Bei Fenster zusätzlich max. 1×/Tag.
    """
    if not (cond_true and not prev):
        return False
    if trigger == TRIGGER_WINDOW and already_fired_today:
        return False
    return True

# --- Vergleicher (menschliche Namen -> Kanon) -------------------------------
COMPARATOR_ALIASES = {
    "greater_than": "gt", "gt": "gt",
    "less_than": "lt", "lt": "lt",
    "greater_or_equal": "gte", "at_least": "gte", "gte": "gte",
    "less_or_equal": "lte", "at_most": "lte", "lte": "lte",
    "equals": "eq", "eq": "eq",
    "not_equals": "ne", "ne": "ne",
    "is_on": "on", "on": "on",
    "is_off": "off", "off": "off",
    "available": "available",
}
COMPARATORS = set(COMPARATOR_ALIASES.values())


@dataclass(slots=True)
class Condition:
    entity_id: str
    comparator: str
    value: Any = None
    source: str = "state"          # "state" | "attribute"
    attribute: str | None = None
    value_entity: str | None = None  # Vergleich gegen den Zustand dieser Entität statt festem Wert

    def canonical_comparator(self) -> str:
        return COMPARATOR_ALIASES.get(self.comparator, self.comparator)

    def validate(self) -> None:
        if self.comparator not in COMPARATOR_ALIASES:
            raise ValueError(f"Unbekannter Vergleicher: {self.comparator}")
        if self.source not in ("state", "attribute"):
            raise ValueError(f"Ungültige Quelle: {self.source}")
        if self.source == "attribute" and not self.attribute:
            raise ValueError("Attribut-Quelle erfordert 'attribute'")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Condition":
        return cls(
            entity_id=data["entity_id"],
            comparator=data.get("comparator", "eq"),
            value=data.get("value"),
            source=data.get("source", "state"),
            attribute=data.get("attribute"),
            value_entity=data.get("value_entity"),
        )

    def source_entities(self) -> list[str]:
        """Entitäten, deren Zustandsänderung diese Bedingung beeinflusst."""
        ids = [self.entity_id]
        if self.value_entity:
            ids.append(self.value_entity)
        return ids


@dataclass(slots=True)
class ConditionSet:
    enabled: bool = False
    mode: str = "all"              # "all" | "any"
    items: list[Condition] = field(default_factory=list)

    @property
    def active(self) -> bool:
        return self.enabled and bool(self.items)

    def validate(self) -> None:
        if self.mode not in ("all", "any"):
            raise ValueError(f"Ungültiger Bedingungsmodus: {self.mode}")
        for item in self.items:
            item.validate()

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "ConditionSet":
        data = data or {}
        return cls(
            enabled=data.get("enabled", False),
            mode=data.get("mode", "all"),
            items=[Condition.from_dict(i) for i in data.get("items", [])],
        )


@dataclass(slots=True)
class ActionSpec:
    """HA-Service-Aufruf. Ziel ist implizit die Entität des Zeitplans;
    zusätzliche Ziele (z. B. mehrere Entitäten) über `extra_target` möglich."""

    service: str
    data: dict[str, Any] = field(default_factory=dict)
    extra_target: dict[str, Any] = field(default_factory=dict)

    def validate(self) -> None:
        if "." not in self.service:
            raise ValueError(f"Ungültiger Service: {self.service}")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ActionSpec":
        # akzeptiert sowohl {"service": ...} als auch HA-Stil {"action": ...}
        service = data.get("service") or data.get("action")
        if not service:
            raise ValueError("Aktion ohne Service/Action")
        return cls(
            service=service,
            data=dict(data.get("data", {})),
            extra_target=dict(data.get("extra_target", {})),
        )


@dataclass(slots=True)
class TimeSpec:
    weekdays: list[str]
    time_mode: str = CLOCK_MODE
    time: str = "00:00"                 # nur bei clock genutzt (HH:MM[:SS])
    solar_offset_minutes: int = 0
    random_offset_minutes: int = 0

    def validate(self) -> None:
        if self.time_mode not in TIME_MODES:
            raise ValueError(f"Ungültige Zeitbasis: {self.time_mode}")
        if self.time_mode == CLOCK_MODE:
            time.fromisoformat(self.time)   # akzeptiert HH:MM und HH:MM:SS
        if not -720 <= self.solar_offset_minutes <= 720:
            raise ValueError("Sonnen-Offset muss zwischen -720 und 720 Minuten liegen")
        if not 0 <= self.random_offset_minutes <= 720:
            raise ValueError("Zufallsabweichung muss zwischen 0 und 720 Minuten liegen")
        self.weekdays = expand_weekdays(self.weekdays)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TimeSpec":
        return cls(
            weekdays=data.get("weekdays", []),
            time_mode=data.get("time_mode", CLOCK_MODE),
            time=data.get("time", data.get("at", "00:00")),  # 'at' aus alten Daten
            solar_offset_minutes=data.get("solar_offset_minutes", 0),
            random_offset_minutes=data.get("random_offset_minutes", 0),
        )


@dataclass(slots=True)
class ScheduleEntry:
    """Eine Zeile eines Zeitplans."""

    name: str
    schedule: TimeSpec
    action: ActionSpec
    enabled: bool = True
    holiday_mode: str = DAY_FILTER_IGNORE
    vacation_mode: str = DAY_FILTER_IGNORE
    holidays_as_sunday: bool = False
    conditions: ConditionSet = field(default_factory=ConditionSet)
    condition_trigger: str = TRIGGER_GATE  # gate | window | continuous
    entry_id: str = field(default_factory=lambda: uuid4().hex)

    def validate(self) -> None:
        self.schedule.validate()
        self.action.validate()
        self.conditions.validate()
        if self.holiday_mode not in DAY_FILTERS:
            raise ValueError(f"Ungültiger Feiertagsmodus: {self.holiday_mode}")
        if self.vacation_mode not in DAY_FILTERS:
            raise ValueError(f"Ungültiger Urlaubsmodus: {self.vacation_mode}")
        if self.condition_trigger not in CONDITION_TRIGGERS:
            raise ValueError(f"Ungültiger Bedingungsmodus: {self.condition_trigger}")

    @property
    def is_conditional(self) -> bool:
        """True, wenn die Zeile über Zustandsänderungen (Fenster/Nachführung) auslöst."""
        return self.conditions.active and self.condition_trigger in (TRIGGER_WINDOW, TRIGGER_CONTINUOUS)

    def condition_entities(self) -> list[str]:
        ids: list[str] = []
        for item in self.conditions.items:
            ids.extend(item.source_entities())
        return ids

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ScheduleEntry":
        entry = cls(
            name=data.get("name", ""),
            schedule=TimeSpec.from_dict(data.get("schedule", data)),
            action=ActionSpec.from_dict(data["action"]),
            enabled=data.get("enabled", True),
            holiday_mode=data.get("holiday_mode", DAY_FILTER_IGNORE),
            vacation_mode=data.get("vacation_mode", DAY_FILTER_IGNORE),
            holidays_as_sunday=data.get("holidays_as_sunday", False),
            conditions=ConditionSet.from_dict(data.get("conditions")),
            condition_trigger=data.get("condition_trigger", TRIGGER_GATE),
            entry_id=data.get("entry_id", uuid4().hex),
        )
        entry.validate()
        return entry


@dataclass(slots=True)
class EntitySchedule:
    entity_id: str
    name: str = ""
    enabled: bool = True
    entries: list[ScheduleEntry] = field(default_factory=list)
    schedule_id: str = field(default_factory=lambda: uuid4().hex)
    last_execution: str | None = None
    last_result: str | None = None

    def validate(self) -> None:
        if "." not in self.entity_id:
            raise ValueError(f"Ungültige Entität: {self.entity_id}")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "EntitySchedule":
        item = cls(
            entity_id=data["entity_id"],
            name=data.get("name", ""),
            enabled=data.get("enabled", True),
            entries=[ScheduleEntry.from_dict(e) for e in data.get("entries", [])],
            schedule_id=data.get("schedule_id", uuid4().hex),
            last_execution=data.get("last_execution"),
            last_result=data.get("last_result"),
        )
        item.validate()
        return item

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class VacationPeriod:
    """Ein vom Nutzer gesetzter Urlaubszeitraum.

    ``start`` und ``end`` sind ISO-Strings und dürfen entweder ein reines Datum
    (``JJJJ-MM-TT``) oder Datum + Uhrzeit (``JJJJ-MM-TTTHH:MM``) sein. Bei einem
    reinen Datum beginnt der Urlaub um 00:00 des Starttags und endet um 23:59:59
    des Endtags (also den ganzen Tag einschließend). Mit Uhrzeit gilt die exakte
    Minute – so kann die Anwesenheitssimulation zeitgenau starten und enden.
    """

    start: str
    end: str

    def __post_init__(self) -> None:
        if self.end_dt() < self.start_dt():
            raise ValueError(f"Urlaubsende {self.end} liegt vor Beginn {self.start}")

    @staticmethod
    def _parse(value: str, *, end: bool = False) -> datetime:
        """ISO-String -> naive datetime. Reines Datum -> Tagesanfang bzw. -ende."""
        text = str(value).strip().replace(" ", "T")
        try:
            dt = datetime.fromisoformat(text)
        except ValueError:
            # Nur Datum angegeben
            day = date.fromisoformat(text)
            return datetime.combine(day, time(23, 59, 59) if end else time(0, 0))
        if dt.tzinfo is not None:
            dt = dt.replace(tzinfo=None)
        # Reines Datum wurde als 00:00 geparst -> Endtag auf Tagesende ausdehnen.
        if end and "T" not in text and dt.time() == time(0, 0):
            return datetime.combine(dt.date(), time(23, 59, 59))
        return dt

    def start_dt(self) -> datetime:
        return self._parse(self.start)

    def end_dt(self) -> datetime:
        return self._parse(self.end, end=True)

    def contains(self, day: date) -> bool:
        """Grober Tagesfilter: liegt ``day`` im Zeitraum (tagesgenau, inklusive)?"""
        return self.start_dt().date() <= day <= self.end_dt().date()

    def contains_at(self, moment: datetime) -> bool:
        """Zeitgenauer Filter: liegt der exakte Zeitpunkt im Urlaub?"""
        if moment.tzinfo is not None:
            moment = moment.replace(tzinfo=None)
        return self.start_dt() <= moment <= self.end_dt()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "VacationPeriod":
        return cls(start=data["start"], end=data["end"])
