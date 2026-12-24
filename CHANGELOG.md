# Unveröffentlicht

- Raumklima mit direkter oder berechneter absoluter Feuchte, Trocknungspotenzial und optionalen Lüftungshinweisen. Außenprüfung alle fünf Minuten, einstellbarer Außenfeuchtefilter und separate Benachrichtigungen mit Kälteerinnerung. Empfehlungen und Versand sind anfangs ausgeschaltet.

- Neues Live-Schema im Admin-Panel für Ölheizungen und Wärmepumpen mit optionalen Zustandsmeldungen, Speicher und Temperaturen je Heizkreis. Die Lesefreigabe einer Anlage umfasst ihre Heizkreise. Es werden keine Anlagenbefehle gesendet.

- Das Panel übernimmt Eingaben direkt und sperrt die Bearbeitung während des Speicherns. Die Übersicht zeigt Messwerte erst wieder mit der passenden gespeicherten Konfiguration.
- Die Heizkreisauswahl nennt die zugehörige Anlage. Beobachtungsräume melden fehlende oder veraltete Messwerte eines konfigurierten Raumfühlers.

- Beobachtungsräume ohne Heizfunktion, optionale Luftfeuchte- und Vorlaufwerte sowie Zuordnungen für Etagen, Anlagen und Heizkreise im Admin-Panel. Vorhandene Heizräume benötigen keine Migration.
- Beim Wechsel zum Beobachtungsraum werden überflüssige Heizentitäten entfernt. Vorher deren individuelle Einstellungen sichern.

# Klima Manager 1.0.2

- Der Sensor „Nächste Heizphase“ verwendet wieder den aktuellen Anwesenheitsstatus und zeigt denselben Phasenwechsel wie eine neue manuelle Temperatureinstellung. Behebt den Fehler beim Aktualisieren des Sensors in 1.0.1.

# Klima Manager 1.0.1

- Die Aktivierung prüft alle Räume vor der Übernahme und erneut vor dem ersten Gerätebefehl.
- Die Übersicht zeigt Fehler der Steuerung und ausstehende Wiederherstellungen. Bei einem fehlgeschlagenen Gerätebefehl enthält die Meldung die Geräte-ID.
- Manuelle Sollwerte bis zur nächsten Phase richten sich nach dem beim Setzen aktiven Heizplan.
- Der Link der Übersichtskarte öffnet wieder den Klima Manager. Der Wochenplaneditor ist ein eigenes Modul.
- Panel und Analyseexport nutzen die Versionsnummer aus dem Integrationsmanifest.

# Klima Manager 1.0.0

Erste eigenständige Version mit lokaler Heizungssteuerung, kopierbaren Wochenplänen, Fensterregeln, Urlaub und temperaturabhängiger Nachregelung. Bestehende Installationen des HA Heating Managers können ihre Einstellungen und die lokale Analysehistorie übernehmen.
