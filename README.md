# Klima Manager

Der **Klima Manager** bündelt Thermostate, Fensterkontakte und Temperaturfühler je Raum in Home Assistant. Im deutschsprachigen Administrationspanel kannst du Wochenpläne erstellen, Abwesenheit und Urlaub berücksichtigen und prüfen, wann ein Raum seine Zieltemperatur erreicht.

## Installation über den Marketplace oder HACS

1. Erstelle vor einem Update ein Home-Assistant-Backup.
2. Öffne ab Home Assistant 2026.11 **Einstellungen → Marketplace** oder bei älteren Installationen HACS. Nutze das Menü für benutzerdefinierte Repositories. Füge `https://github.com/flopauw/klima-manager` als **Integration** hinzu.
3. Lade **Klima Manager** herunter und starte Home Assistant neu.
4. Wähle **Einstellungen → Geräte & Dienste → Integration hinzufügen → Klima Manager**. Öffne als Administrator den **Klima Manager** in der Seitenleiste.

Alternativ kopierst du den gesamten Ordner `custom_components/klima_manager` nach `/config/custom_components/` und startest Home Assistant neu. Das mitgelieferte Icon benötigt Home Assistant ab 2026.3.

## Wechsel vom HA Heating Manager 0.3.5

1. Sichere Home Assistant und exportiere die Raumkonfiguration. Installiere Klima Manager und starte Home Assistant neu. Lass den bisherigen Eintrag zunächst bestehen.
2. Deaktiviere den bisherigen Eintrag unter **Geräte & Dienste**. Während des Wechsels bleiben die Thermostate auf den zuletzt gesetzten Werten.
3. Füge **Klima Manager** hinzu. Prüfe, ob die angezeigte Raumanzahl stimmt. Erst wenn die Übernahme bereitsteht, entferne den deaktivierten alten Eintrag und bestätige im neuen Dialog. Der bisherige Betriebsmodus einschließlich aktiver Steuerung wird übernommen.
4. Kontrolliere Raumwerte, Steuerung und Dashboard. Ersetze die alte Kartenressource durch `/klima_manager_static/cards.js?v=1.0.0` als JavaScript-Modul. Die alten Kartentypen bleiben kompatibel. Entferne anschließend das alte Paket aus dem Marketplace.

## Dashboard

Die Karten `custom:klima-manager-room-card` und `custom:klima-manager-overview-card` stehen nach Einbindung der Kartenressource und Neuladen des Browsers bereit. Die Raumkarte benötigt die Climate-Entität des gewünschten Raums.

## Den ersten Raum einrichten

Für den eigenständigen Betrieb brauchst du weder eine bestehende Automation noch einen externen Zeitplan.

Lege einen Raum an, ordne seine Heizkörperthermostate zu und ergänze bei Bedarf einen externen Fühler und Fensterkontakte. Hinterlege die Heizzeiten. Prüfe im Testbetrieb die berechneten Sollwerte bei geöffnetem Fenster und beim nächsten Zeitwechsel.

**Im aktiven Betrieb kann die Integration reale Thermostate steuern.** Speichere mindestens einen Raum und wähle in der Übersicht **Steuerung aktivieren**. Lass das Eingabefeld für den eigenständigen Betrieb leer. Stelle sicher, dass keine andere Regel dieselben Geräte steuert.

Optional kannst du bisherige Heizregeln als kommagetrennte IDs angeben (z. B. `automation.heizung_bad, switch.schedule_buero`). Nur diese Regeln werden ausgeschaltet und laufende Automationsaktionen gestoppt. **Steuerung beenden** stellt deren vorherigen Ein/Aus-Zustand wieder her. Ohne Altregeln bleiben die zuletzt gesetzten Thermostatwerte bestehen. Prüfe nach einem Update den Betriebsmodus und die tatsächlichen Gerätezustände.

### Wochenpläne kopieren

Unter **Räume** kannst du beim Einrichten beide Wochenpläne eines anderen Raums kopieren. Unter **Heizzeiten** kopierst du nur die ausgewählte Variante (Normal oder Abwesend). Vorhandene Pläne werden nach Bestätigung ersetzt. Geräte, Personen und Grundtemperatur bleiben erhalten. Prüfe den Entwurf und wähle **Änderungen speichern**.

### Wenn der Raum trotz Bereitschaft zu kühl bleibt

Vergleiche den Raumfühler mit der lokalen Messung, dem gemeldeten Gerätesoll und dem geplanten Sollwert. Bereitschaft bedeutet, dass kein Thermostat Heizbetrieb meldet. Daraus lässt sich die Wärmeversorgung nicht sicher ableiten.

Bei einem externen Raumfühler und mindestens 3 K wärmerer lokaler Messung steigt die positive Korrekturgrenze im Normalbetrieb nach jeweils zehn Minuten mit mindestens 0,5 K Raumdefizit um 0,5 K von 3 auf höchstens 5 K. Die Korrektur überschreitet vor der Geräterundung nie die gemessene Differenz. Unter 0,5 K Defizit bleibt höchstens eine zusätzliche Stufe, ab 0,2 K oder weniger entfällt sie. Für weitere Erhöhungen in derselben Phase gilt ein Mindestabstand von fünf Minuten. Absenkungen, Fensterpause und Frostschutz haben Vorrang. Urlaub erhält keine zusätzliche Stufe.

Nach über 30 Minuten ohne Meldung des Raumfühlers nutzt der Manager die lokale Messung, sofern verfügbar. Bei einer über eine Stunde alten Thermostatmeldung entfällt die Kompensation. Die Zeit bezieht sich auf Meldungen an Home Assistant. Verwende den Raumfühler nicht gleichzeitig als direkten externen Eingang des Thermostats und zur Softwarekompensation.

## Einen Zeitraum auswerten

Öffne **Analyse & Export**, wähle Zeitraum und Profil und entpacke die heruntergeladene ZIP-Datei.

- **Für Menschen** enthält den offline lesbaren `Analysebericht.html` und Messwerte als CSV. Vergleiche zuerst die auswertbaren Stunden. Ein Raum mit zwei Stunden Messdauer ist nur eingeschränkt mit einem ganzen Tag vergleichbar.
- **Für KI** enthält eine Analyseanleitung, die aktuelle Konfiguration, Datenqualität, Messwerte und das Ereignisprotokoll.
- **Für Menschen und KI** kombiniert beide Ordner.

Die Auswertung nutzt den Home-Assistant-Recorder. Fehlen Werte, prüfe die Aufbewahrungsdauer und ob der Raumthermostat aufgezeichnet wird. Der Bericht schreibt Messwerte bis zur nächsten Meldung fort. Heizzeiten erlauben keine Verbrauchsberechnung.

Der Export überträgt keine Daten automatisch an einen KI-Dienst. Prüfe Dateien vor der Weitergabe. Auch pseudonymisierte Zeitpläne können Rückschlüsse auf Anwesenheit zulassen.

## Entwicklung und Fehlerberichte

`python3 -m unittest discover -s tests` prüft die Logik. Ein Test mit realen Geräten bleibt erforderlich. Bitte gib bei [Fehlerberichten](https://github.com/flopauw/klima-manager/issues) die Versionen von Home Assistant und Klima Manager, den Betriebsmodus und Schritte zur Reproduktion an. Veröffentliche keine privaten Exporte.

[MIT-Lizenz](LICENSE)
