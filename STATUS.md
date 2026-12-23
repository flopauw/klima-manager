# Arbeitsstand vom 23.12.2026

Branch `codex/development/klima-stabilitaet` auf Basis von `c854b1b`. Freigabestand für Version 1.0.1.

- KM-001 bis KM-004 betreffen die doppelte Übernahmeprüfung, die aktive Planauswahl sowie Anzeige und Wiederherstellung bei Fehlern. Der gemeinsame Stopp bei einem fehlgeschlagenen Gerätebefehl bleibt erhalten, weil bisherige Automationen mehrere Räume steuern können.
- KM-005 bis KM-009 ergänzen isolierte HA- und Frontendtests, trennen den Wochenplaneditor, beziehen die Version aus dem Manifest und dokumentieren die Journalgrenzen. Details stehen in README und CHANGELOG.
- Lokal bestanden sind 80 Unit-Tests, 5 isolierte Tests mit HA Core 2025.1.4, Python-Kompilierung, drei JavaScript-Syntaxprüfungen und beide JavaScript-Tests. Das Review führte zu einer aktualisierten Fehleranzeige und einem zusätzlichen Test des Integrationsstarts.

GitHub Actions einschließlich HACS und Hassfest waren für den Entwicklungsstand 2615d54 erfolgreich. Vor Veröffentlichung die Prüfungen für den Versionswechsel erneut kontrollieren. Für einen späteren Praxistest die Übernahme, Fehlerbehebung und Rückgabe mit getrennten Testgeräten prüfen. Bisher gab es keinen Produktivzugriff.
