# Arbeitsstand vom 23.12.2026

Branch `codex/development/heizphase-sensor` auf Basis von `e5ce393`. Korrektur für 1.0.2 nach einem fehlenden Argument im Sensoraufruf in 1.0.1.

- KM-001 bis KM-004 betreffen die doppelte Übernahmeprüfung, die aktive Planauswahl sowie Anzeige und Wiederherstellung bei Fehlern. Der gemeinsame Stopp bei einem fehlgeschlagenen Gerätebefehl bleibt erhalten, weil bisherige Automationen mehrere Räume steuern können.
- KM-005 bis KM-009 ergänzen isolierte HA- und Frontendtests, trennen den Wochenplaneditor, beziehen die Version aus dem Manifest und dokumentieren die Journalgrenzen. Details stehen in README und CHANGELOG.
- 1.0.2 korrigiert die Übergabe der Anwesenheitsabfrage an den Zeitstempel-Sensor. Beide Aufrufer wurden unabhängig geprüft. Der neue Test vergleicht Sensor und manuelle Einstellung bei Anwesenheit, Abwesenheit und unbekanntem Status und prüft das Entfernen eines Raums.
- Lokal bestanden sind 80 Unit-Tests, 6 isolierte HA-Tests, Python-Kompilierung und beide JavaScript-Tests.

Vor der Veröffentlichung GitHub Actions prüfen. Nach dem Neustart die Zeitstempel der nächsten Heizphasen und das Fehlerprotokoll kontrollieren.
