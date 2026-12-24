# Arbeitsstand vom 24.12.2026

Etappe 1 auf `codex/development/konfiguration-vorschau`, Basis `main` bei `fd734b0` (1.0.2). Entwicklungsstand ohne Release oder Änderung an laufenden Anlagen.

- Umgesetzt sind ausdrücklich gewählte Beobachtungsräume, optionale relative Feuchte und Vorlauftemperatur, Lesefreigabe je Anlage und die Zuordnung von Räumen zu einer Etage und mehreren Heizkreisen. Das Panel zeigt die gespeicherten Zuordnungen und Messwerte. Die [Anleitung](README.md) beschreibt Einrichtung und Raumtypwechsel.
- In `custom_components/klima_manager` prüfen Modell, Vorschau, Admin-API und Entitäten die Trennung von Messung und Heizung. Keine neuen Gerätebefehle. Die unabhängige Nachprüfung bestätigt, dass reine Beobachtungskontakte keine Heizregeln auslösen und Vorlauffühler keine Raumfühler sein können.
- Lokal bestanden 91 Python-Unit-Tests, 8 isolierte Home-Assistant-Tests, beide JavaScript-Tests, Kompilierung, JavaScript-Syntax und Diff-Prüfung. Getestet wurden unter anderem Rücklesen, ungültige Zuordnungen, aktive Bestandssteuerung, Rechte, Entitätswechsel und pseudonymisierte Exporte.
- Offen ist die manuelle Abnahme im HA-Panel mit einer Testkonfiguration. Dazu Etagen und übergreifende Heizkreise anlegen, einen Beobachtungsraum ergänzen, speichern und nach Neustart Zuordnungen und Messwerte kontrollieren. Kein Test mit realen Geräten. Beim Entfernen von Heizentitäten können individuelle Einstellungen verloren gehen.
- Für weitere Etappen fehlt die Freigabe. Die [Roadmap](ROADMAP.md) enthält die offenen Entscheidungen einschließlich der Lüftungsgrenzen. Die Kontrolle früherer Heizphasen am Bestand bleibt außerhalb dieses Auftrags.
