# Arbeitsstand vom 24.12.2026

Etappe 2a auf `codex/development/anlagenansicht` baut auf dem [Abschluss von Etappe 1](https://github.com/flopauw/klima-manager/commit/057a74e) auf. Entwicklungsstand ohne Release, ohne Änderung an laufenden Anlagen und ohne neue Gerätebefehle.

- Die [Anleitung](README.md) beschreibt das erste Live-Schema im Admin-Panel. Vorlauf, Rücklauf, Speicher, Brenner, Betriebsart und Störung sind optional. Die Lesefreigabe gilt pro Anlage einschließlich zugeordneter Heizkreise. Eine Zuordnung belegt keinen Wärmefluss.
- In `custom_components/klima_manager` prüfen Topologie, Erkennung und WebSocket-API die Quellen. Das Panel aktualisiert Messwerte und betroffene Raumkarten separat. Pseudonymisierte Exporte berücksichtigen neue Quellen und frei benannte Betriebsarten.
- Im isolierten Home Assistant Core 2025.1.4 mit Chromium und simulierten Sensoren geprüft. Ölkessel mit zwei Heizkreisen, Wärmepumpe mit Speicher, HA-Detaildialog, Sensorausfall, Störung und gleichzeitiger Wechsel der Raumtemperatur bei erhaltenem Fokus. Keine realen Geräte getestet. Der Langzeittest auf Telefon und Tablet für das spätere Dashboard steht aus.
- Nach unabhängiger Prüfung bestanden 96 Python-Unit-Tests, 11 isolierte HA-Tests, beide JavaScript-Tests, Kompilierung, Syntax- und Diff-Prüfung.
- Als Nächstes vor Etappe 2b die Lüftungsgrenzen und Benachrichtigungsregeln gemäß [Roadmap](ROADMAP.md) abstimmen. Weitere Etappen, Integration in main und Release sind nicht freigegeben.
