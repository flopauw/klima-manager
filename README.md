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
4. Kontrolliere Raumwerte, Steuerung und Dashboard. Ersetze die alte Kartenressource durch `/klima_manager_static/cards.js?v=1.0.2` als JavaScript-Modul. Die alten Kartentypen bleiben kompatibel. Entferne anschließend das alte Paket aus dem Marketplace.

## Dashboard

Die Karten `custom:klima-manager-room-card` und `custom:klima-manager-overview-card` stehen nach Einbindung der Kartenressource und Neuladen des Browsers bereit. Die Raumkarte benötigt die Climate-Entität des gewünschten Raums.

## Zuordnungen und Beobachtungsräume im Entwicklungsstand

1. Öffne **Zuordnungen**. Lege bei Bedarf Etagen, Anlagen (Ölheizung oder Wärmepumpe) und deren Heizkreise an. Für die Vorlauftemperatur wählst du einen eigenen Temperaturfühler und aktivierst die Lesefreigabe. Sie ist anfangs ausgeschaltet.
2. Unter **Räume** kannst du pro Raum eine Etage, mehrere Heizkreise und einen Sensor für relative Luftfeuchte auswählen. Heizkreise dürfen mehrere Etagen versorgen. In der Etagenliste erscheint jeder Raum einmal.
3. Wähle **+ Beobachtungsraum hinzufügen**, wenn du nur messen möchtest. Ein solcher Raum hat keinen Sollwert und keine Heizzeiten. Nur mit Temperaturfühler erhält er einen Isttemperatursensor. Kontakte, die ausschließlich zu Beobachtungsräumen gehören, können keine Heizpause auslösen.
4. Speichere und kontrolliere unter **Übersicht** die Zuordnungen und Messwerte. Fehlende und ungültige Quellen erscheinen als „Nicht verfügbar“, über 30 Minuten alte Meldungen als „Veraltet“. Anlagen erhalten keine Befehle.

### Anlagenschema einrichten

Wähle unter **Zuordnungen** nur die Quellen, die deine Integration tatsächlich liefert. Alle Felder sind optional.

| Quelle | Zuordnung in Home Assistant |
|---|---|
| Vorlauf und Rücklauf | Temperaturfühler je Anlage und separat je Heizkreis in °C oder °F |
| Speicher | Temperaturfühler an der Anlage, bei Anlagen ohne Speicher leer lassen |
| Brenner aktiv | Binärsensor der Ölheizung, bei dem `on` einen laufenden Brenner bestätigt |
| Betriebsart | Sensor der Wärmepumpe mit Geräteklasse `enum` |
| Störung aktiv | Binärsensor, bei dem `on` eine Störung meldet |

Pseudonymisierte Analyseexporte ersetzen frei benannte Betriebsarten auch im Verlauf durch Bezeichnungen wie „Modus 01“. Die Lesefreigabe gilt für die Anlage und ihre Heizkreise. Eine Zuordnung beschreibt die Verbindung zwischen Anlage, Heizkreis und Räumen. Sie belegt keinen aktuellen Wärmefluss. Ein Klick auf eine Messung öffnet die Entitätsdetails in Home Assistant. Die Zeitangabe zeigt die letzte Meldung in der Zeitzone des Browsers. Bei selten meldenden Sensoren kann auch ein unveränderter Zustand als veraltet erscheinen.

Bei ungespeicherten Änderungen bleibt die Vorschau ausgeblendet. Wenn das Speichern gelingt, aber der Abruf der Vorschau fehlschlägt, versucht die Übersicht den Abruf automatisch erneut. Während du ein Feld bearbeitest, kannst du eine inzwischen eingetroffene Geräteliste über **Aktualisierte Geräteliste anzeigen** übernehmen.

Beende vor einem Wechsel des Raumtyps die Steuerung und prüfe betroffene Fensterregeln. Sichere die Konfiguration. Beim Wechsel zum Beobachtungsraum entfallen Heizzeiten, Heizvorgaben und Heizentitäten. Individuelle Einstellungen entfernter Entitäten können verloren gehen. Bestehende Räume bleiben ohne Umstellung Heizräume.

## Raumklima und Lüftung im Entwicklungsstand

1. Wähle unter **Zuordnungen → Außenklima** die Außentemperatur und je nach Ausstattung relative und absolute Luftfeuchte. Unter **Räume** ordnest du die entsprechenden Innenfühler zu. Ohne Außenwerte bleibt die Raumansicht nutzbar.
2. Öffne **Übersicht → Raumklima und Lüftung**. Ein gültiger Absolutwert in g/m³ hat Vorrang. Andernfalls berechnet der Manager ihn aus Temperatur und relativer Feuchte desselben Messorts. Meldungen dürfen höchstens 30 Minuten alt sein und für die Berechnung höchstens fünf Minuten auseinanderliegen. Ohne eigenen Raumfühler kann die Thermostatmessung dienen. Bei 20 °C und 50 % ergeben sich etwa 8,6 g/m³.
3. Aktiviere bei Bedarf unter **Räume → Lüftung** die Empfehlungen. Wähle Fensterkontakte und Personen. Mindestens eine ausgewählte Person muss zu Hause sein. Gleiche Anfangs- und Endzeiten erlauben den ganzen Tag. Ohne verlässlichen Kontakt wird nur das Trocknungspotenzial ausgewiesen.
4. Passe Grenzen und Mindestdauer je Raum an. Bei geschlossenen Fenstern gilt anfangs eine Öffnungsschwelle von mehr als 1,2 g/m³ (innen minus außen). Den zusätzlichen Filter für die relative Außenfeuchte kannst du abschalten oder die Schwelle ändern (anfangs über 50 %). Ist ein Fenster offen und außen mehr absolute Feuchte als innen vorhanden, empfiehlt der Manager das Schließen, sobald die eingestellte Schließschwelle überschritten ist. Bei Gleichstand gibt es keinen neuen Hinweis. Die Mindestdauer bezieht sich auf den unveränderten Fensterzustand.

### Nachrichten je Raum

Die Hintergrundprüfung läuft alle fünf Minuten, auch ohne Benachrichtigungen. Das offene Panel zeigt aktuelle Messwerte unabhängig davon. Kontakt- und Anwesenheitswechsel lösen zusätzliche Prüfungen aus.

Für Nachrichten aktiviere **Lüftungsnachrichten** und wähle eine HA-Entität der Domäne `notify`. Ohne Ziel oder im Testbetrieb bleibt es bei der Anzeige. Die aktive Steuerung kann auch Heizkörper bedienen. Prüfe deshalb vor der Übernahme die Heizkonfiguration und bereits laufende Automationen auf mögliche Doppelmeldungen.

- Standardmäßig erfolgt ein Versandversuch je Wechsel zu „Öffnen“ oder „Schließen“. Wiederholungen sind optional. Eine Wiederholung erfolgt bei der ersten Prüfung nach Ablauf des Intervalls.
- Bei offenem Fenster und höchstens 2 °C außen startet die Kältefrist. Nach fünf Stunden (300 Minuten, einstellbar, 0 deaktiviert die Erinnerung) erinnert der Manager bei weiterhin gültigen Bedingungen ans Schließen. Vor dem Versand kontrolliert er Kontakt, Messwerte, Zeitfenster, Anwesenheit und Freigabe erneut. Das Schließen beendet die Frist.
- Um Doppelsendungen nach Neustarts zu vermeiden, speichert der Manager den Versandversuch vor dem Dienstaufruf. Ein Ausfall in diesem Moment kann eine Nachricht kosten. Bei Versandfehlern zeigt das Panel eine Warnung. Die Heizung läuft unabhängig weiter.

Der Manager öffnet keine Fenster. Eine Empfehlung löst keine Heizpause aus. Benachrichtigungsziele fehlen in Analyseexporten. Ein vollständiger Konfigurationsexport enthält sie und sollte vertraulich behandelt werden.

## Den ersten Raum einrichten

Für den eigenständigen Betrieb brauchst du weder eine bestehende Automation noch einen externen Zeitplan.

Lege einen Raum an, ordne seine Heizkörperthermostate zu und ergänze bei Bedarf einen externen Fühler und Fensterkontakte. Hinterlege die Heizzeiten. Prüfe im Testbetrieb die berechneten Sollwerte bei geöffnetem Fenster und beim nächsten Zeitwechsel.

**Im aktiven Betrieb kann die Integration reale Thermostate steuern.** Speichere mindestens einen Heizraum und wähle in der Übersicht **Steuerung aktivieren**. Lass das Eingabefeld für den eigenständigen Betrieb leer. Stelle sicher, dass keine andere Regel dieselben Geräte steuert.

Optional kannst du bisherige Heizregeln als kommagetrennte IDs angeben (z. B. `automation.heizung_bad, switch.schedule_buero`). Nur diese Regeln werden ausgeschaltet und laufende Automationsaktionen gestoppt. **Steuerung beenden** stellt deren vorherigen Ein/Aus-Zustand wieder her. Ohne Altregeln bleiben die zuletzt gesetzten Thermostatwerte bestehen. Prüfe nach einem Update den Betriebsmodus und die tatsächlichen Gerätezustände.

### Wenn die Steuerung nicht startet oder anhält

Beim manuellen Aktivieren prüft der Klima Manager alle Räume, bevor er alte Regeln ausschaltet. Unmittelbar vor den ersten Thermostatbefehlen prüft er erneut. Fehlt eine verwertbare Raumtemperatur oder kann ein Thermostat die geplante Aktion nicht ausführen, bricht die Übernahme ab. Ein bereits passender Sollwert ist in Ordnung.

Scheitert ein Gerätebefehl im Betrieb, stoppt die Steuerung **für alle Räume**. Alte Regeln können mehrere Räume gleichzeitig bedienen. Der Manager versucht deshalb, alle übernommenen Regeln gemeinsam wiederherzustellen. Bereits gesendete Thermostatwerte bleiben bestehen. Eine fehlende Messung im laufenden Betrieb kann dagegen zu einer Raumwarnung führen, ohne die gesamte Steuerung zu stoppen.

1. Lies den Hinweis in der Übersicht und prüfe in Home Assistant die Messwerte und die Erreichbarkeit des betroffenen Geräts.
2. Prüfe bei `Legacy restore pending` die genannten Automationen oder Zeitpläne. Der Manager versucht die Wiederherstellung alle 30 Sekunden erneut. Warte, bis die Wiederherstellung abgeschlossen ist.
3. Vergleiche die tatsächlichen Thermostatwerte und den Ein/Aus-Zustand der Altregeln mit dem gewünschten Betrieb. Aktiviere die Steuerung erst wieder, wenn die Ursache behoben ist. Gib die zu übernehmenden Regeln erneut an.

### Manuelle Temperatur bis zur nächsten Heizphase

Beim Setzen zählt die nächste Start- oder Endzeit des gerade aktiven Plans. Der Abwesenheitsplan gilt nur, wenn alle zugeordneten Personen sicher abwesend sind und dieser Plan Heizzeiten enthält. Sonst gilt der Normalplan. Die Ablaufzeit bleibt bei späteren Anwesenheitswechseln bestehen. Fehlt eine nächste Phase, wähle eine feste Dauer.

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

Das lokale Ereignisjournal umfasst höchstens 30 Tage und 20.000 Einträge. Ältere Ereignisse können daher auch bei längerer Recorder-Aufbewahrung fehlen. Die Auswertung nutzt den Home-Assistant-Recorder. Fehlen Werte, prüfe die Aufbewahrungsdauer und ob der Raumthermostat aufgezeichnet wird. Der Bericht schreibt Messwerte bis zur nächsten Meldung fort. Heizzeiten erlauben keine Verbrauchsberechnung.

Der Export überträgt keine Daten automatisch an einen KI-Dienst. Prüfe Dateien vor der Weitergabe. Auch pseudonymisierte Zeitpläne können Rückschlüsse auf Anwesenheit zulassen.

## Entwicklung und Fehlerberichte

Die folgenden Befehle prüfen die Logik sowie den Wochenplaneditor und die Dashboard-Karten mit simulierten Browser-Elementen. Nutze Python 3.12 und Node.js 22.12 oder neuer.

```sh
python3 -m unittest discover -s tests
python3 -m compileall -q custom_components
node tests/schedule_copy.js
node tests/cards.js
```

Die separaten [Home-Assistant-Tests](.github/workflows/ha-tests.yml) prüfen Einrichtung und WebSocket-Zugriffe in einer isolierten Testumgebung. Ein Test mit realen Geräten bleibt erforderlich. Bitte gib bei [Fehlerberichten](https://github.com/flopauw/klima-manager/issues) die Versionen von Home Assistant und Klima Manager, den Betriebsmodus und Schritte zur Reproduktion an. Veröffentliche keine privaten Exporte.

[MIT-Lizenz](LICENSE)
