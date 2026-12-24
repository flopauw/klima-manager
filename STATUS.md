# Arbeitsstand vom 24.12.2026

Auf `main` (Basis `3a5fb0f`) wurde die geprüfte Dokumentation aus `591f5a1` übernommen. Die Erweiterungen für den Klima Manager bleiben Entwürfe. Der Softwarestand ist weiterhin 1.0.2.

- [PROJECT.md](PROJECT.md) beschreibt die optionalen Funktionen, das Live-Dashboard und die Abnahmekriterien. [ROADMAP.md](ROADMAP.md) ordnet die Umsetzungsvorschläge, Prüfungen und offenen Entscheidungen. Außer diesen Dokumenten wurde nur dieser Status aktualisiert.
- Abgeglichen mit der Raumregelung, dem Übernahmeverfahren, den Karten, dem Admin-Panel, drei bestehenden Lüftungsautomationen und dem verlinkten Simon42-Artikel. Die Videos selbst waren nicht abrufbar. Die direkte visuelle Gegenprüfung bleibt offen.
- Unabhängige Nachprüfung zu Fensterübersteuerung, Teilausfall, fremden Wärmeanforderungen und Zugriffsrechten bestanden. Relative Links, Tabellen und Feuchtebeispiel geprüft. Keine Implementierung, keine Laufzeit- oder Anlagentests und keine Änderung an Home Assistant.
- Nächster Schritt ist die Abstimmung des vorgeschlagenen Raum- und Anlagenmodells und der Lüftungsgrenzen. Vor aktiver Steuerung fehlen konkrete Geräteprofile und eine gesonderte Freigabe zur Umsetzung.

Aus dem [vorigen Arbeitsstand](https://github.com/flopauw/klima-manager/blob/016751b/STATUS.md) bleibt die Kontrolle der nächsten Heizphasen und des Fehlerprotokolls nach dem Neustart außerhalb dieses Planungsauftrags.
