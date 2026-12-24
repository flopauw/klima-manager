# Vorgeschlagene Etappen für den Klima Manager

Der [Planungsentwurf](PROJECT.md) beschreibt Ziele, Anwendungsfälle und Abnahmekriterien. Die Reihenfolge folgt den Abhängigkeiten. Termine und Versionsnummern sind offen. Freigegeben sind Etappen 1, 2a und 2b mit optionalen Benachrichtigungen und ohne neue Gerätebefehle. Den Entwicklungsstand beschreibt [STATUS.md](STATUS.md).

| Etappe | Ergebnis | Voraussetzung und Nachweis |
|---|---|---|
| 1 · Konfiguration und Vorschau | Optionale Quellen, Gerätefähigkeiten, Freigaben und Beziehungen zwischen Anlage, Heizkreis, Etage und Raum | Altbestand 1.0.2 unverändert laden, speichern und erneut laden. Auch bei aktivem Bestand keine neuen Befehle. Ungültige Zuordnungen atomar ablehnen. |
| 2a · Anlage lesen | Ölkessel oder Wärmepumpe mit passenden Statuswerten und erstem Live-Schema | Nach 1. Je ein Beispiel mit und ohne Speicher, unvollständiger Telemetrie und verschiedenen Heizkreisen prüfen. Kein Schreibzugriff. |
| 2b · Raumklima | Relative und absolute Feuchte, Empfehlung und separat aktivierbare Nachricht | Nach 1, unabhängig von 2a. Direkte und berechnete Werte, Grenzwerte, Pausen, Neustart und Kontaktwechsel während der Wartezeit prüfen. |
| 3 · Interaktives Dashboard | Haus, Anlage, Etagen, Raumdetails und Zugänge zu allen bestehenden Funktionen | Ab 1 als Bedienentwurf, nach 2a und 2b mit Daten prüfen. Auch ohne Anlagen- oder Feuchtemodul nutzbar. Änderungen für 4 und 5 jeweils mit derselben Bedienlogik ergänzen. |
| 4 · Zentrale Anforderung | Bedarf zusammenführen, geeignete Anlagenprofile getrennt zum Schreiben freigeben | Nach 1 und dokumentiertem Sicherheitsprofil. Alle vier Betriebsvarianten prüfen. Ausfall, externe Verbraucher, Neustart und Übergabe zuerst simulieren. |
| 5 · Weitere Geräte | Zunächst Klima- und Feuchtegeräte einzeln, dann im Zusammenspiel | Gemeinsame Befehlsprüfung aus 4 wiederverwenden, Feuchteregelung setzt 2b voraus. Betrieb auch ohne Zentralanlage prüfen. |

## Technische Anknüpfungspunkte und geplante Prüfungen

Pfade beziehen sich auf [die Integration](custom_components/klima_manager/). Die Prüfungen sind für die spätere Umsetzung vorgesehen.

1. **Daten und Migration.** In `model.py`, `manager.py`, `discovery.py` und `websocket.py` neue optionale Felder, Geräteklassen, Einheiten, Zuordnungen und Rechte zusammen prüfen. Heizräume von reinen Beobachtungsräumen unterscheiden. In `room_entities.py` und `sensor.py` nur passende Entitäten anlegen und beim Entfernen bereinigen. Migration, Rücklesen und unerlaubte Zugriffe in [Unit-Tests](tests/) und [HA-Tests](ha_tests/) abdecken.
2. **Entscheidung vor Ausführung.** Die Raumentscheidung in `engine.py` beibehalten. In der Vorschau (`preview.py`, `actuation.py`) Bedarf und Gerätekonflikte vor dem ersten Befehl auflösen. Sensorwerte, geplante Aktionen, tatsächliche Rückmeldungen und Sperrgründe getrennt bereitstellen. Beispielprüfung bei 20 °C und 50 % relativer Feuchte etwa 8,6 g/m³ erwarten. Für Lüftung jeweils unter, auf und über 2 °C, 1,2 g/m³ und 50 % prüfen.
3. **Ausführung und Fehler.** In `runtime.py` und `controller.py` die bisherige doppelte Übernahmeprüfung und die Begrenzung auf erlaubte Ziele und Aktionen erhalten. Neue aktive Geräte beim ersten Schreiben nach der Freigabe erneut prüfen. Keine frei konfigurierbaren Dienstaufrufe. Scheitert ein übernommener Gerätebefehl, gilt weiterhin der gemeinsame Stopp mit sicherer Übergabe und Wiederherstellung der Altregeln. Bei fehlgeschlagener Wiederherstellung Status und erneuten Versuch prüfen. Ein gescheiterter Nachrichtenversand erzeugt eine Warnung und stoppt keine Heizung.
4. **Datenschutz.** In `analysis_journal.py`, `analysis_export.py` und `analysis_privacy.py` neue Rollen, historische Konfigurationen und Meldungen berücksichtigen. Mit fiktiven IDs prüfen, dass pseudonymisierte Exporte keine echten Entitätsnamen, Nachrichtenziele oder Personendaten enthalten.
5. **Oberfläche.** In `frontend/cards.js` und `frontend/panel.js` alte Kartennamen und Bedienrechte erhalten. [Kartentests](tests/cards.js) um leere, teilweise und vollständige Konfigurationen erweitern. Zusätzlich auf Telefon und Tablet bei laufenden Messwertänderungen mindestens 30 Minuten prüfen, ob Auswahl, Fokus und geöffnete Details erhalten bleiben und die Anzahl vollständiger Neuaufbauten bei reinen Messwertänderungen null bleibt.

## Entscheidungen vor der jeweiligen Etappe

- Für 1 bestätigt sind Beobachtungsräume ohne Thermostat sowie mehrere Heizkreise je Etage und mehrere Etagen je Heizkreis über die Raumzuordnungen.
- Für 2b festgelegt sind die fünfminütige Außenprüfung, ein einstellbarer Außenfeuchtefilter, eine Nachricht je Wechsel, optionale Wiederholungen und die Kälteerinnerung nach fünf Stunden. Als Kältegrenze gilt im Entwicklungsstand höchstens 2 °C außen.
- Vor 3 die schematische Startansicht und die mobile Anordnung anhand des Artikels abstimmen. Ergänzende Videoszenen können den Entwurf präzisieren.
- Vor 4 für jedes konkrete Modell den verfügbaren HA-Eingang, Eigentümer der Regelung, zulässige Grenzen, Zeitvorgaben und Rückfallverhalten belegen. Ohne geeignetes Profil bleibt der Schreibzugriff gesperrt.
- Vor 5 die Gerätereihenfolge und die Priorität bei mehreren möglichen Aktoren festlegen. Vor einem realen Test separat Umfang und Freigabe klären.
