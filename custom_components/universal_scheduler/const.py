"""Constants for Gebäude-Zeitschaltuhr."""

DOMAIN = "universal_scheduler"
PLATFORMS = ["switch", "sensor"]

# Gebündelte Lovelace-Karte (automatisch geladen, keine manuelle Ressource nötig)
CARD_VERSION = "0.9.1"
CARD_FILENAME = "universal-scheduler-card.js"
CARD_URL = f"/{DOMAIN}/{CARD_FILENAME}"
STORAGE_KEY = f"{DOMAIN}.programs"
STORAGE_VERSION = 2

EVENT_EXECUTED = f"{DOMAIN}_executed"
EVENT_SKIPPED = f"{DOMAIN}_skipped"

# Dispatcher-Signale (dynamische Entitäten)
SIGNAL_SCHEDULE_ADDED = f"{DOMAIN}_schedule_added"
SIGNAL_SCHEDULE_REMOVED = f"{DOMAIN}_schedule_removed"

# Services
SERVICE_SET_ENABLED = "set_enabled"
SERVICE_RUN_NOW = "run_now"
SERVICE_RELOAD = "reload"

# Options-Schlüssel (Land/Bundesland/Urlaub)
CONF_COUNTRY = "country"
CONF_SUBDIVISION = "subdivision"
CONF_POSTAL_CODE = "postal_code"
CONF_VACATIONS = "vacations"
CONF_CONDITION_ENTITIES = "condition_entities"  # kuratierte Bedingungs-Entitäten (Integrator)
