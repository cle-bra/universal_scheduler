# Gebäude-Zeitschaltuhr für Home Assistant

Universelle Zeitsteuerung für Gebäudefunktionen als eigene Integration – pro Entität beliebig viele Schaltzeilen mit Wochentagen, fester Zeit oder Astro, Feiertags-/Urlaubslogik, Sonnenverlauf und bedingungsgesteuertem Auslösen.

![Entity-Card](images/entity-card.png)

## Screenshots

| Entitäts-Karte | Übersicht |
|---|---|
| ![Entitäts-Karte](images/entity-card.png) | ![Übersicht](images/overview.png) |


## Installation über HACS (empfohlen)

1. In HACS oben rechts (⋮) → **Benutzerdefinierte Repositories** → dieses GitHub-Repo als Kategorie **Integration** hinzufügen.
2. „Gebäude-Zeitschaltuhr" in HACS installieren.
3. Home Assistant neu starten.
4. **Einstellungen → Geräte & Dienste → Integration hinzufügen** → „Gebäude-Zeitschaltuhr".

Die **Lovelace-Karte ist in der Integration gebündelt** und wird ab v0.8.0 **automatisch geladen** – es ist **keine** manuelle Ressource und **kein** Kopieren nach `/config/www` nötig. Die Karten `custom:universal-scheduler-card` und `custom:universal-scheduler-overview-card` stehen direkt zur Verfügung.

> Wechsel von der manuellen Installation: Entferne die alte Ressource `/local/universal-scheduler-card.js` (Einstellungen → Dashboards → Ressourcen) und die Datei aus `/config/www`, damit die Karte nicht doppelt geladen wird.

## Manuelle Installation (Alternative)

1. Den Ordner `custom_components/universal_scheduler` nach `/config/custom_components/` kopieren.
2. Home Assistant neu starten und die Integration hinzufügen.

Die Karte lädt auch hier automatisch (gebündelt). Feiertage nutzen `holidays` (wird automatisch installiert). Für Astro müssen unter **Einstellungen → System → Allgemein** Standort und Zeitzone gesetzt sein.

## Stand der Version 0.8.0

Neu in 0.8.0 – **Karte in die Integration gebündelt und Auto-Load**: Die Lovelace-Karte wird von der Integration ausgeliefert (`frontend/universal-scheduler-card.js`) und automatisch als Frontend-Modul registriert. Kein `/config/www`, keine manuelle Ressource mehr. Karte mit `customElements`-Guard gegen Doppelregistrierung. Vorbereitet für **HACS** (Repo-Struktur, `hacs.json`, LICENSE).

## Stand der Version 0.7.1

Neu in 0.7.1 – **Bedingungs-Regelwerk je Entität statt globaler Liste**: Die Karte schlägt die Bedingungs-Sensoren automatisch aus **Domäne + Raum** der Zielentität vor – Cover: Raumtemperatur + Heiz-/Kühlventil, Licht: Helligkeit, Lüftung: Feuchte/CO₂, Klima: Temperatur/Feuchte. Schalter **„Alle anzeigen"** als Notausgang. Die Integrator-Liste in den Optionen bleibt als optionale Ergänzung.

## Stand der Version 0.7.0

Neu in 0.7.0 – **bedingungsgesteuertes Auslösen** und Karten-Feinschliff:

- **Bedingungsmodus je Zeile** (`condition_trigger`): `gate` (Tor – einmal zur Zeit prüfen), `window` (Fenster – ab Zeit beobachten, bei Erfüllung einmal pro Tag), `continuous` (Nachführung – jede steigende Flanke im Fenster). Fenster/Nachführung reagieren über **Zustands-Listener** auf die Bedingungs-Entitäten, nicht nur den Minuten-Takt. „Heizen oben / Kühlen zu" bildet man mit **zwei Zeilen** ab (Hysterese über unterschiedliche Schwellen).
- **Vergleich gegen andere Entität** (`value_entity`) zusätzlich zum festen Wert.
- **Kuratierte Bedingungs-Entitäten** (Integrator): in den Integrations-Optionen als Liste `entity_id = Label @ Raum` hinterlegbar; die Karte bietet in der Bedingungsauswahl nur diese an.
- Karte: **Funktion nach oben** mit Ein/Aus + Wert + **0–100-Schieber**, **Sekunden entfernt** (nur hh:mm), Zeilen-Zusammenfassung ohne Namensfeld (Funktion oben; darunter Tage · Zeit · Feiertage/Urlaub als **grau/fett/durchgestrichen** = Egal/Nur/Nie), Bedingungseditor mit Modusauswahl und Pool.

Hinweis: Ausführung weiterhin minutengenau (siehe 0.6.0-Hinweis).

## Stand der Version 0.6.0

Neu in 0.6.0 – **Entity-Card nach Entwurf** und **Sonnenverlauf**:

- Karten-Layout: Entität mit Live-Zustand oben, Tage (einzeln + Werktags/Wochenende/Täglich), Zeit `hh:mm:ss` mit Zufalls-Offset, Matrix **Feiertage/Urlaub = Egal/Nur/Nie** plus **Astrofunktion** (Ereignis-Auswahl + Minuten-Offset), prominente **Funktion** (domänen-abhängig: Licht An/Aus/Helligkeit, Cover Öffnen/Schließen/Position, Climate Modus/Temperatur …) und **Bedingungen** zuletzt.
- **Sonnenverlauf-Grafik** (immer sichtbar): SVG der tagesgenauen Sonnenhöhe mit Sonnenauf-/-untergang, Dämmerung, Mittag, aktueller Zeit und Markierung des gewählten Astro-Ereignisses inkl. Offset. Datenquelle: WebSocket `universal_scheduler/sun_path` (Backend rechnet mit `astral`).
- Hinweis: Die Ausführung tickt aktuell **minutengenau** – Sekunden in der Uhrzeit werden gespeichert, aber im enthaltenden Minutenschritt ausgelöst. Exakte Sekundengenauigkeit wäre ein späterer Engine-Umbau (Punkt-in-Zeit-Planung).

## Stand der Version 0.5.0

Neu in 0.5.0 – **zwei Lovelace-Karten** (`www/universal-scheduler-card.js`, Vanilla-JS, kein Build):

- **Entity-Card** (`type: custom:universal-scheduler-card`, `entity: <ziel>`): Zeitplan einer Entität – Zeilen mit Wochentag-Kacheln, Uhrzeit oder Astro (+Offset), Zufalls-Offset, Feiertag/Urlaub `EGAL/NUR/NIE`, „Feiertag wie Sonntag", Bedingungen (Zeilenebene) und domänen-abhängiger Aktion. Zeilen hinzufügen/bearbeiten/löschen, aktiv-schalten, sofort ausführen.
- **Overview-Card** (`type: custom:universal-scheduler-overview-card`): alle Zeitpläne aller Entitäten mit Filtern nach Domäne, Feiertags-/Urlaubsmodus und Status; aktiv-schalten, ausführen, löschen, inline bearbeiten.

### Karten installieren

1. `www/universal-scheduler-card.js` nach `/config/www/` kopieren.
2. **Einstellungen → Dashboards → (⋮) → Ressourcen → Ressource hinzufügen**: URL `/local/universal-scheduler-card.js`, Typ **JavaScript-Modul**. (Browser-Cache danach einmal leeren.)
3. Auf einem Dashboard „Karte hinzufügen" → „Universal Scheduler – Entität" bzw. „…- Übersicht", oder manuell:

```yaml
type: custom:universal-scheduler-card
entity: cover.fassade_sued
title: Fassade Süd
```
```yaml
type: custom:universal-scheduler-overview-card
title: Alle Zeitpläne
```

## Stand der Version 0.4.0

Neu in 0.4.0 – **entitäts-zentriertes Datenmodell** als Fundament für die geplanten Lovelace-Karten (Entity-Card + Overview-Card):

- Ein **Zeitplan gehört zu genau einer Ziel-Entität** (Licht, Cover, Climate, Media, Fan, Szene, Skript, Gruppe – im Prinzip jede HA-Entität) und enthält **beliebig viele Einträge/„Zeilen"**, jede mit eigenen Tages-, Feiertags-, Urlaubs- und Bedingungsoptionen.
- **Bedingungen auf Zeilenebene** (`conditions.enabled/mode/items`) mit menschlichen Vergleichern (`greater_than`, `less_than`, `equals`, …) und Quelle `state`/`attribute`.
- **Wochentag-Presets** `workday` (Mo–Fr), `weekend` (Sa–So), `daily` – werden beim Speichern in die konkrete Wochentagsliste aufgelöst.
- **WebSocket-API** für die Karten: `universal_scheduler/list|save|delete|set_enabled|run_now`.
- **Services**: `universal_scheduler.set_enabled`, `run_now`, `reload`.
- **Dynamische Entitäten**: je Zeitplan ein Gerät mit Aktiv-Schalter und Sensoren „Nächste/Letzte Ausführung"; werden beim Anlegen/Löschen automatisch erzeugt/entfernt.
- **Automatische Migration** alter (funktions-zentrierter) Speicherstände 0.1–0.3.

## Stand der Version 0.3.0

Neu in 0.3.0:

- **Bundesland automatisch aus der Postleitzahl.** Im Options-Dialog genügt Land + PLZ; das Bundesland (und damit die korrekten Feiertage) wird über eine mitgelieferte Offline-Tabelle (`data/plz_bundesland.json`, ~10.800 PLZ, Quelle GeoNames) bestimmt. Das Bundesland-Feld bleibt als optionaler Override. Der Kalenderstatus-Sensor zeigt das erkannte Bundesland in den Attributen (`bundesland`, `bundesland_name`).

## Stand der Version 0.2.0

Kernfunktionen (seit 0.1.x):

- Datenmodell für beliebig viele Gebäudefunktionen und Zeiteinträge
- feste Uhrzeiten und Wochentage
- täglich stabile Zufallsabweichung `± X Minuten`
- beliebige Home-Assistant-Aktionen (on/off, Werte 0–100 %, Betriebsmodi, Mediengeräte)
- optionale Bedingungen je Aktion (`all`/`any`)
- Aktiv-Schalter sowie Statussensoren je Gebäudefunktion
- lokale persistente Speicherung

Neu in 0.2.0:

- **Astro-Zeitbasis** je Eintrag: `sunrise`, `sunset`, `dawn`, `dusk`, `noon` mit signiertem Offset (`solar_offset_minutes`, z. B. Sonnenuntergang − 15 min). Der tagesstabile Zufalls-Offset wirkt zusätzlich.
- **Feiertage** über `python-holidays` mit konfigurierbarem Land und Bundesland. Pro Eintrag wählbar: `EGAL` / `NUR` / `NIE` (`holiday_mode`) sowie „Feiertag verhält sich wie Sonntag" (`holidays_as_sunday`).
- **Urlaub** als vom Nutzer gepflegte Zeiträume. Pro Eintrag `EGAL` / `NUR` / `NIE` (`vacation_mode`) — so lassen sich Präsenzsimulationen umsetzen: „NUR im Urlaub" schaltet ein, „NIE im Urlaub" schaltet ab.
- **Options-Dialog** (Zahnrad an der Integration) für Land, Bundesland und Urlaubszeiträume.
- **Kalenderstatus-Sensor** (`normal` / `Feiertag` / `Urlaub`) mit Attributen `is_holiday`, `holiday_name`, `is_vacation`.

Noch offen für die nächsten Ausbaustufen: komfortabler Programm-Editor (aktuell werden Programme über die Speicherdatei/Services gepflegt) sowie die wiederkehrende Bedingungsauswertung der Art „täglich ab 09:00 herunterfahren, sobald der Kühlbedarf > 5 % ist" (Fenster + Wiederholprüfung statt einmaligem Zeitpunkt).

## Kalenderfilter je Eintrag – Kurzreferenz

Für jeden Zeiteintrag entscheiden zwei unabhängige Filter, ob er an einem Tag überhaupt läuft:

| Feld | Werte | Wirkung |
|------|-------|---------|
| `holiday_mode` | `ignore` / `only` / `never` | EGAL / NUR an Feiertagen / NIE an Feiertagen |
| `vacation_mode` | `ignore` / `only` / `never` | EGAL / NUR im Urlaub / NIE im Urlaub |
| `holidays_as_sunday` | `true` / `false` | Feiertag zählt bei der Wochentagsprüfung als Sonntag |

## Beispieldatenmodell (0.4.0, entitäts-zentriert)

Ein Zeitplan pro Entität, darunter beliebig viele Einträge. Das Aktions-Ziel ist implizit die Entität des Zeitplans.

```json
{
  "entity_id": "cover.fassade_sued",
  "name": "Fassade Süd",
  "enabled": true,
  "entries": [
    {
      "name": "Sonnenschutz schließen",
      "enabled": true,
      "schedule": {
        "time_mode": "clock",
        "time": "09:00:00",
        "weekdays": ["mon", "tue", "wed", "thu", "fri"],
        "random_offset_minutes": 0
      },
      "holiday_mode": "ignore",
      "vacation_mode": "ignore",
      "holidays_as_sunday": true,
      "conditions": {
        "enabled": true,
        "mode": "all",
        "items": [
          {"entity_id": "sensor.kuehlventil_wohnzimmer", "source": "state",
           "comparator": "greater_than", "value": 10}
        ]
      },
      "action": {"service": "cover.set_cover_position", "data": {"position": 0}}
    },
    {
      "name": "Abends öffnen",
      "enabled": true,
      "schedule": {"time_mode": "sunset", "solar_offset_minutes": -15,
                   "weekdays": "daily"},
      "action": {"service": "cover.set_cover_position", "data": {"position": 100}}
    }
  ]
}
```
