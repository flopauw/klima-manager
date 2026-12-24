# Klima Manager erweitern

Planungsentwurf vom 24.12.2026 auf Basis von 1.0.2 (`016751b`). Die [Etappen](ROADMAP.md) sind Vorschläge. Freigegeben sind Etappen 1, 2a und 2b. Die weiteren Etappen und Änderungen an laufenden Anlagen sind nicht freigegeben.

## Umfang und Leitplanken

Gewünscht sind optionale Zentralheizungen mit unabhängig wählbarem Lesen und Steuern, Feuchtemessung, Lüftungshinweise, weitere Klimageräte und ein interaktives Dashboard für alle Funktionen. Die folgenden Grenzen, Bedienwege und Schwellen sind Vorschläge für die Abstimmung.

- Bestehende Räume, Geräte, manuelle Eingriffe, Wochenpläne, Fensterregeln, Urlaub und Altregeln behalten ihre Wirkung. Bei einem Update bleiben alle neuen Funktionen aus, auch bei bereits aktiver Heizungssteuerung.
- Die Einrichtung trennt Messquellen, Empfehlungen, Benachrichtigungen und Gerätefreigaben. Vorschau und Testbetrieb zeigen geplante Aktionen samt Begründung ohne Gerätebefehle oder Nachrichten. Eine fehlende optionale Quelle blockiert nur davon abhängige Entscheidungen.
- Ein Heizraum benötigt weiterhin ein Thermostat. Als Erweiterung einen ausdrücklich gewählten Beobachtungs- oder Klimaraum ohne Heizkörper zulassen. Er erzeugt keinen Heizbedarf und kein fiktives Heizthermostat. Eine leere Thermostatliste in einem bisherigen Heizraum bleibt ein Fehler.
- Home Assistant stellt die Geräte und Dienste bereit. Eigene Busprotokolle, Eingriffe in Brenner- oder Verdichterlogik und automatisches Öffnen von Fenstern liegen außerhalb des Entwurfs.

## Zentrale Wärmeversorgung

Je Anlage versorgte Räume zuordnen. Eine Ölheizung könnte Brennerstatus und Vorlauf liefern, eine Wärmepumpe Betriebsart, Vorlauf und Störung. Beide können eine freigegebene Heizanforderung unterstützen. Maßgeblich sind die tatsächlich verfügbaren Fähigkeiten der HA-Integration.

| Lesen | Steuern | Verhalten und Abnahme |
|---|---|---|
| Aus | Aus | Keine Quellen oder Ziele erforderlich. Die Raumregelung arbeitet wie bisher. |
| Ein | Aus | Messwerte mit Zeit und Störungen anzeigen. Auch bei Bedarf werden keine Zentralbefehle gesendet. |
| Aus | Ein | Nur bei einem dafür geeigneten, selbstständig abgesicherten Eingang eine zeitlich begrenzte Anforderung senden. „Angefordert, unbestätigt“ anzeigen. Keine Betriebsdaten voraussetzen oder Erfolg unterstellen. |
| Ein | Ein | Anforderung und Rückmeldung getrennt zeigen. Bei ausbleibender Bestätigung nach vereinbarter Frist warnen und weitere unsichere Befehle sperren. |

**Bedarf.** Zuerst pro Raum den gültigen Sollwert einschließlich Zeitplan, Abwesenheit, Urlaub, manueller Vorgabe, Fensterpause und Frostschutz bestimmen. Dann mit der gültigen Raumtemperatur und einer Ein- und Ausschaltschwelle vergleichen. Die Anlage erhält höchstens eine gemeinsame Anforderung. Solange ein zugeordneter Raum Wärme braucht, darf ein anderer sie nicht zurücknehmen. Die konfigurierte Fensterregel bleibt maßgeblich, einschließlich Pausentemperatur oder Aus und bestätigter Übersteuerung. Eine fehlende Messung bedeutet unbekannten Bedarf. Die Anzeige „Bereitschaft“ am Thermostat belegt weder Bedarf noch Wärmelieferung.

**Freigabe.** Je Anlagentyp erlaubte Ziele, Aktionen, Grenzen, Rücknahme, Mindestlaufzeit und Wiedereinschaltsperre vorab prüfen. Ohne benötigte Rückmeldung nur ein vom Hersteller dafür vorgesehenes Signal mit eigenständiger Schutzlogik und automatischem Ablauf zulassen. Andere Schreibprofile bei der Einrichtung ablehnen. Geräteinterne Schutzfunktionen, Warmwasser und Abtauung bleiben unter Anlagenkontrolle. Kein Schalten der Stromversorgung.

**Übergabe.** Bei Neustart Sperrfristen rekonstruieren, bei unklarem Zustand keine neue Anforderung auslösen. Bei Stopp, Verlust aller gültigen Bedarfsdaten oder Fehler die eigene Anforderung gemäß Anlagenprofil zurücknehmen oder sicher auslaufen lassen. Keine pauschale Abschaltung. Bei der Einrichtung klären, wie die Anlage weitere Verbraucher versorgt. Nur Profile freigeben, die fremde Anforderungen erhalten.

**Abnahme bei teilweisem Ausfall.** Raum A hat angefordert, sein Messwert fällt aus. Raum B hat sicher keinen Bedarf. A bleibt als unbekannt sichtbar. Allein daraus entsteht keine neue oder verlängerte Anforderung. Die bisherige Anforderung endet gemäß Übergaberegel. Eine gleichzeitige Anforderung eines externen Heizkreises bleibt wirksam. Offene Übergabe anzeigen und erneute Aktivierung bis zur Klärung sperren.

## Feuchte und Lüftung

Pro Raum und für draußen relative Feuchte in Prozent und absolute Feuchte in g/m³ unabhängig zuordnen. Direkte absolute Messwerte bevorzugen. Alternativ aus zeitlich passenden Temperatur- und relativen Feuchtewerten desselben Messorts berechnen. Quelle, Einheit, Alter und Berechnungsart anzeigen. Bei ungültiger Einheit, relativer Feuchte außerhalb 0–100 %, veralteten oder fehlenden Daten den betroffenen Wert als unbekannt behandeln. Ohne Außenvergleich bleibt die Innenanzeige nutzbar.

**Beispiel für die Entscheidung.** Innen 11,0 und außen 9,5 g/m³ ergeben 1,5 g/m³ Trocknungspotenzial. Trotz höherer relativer Außenfeuchte kann Lüften trocknen. Bei 11,5 g/m³ außen würde der Raum dagegen Feuchte aufnehmen.

### Referenz aus bestehenden HA-Automationen

Die folgenden konfigurierbaren Beispiele beschreiben drei eingesehene Regeln. Sie sind keine allgemeinen Empfehlungen für jedes Gebäude.

| Situation | Voraussetzungen zusätzlich zu aktivierter Empfehlung, Anwesenheit und freigegebenem Zeitfenster | Aktion |
|---|---|---|
| Öffnen | Fenster geschlossen, außen absolut trockener, Differenzsensor über 1,2 g/m³, relative Außenfeuchte über 50 %, Innentemperatur unter 2 °C | Alle 5 Minuten prüfen, zum Lüften auffordern und nach 5 Stunden ans Schließen erinnern. |
| Öffnen | Gleiche Feuchte- und Fensterbedingungen, Innentemperatur über 2 °C | Alle 20 Minuten prüfen und zum Lüften auffordern. |
| Schließen | Fenster offen und außen absolut feuchter als innen | Alle 5 Minuten prüfen und zum Schließen auffordern. |

### Umsetzung in Etappe 2b

1. Die Außenprüfung läuft alle fünf Minuten unabhängig vom Versand. Für die Kälteerinnerung nach fünf Stunden gilt als Voreinstellung eine Außentemperatur bis einschließlich 2 °C. Öffnen setzt eine Differenz innen minus außen über der eingestellten Schwelle voraus (anfangs 1,2 g/m³). Den Zusatzfilter für die relative Außenfeuchte kann der Nutzer einstellen und abschalten.
2. Öffnen, Lüften, Schließen und „keine Empfehlung“ je Raum unterscheiden. Getrennte Schwellen und eine Mindestdauer gegen häufiges Wechseln vorsehen. Bei Gleichstand keine neue Aufforderung. Ohne Kontakt nur das Trocknungspotenzial anzeigen.
3. Prüfintervall und Nachrichtentakt trennen. Pro Zustandswechsel einmal melden, Wiederholung und Ruhezeit konfigurierbar machen. Vor jeder Erinnerung Kontakt, Freigabe, Daten, Anwesenheit und Uhrzeit neu prüfen. Nach Schließen oder Widerruf ausstehende Nachrichten verwerfen. Nach Neustart keine doppelten Meldungen.
4. Ziele je Raum wählbar machen. Ohne Ziel nur im Dashboard empfehlen. Bestehende Automationen bleiben unangetastet. Vor parallelem Versand auf mögliche Doppelmeldungen hinweisen. Eine Empfehlung löst keine Fensterpause aus, dafür gilt der tatsächliche Kontakt.

## Weitere Geräte

| Rolle | Mögliche HA-Anbindung | Geplante Bedienung |
|---|---|---|
| Klimaanlage | `climate` mit unterstütztem Modus | Kühlen mit Solltemperatur, optional Trocknen oder Heizen |
| Luftentfeuchter | `humidifier` mit passender Geräteklasse | Oberhalb des Zielbands trocknen, mit Abstand zur Einschaltschwelle stoppen |
| Luftbefeuchter | `humidifier` mit passender Geräteklasse | Unterhalb des Zielbands befeuchten, rechtzeitig vor dem oberen Grenzwert stoppen |
| Weitere Geräte, etwa Ventilatoren | Eigenes geprüftes Profil, z. B. `fan` | Nur unterstützte Stufen anbieten. Luftbewegung allein belegt keinen Luftaustausch. |

Je Gerät Anzeige und aktive Steuerung getrennt freigeben. Ein physisches Gerät hat genau eine steuernde Zuordnung, auch bei mehreren Betriebsarten. Fehlende Fähigkeiten sperren die jeweilige Aktion mit Erklärung. Bei einem gemeinsamen Gerät die Anforderungen vor dem Senden zusammenführen.

**Konfliktfälle für die Abnahme**

- Bei wirksamer Fensterpause ruhen auch Kühlung, Be- und Entfeuchtung. Eine im Admin-Panel bestätigte Übersteuerung der Heizpause gilt wie bisher für höchstens zwei Stunden und geht in den zentralen Wärmebedarf ein. Sie gibt keine weiteren Geräte frei. Ein anderer Raum darf weiterhin Wärme anfordern.
- Bei gleichzeitigem Heiz- und Kühlwunsch im selben Raum oder gegensätzlichen Anforderungen an eine reversible Anlage keine widersprüchlichen Befehle senden. Frostschutz priorisieren, sonst Konflikt anzeigen und den Betriebsartwechsel sperren.
- Trocknungsmodus und Entfeuchter nach festgelegter Priorität auswählen. Befeuchtung und Trocknung gegenseitig sperren. Bei Messausfall keine neue Aktion starten, bereits laufende Aktionen nach sicherer Übergaberegel beenden.

## Interaktives Dashboard

Vorschlag für eine gemeinsame Startansicht auf Basis der bestehenden Lovelace-Karten. Nur konfigurierte Funktionen belegen Platz. Die Detailansicht behält Raum und Filter bei der Rückkehr zur Übersicht bei.

| Einstieg | Sichtbar | Interaktion |
|---|---|---|
| Haus | Test/aktiv, Wärmebedarf, Fensterpausen, Störungen, ausstehende Wiederherstellung | Status antippen, um die betroffenen Räume zu filtern. Störung mit Ursache und nächstem Schritt öffnen. |
| Räume | Ist, Soll, Grund der Regelung, Feuchte, nächste Heizphase und Geräte | Raum öffnen, Sollwert bis zur nächsten Phase ändern, zur Automatik zurückkehren. Als Admin zusätzlich feste Dauer oder dauerhafte Vorgabe wählen. |
| Lüftung | Innen- und Außenwerte, Differenz, Kontakt, Empfehlung und Sperrgrund | Begründung öffnen, Erinnerung für diesen Raum pausieren und wieder aufnehmen. |
| Anlage und Geräte | Bedarf je Raum, Befehl, Rückmeldung, Betriebsart, Sperrzeit | Zugeordnete Räume anzeigen, freigegebene Modi und Zielwerte im zulässigen Bereich ändern. |
| Planung | Normal- und Abwesenheitsplan, Urlaub, Fensterregeln | Wirksame Regel ansehen. Berechtigte öffnen Bearbeitung oder Kopieren im Admin-Panel. |
| Verlauf und Analyse | Messwerte, Sollwerte, Entscheidungen und Datenlücken | Raum und Zeitraum wählen, Ursachen nachvollziehen, als Admin zum Analyseexport wechseln. |
| Verwaltung | Gerätezuordnung, Personen, Benachrichtigungen, Altregeln und Betriebsstatus | Als Admin Einrichtung, Vorschau, Aktivierung und Beenden mit Folgenbestätigung öffnen. |

**Beispielablauf.** Auf „Lüften empfohlen“ tippen, den Raum wählen und die Differenz prüfen. Nach dem Öffnen wechselt die Anzeige durch den Kontakt auf „Fenster offen“. Greift die Fensterregel, ist die normale Sollwertänderung gesperrt. Wird die Außenluft feuchter, erscheint der Schließhinweis. Nach dem Schließen verschwindet er und der gültige Raumplan ist wieder sichtbar.

**Abnahme.** Auf Telefon und Tablet ohne horizontales Scrollen bedienbar, per Tastatur erreichbar, Zustände mit Text und Einheit erkennbar. Ausstehende Aktionen gegen Doppelklick sperren, Fehler sichtbar machen. Server prüft Berechtigung und Freigabe auch bei direktem Aufruf. Für normale Nutzer gelten die HA-Rechte der jeweiligen Entität, auch für Gerätemodi und Messwertverlauf. Interner Manager-Verlauf, Export, Sondervorgaben und Freigaben bleiben im Admin-Bereich. Keine Admin-Daten über allgemein sichtbare Kartenattribute ausgeben.

### Live-Schema als Einstieg

Quelle ist [Simon Oberstedts Beschreibung des Heizungs-Dashboards](https://www.simon42.com/waermepumpe-claude-home-assistant/) vom 20.12.2026, insbesondere die Abschnitte 5 und 6 und die Erläuterung zur Karte. Der Artikel bettet [Video 1](https://youtu.be/5ID105Gso8A) ein und verweist zur Heizungsoptimierung auf [Video 2](https://youtu.be/DC5MAw6Ny0M). Die Videos selbst wurden nicht gesichtet.

**Beispielansicht mit fiktiven Daten**

```text
Letzte 24 h    Bereitschaft ── Heizen ── Warmwasser ── Heizen
Jetzt          Heizen · Vorlauf 38 °C · Rücklauf 32 °C

Wärmepumpe ─┬─ Puffer ─┬─ Heizkreis 1 · Pumpe aktiv ── EG  21,1 °C  2/5 Heizkörper
            │          └─ Heizkreis 2 · Mischer öffnet ─ OG  20,6 °C  1/4 Heizkreise
            └─ Warmwasserspeicher 48 °C

Raumklima      1 Lüftungshinweis · 1 Fensterpause
```

- Oben steht der Betriebsverlauf der letzten 24 Stunden mit Lücken für unbekannte Zeiträume. Im Schema führen Vor- und Rücklauf vom Erzeuger über die tatsächlich zugeordneten Speicher, Pumpen und Mischer bis zu den Heizkreisen und zurück. Nur konfigurierte Verbindungen darstellen. Für Öl den Kessel und bei vorhandener Rückmeldung den Brenner zeigen. Ohne Zentralanlage direkt mit Räumen beginnen.
- Rechts je Etage die mittlere Temperatur aus gültigen Werten beheizter Räume, Zahl aktiver Verbraucher von allen zugeordneten, fehlende Rückmeldungen sowie gemessenen Vor- und Rücklauf anzeigen. Jeden Raum einmal zählen. Mindestens ein bestätigter aktiver Verbraucher hebt die Etage mit Symbol und Text hervor. Auf schmalen Displays dieselbe Reihenfolge untereinander zeigen.
- Ein Messwert öffnet den HA-Detaildialog samt verfügbarem Verlauf. Eine Etage filtert die Raumliste, ein Heizkreis zeigt angeschlossene Räume und deren Bedarf. Unter dem Schema lassen sich Ventilöffnungen, Betriebsphasen und Raumtemperaturen zeitgleich vergleichen. So wird sichtbar, ob trotz Anforderung Wärme in den Räumen ankommt. Fehlende Messungen ausdrücklich kennzeichnen.
- Nur aktuelle Fehler einblenden. Strömungsrichtung und laufende Komponenten nur bei passender Telemetrie animieren. Ohne Rückmeldung bleibt die Darstellung statisch. Reduzierte Bewegung respektieren. Bei einer Messwertänderung nur betroffene Werte und Aggregate aktualisieren. Laufende CSS-Animationen dürfen keinen vollständigen Neuaufbau auslösen.
- Vorschlag für die Integration ist eine Erweiterung der eigenen Karten ohne zusätzliche Pflichtkarte. Die im Artikel eingesetzte HTML Jinja2 Template Card dient als Gestaltungsbeispiel. Die konkrete Zuordnung der Komponenten gehört in die Administration. Das Schema darf keine Anlage aus Gerätenamen erraten.
