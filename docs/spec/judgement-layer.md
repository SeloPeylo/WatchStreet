# Entscheidungsebene: Prognosen, Prinzipien, Umdeutung

Stand 27. Dezember 2026 · **Entwurf, nichts davon ist gebaut.** Vertieft Schritt 3 aus
[`product-vision.md`](product-vision.md) (Abschnitte 4 und 7). Grundlage sind Konzepte aus einem
früheren Entwurf für ein Entscheidungsjournal, zugeschnitten auf das vorhandene Datenmodell.

## 1. Drei Fragen

| Teil | Frage | Heute | Es fehlt |
|---|---|---|---|
| **A Prognosen** | Trifft ein, was ich erwarte, und bedeutet meine Sicherheit etwas? | Annahme mit Kriterium, Prüfdatum, Status | Wahrscheinlichkeit, festes Ergebnis, Auswertung |
| **B Prinzipien** | Verletzt dieser Kauf eine Regel, die ich mir selbst gegeben habe? | Kursschwelle und Mindestreichweite je Position | eigene Regeln, Prüfung vor dem Eintrag |
| **C Umdeutung** | Habe ich nur die Begründung geändert, nicht die Fakten? | Änderungen stehen im Protokoll, als Fliesstext | strukturierte Änderung, Abgleich mit neuen Fakten |

Es gelten die bestehenden Grundsätze: keine Empfehlung, kein Signal, kein LLM in der Auswertung.
Die Anwendung hält dem Nutzer nur vor, was er selbst eingetragen hat. Sie sperrt nie einen Eintrag.

## 2. Teil A – Prognosen

### 2.1 Warum der Status nicht genügt

`ThesisAssumption.status` beschreibt die laufende Beweislage und darf wechseln. Ein Ergebnis fällt
einmal, zu einem vorher festgelegten Termin. Beides in einem Feld ergäbe eine Trefferquote, die
sich nachträglich verschieben lässt. Der Status bleibt deshalb, wie er ist; die Prognose kommt dazu.

Ebenso getrennt bleiben **Wirkungsstärke** („Gold reagiert stark auf den Realzins“) und
**Überzeugung** („ich bin zu 80 % sicher“). Ausgewertet wird nur die Überzeugung.

### 2.2 Tabelle `assumption_forecasts` (nur anfügen)

| Feld | Bedeutung |
|---|---|
| `assumption_id` | Annahme |
| `probability` | 0,05 bis 0,95 in Schritten von 0,05: „hält bis zum Prüfdatum“ |
| `criterion`, `review_by` | Kopie zum Zeitpunkt der Prognose; beide Pflicht |
| `basis` | Begründungsart, genau eine (2.3) |
| `provenance` | `self` oder `authority` (übernommen aus Buch, Interview, Börsenbrief) |
| `recorded_at` | setzt der Server, nie der Nutzer |
| `outcome` | leer, `held`, `broke`, `unclear` |
| `outcome_reason`, `resolved_at` | Begründung (mindestens `MIN_REASON_CHARS`) und Zeitpunkt |
| `replaced_by` | Nachfolger, falls die Prognose geändert wurde |

Regeln:

1. Höchstens eine offene Prognose je Annahme.
2. Wer Wahrscheinlichkeit, Kriterium oder Prüfdatum ändert, schreibt eine neue Zeile. Die alte
   bekommt `replaced_by`, bleibt sichtbar und zählt als „ersetzt“. `update_assumption_test`
   schreibt damit nicht mehr nur ins Änderungsprotokoll. In den letzten `FORECAST_MIN_LEAD_DAYS`
   (30) Tagen vor dem Prüfdatum ist die Prognose gesperrt: Sonst liesse sich eine absehbar falsche
   kurz vor dem Termin durch Ersetzen aus der Wertung nehmen.
3. Ein Ergebnis lässt sich erst ab `review_by` eintragen. Ausnahme: Das Kriterium ist vorher
   eindeutig verletzt, dann ist `broke` jederzeit möglich.
4. Ein Ergebnis ist endgültig. Ein Tippfehler wird mit neuem Eintrag und Begründung korrigiert.
5. In die Auswertung geht nur ein, was mindestens `FORECAST_MIN_LEAD_DAYS` vor dem Prüfdatum
   eingetragen wurde. Prognosen mit kürzerer Frist sind erlaubt, zählen aber nicht. Ein vorzeitiges
   `broke` zählt nach derselben Regel, gemessen am Prüfdatum: Schnelle Irrtümer fallen nicht heraus.
6. Annahmen ohne Wahrscheinlichkeit bleiben erlaubt; sie zählen nicht. Bestehende werden nicht
   nachträglich geschätzt.

### 2.3 Begründungsarten

`cost` Kostenposition · `balance_sheet` Bilanz und Verwässerung · `management` Menschen ·
`geology` Lagerstätte · `valuation` Bewertung · `macro` Makro und Rohstoffpreis ·
`jurisdiction` Genehmigung und Land

Sieben Werte sind die Obergrenze: Bei mehr wird jede Gruppe zu klein für eine Aussage.

### 2.4 Auswertung (`analysis/calibration.py`, rein)

| Grösse | Rechnung | Anzeige |
|---|---|---|
| Trefferquote | `held / (held + broke)` | immer mit Anzahl und 95-%-Intervall (Wilson) |
| Kalibrierung | je Stufe (< 50, 50–69, 70–89, ≥ 90 %): mittlere Prognose gegen eingetroffenen Anteil | Tabelle, keine angepasste Kurve |
| Brier-Wert | Mittel von `(probability − eingetroffen)²` | neben dem Vergleichswert `q · (1 − q)`, `q` = eigene Trefferquote |
| Vermieden | Anteil `unclear` und Anteil ersetzter Prognosen | immer neben der Trefferquote |

Aufgeschlüsselt nach `basis` und nach `provenance`. Unter `CALIBRATION_MIN_RESOLVED` (10)
aufgelösten Prognosen zeigt eine Gruppe nur „zu wenige Fälle (n von 10)“, keine Quote.

Rechenbeispiel, zugleich Testfall: zehn Prognosen mit 80 %, sechs treffen ein. Trefferquote 60 %,
Intervall 31–83 %. Brier 0,28 gegen Vergleichswert 0,24. Der Text dazu: „Du warst zu sicher: Mit
80 % angesetzt, 60 % eingetroffen. Zehn Fälle sind noch wenig.“

Mehrere Annahmen derselben These treffen oft gemeinsam ein. Die Ansicht nennt deshalb auch die Zahl
der beteiligten Thesen; das Intervall unterstellt unabhängige Fälle und ist eher zu schmal.

### 2.5 Überlegung und Ergebnis getrennt

Nach einem vollständigen Verkauf fragt die Anwendung einmal: War die Überlegung richtig, falsch
oder unklar? Tabelle `decision_reviews`: `decision_id`, `reasoning`, `lesson`, `recorded_at`. Das
Ergebnis kommt aus `snapshot["realized"]`. Gezeigt wird eine Vierfeldertafel (Überlegung × Gewinn
oder Verlust); interessant sind „falsch, aber Gewinn“ und „richtig, aber Verlust“.

## 3. Teil B – Prinzipien

### 3.1 Regel als Formular, nicht als Formelsprache

Tabelle `principles`: `name`, `figure`, `operator` (`<`, `<=`, `>`, `>=`), `threshold`, `days`
(nur Makro-Reihen), `severity` (`note`, `warning`), `active`, `created_at`. Eine Regel beschreibt,
was gelten **soll**. Wird sie geändert, entsteht eine neue; die alte wird inaktiv.

Startumfang der Grössen, als deklarative Tabelle mit Name, Einheit und Herkunft:

| Grösse | Quelle | Vorhanden |
|---|---|---|
| Positionsgewicht nach dem Kauf | Bestände, Kurse, Wechselkurse | **nein**, siehe 3.4 |
| Reichweite der Kasse in Monaten | `runway_months` | ja |
| Finanzierungslücke | `funding_gap` | ja |
| Anteil ungeprüfter Kennzahlen des Unternehmens | `is_unproven` | berechenbar |
| Zahl widerlegter Annahmen der These | `ThesisAssumption.status` | ja |
| Makro-Reihe, optional „seit n Tagen“ | `services/macro` | ja |

Dieselbe Struktur aus Grösse, Operator, Schwelle und Dauer erfüllt die offene Anforderung
„maschinenlesbares Kriterium einer Annahme“ aus dem sechsten Review-Durchlauf. Sie wird deshalb
einmal gebaut (`analysis/conditions.py`) und von beiden genutzt.

### 3.2 Drei Ergebnisse

`eingehalten`, `verletzt`, `nicht prüfbar`. Eine fehlende Zahl ist nie „eingehalten“; die Anzeige
nennt, was fehlt. Beruht das Ergebnis auf einer ungeprüften Zahl, steht das dabei.

### 3.3 Ablauf

1. `POST /api/v1/portfolio/precheck` nimmt den geplanten Kauf oder Nachkauf, speichert nichts und
   liefert je aktiver Regel das Ergebnis mit den verwendeten Werten.
2. Das Formular zeigt Verletzungen und Nicht-Prüfbares und verlangt den Satz „So verliere ich hier
   Geld“ (mindestens `MIN_REASON_CHARS`).
3. Beim Speichern rechnet der Server neu und legt Ergebnis, Werte und Satz in
   `decision.snapshot["principles"]` und `["loss"]` ab. Eine Verletzung ohne ausdrückliche
   Bestätigung ergibt 422 mit der Liste; mit Bestätigung wird gespeichert.
4. Gab es früher einen Kauf mit derselben Verletzung, steht er mit seinem Ergebnis daneben. Einmal,
   an dieser Stelle; keine Glocke, keine Wiederholung.

Auswertung je Prinzip: wie oft geprüft, verletzt, nicht prüfbar, dazu die realisierten Ergebnisse
der verletzenden Käufe. Unter zehn Fällen nur die Liste, keine Quote.

### 3.4 Vorbedingung: Gewichte in einer Währung

`GET /portfolio` addiert `market_value` heute über alle Positionen, ohne die Währung umzurechnen;
dasselbe gilt für `realized`. In einem Depot mit CAD-, AUD- und USD-Werten sind `total_value` und
`weight` damit falsch. Das ist ein Fehler im Bestand und vor Teil B zu beheben.

Lösungsvorschlag (nicht gebaut):

- Eine Basiswährung als Einstellung, Vorgabe EUR. Umgerechnet wird mit den gespeicherten FRED-Reihen
  (`DEXUSEU`, `DEXCAUS`, `DEXUSAL`), die der Chart-Bereich schon nutzt; das Kursdatum steht dabei.
- Verkäufe zählen mit dem Kurs vom Verkaufstag. Währungsgewinne seit dem Kauf sind dann nicht
  enthalten, das muss an der Zahl stehen.
- Fehlt ein Aktien- oder Wechselkurs, wird die Position genannt und nicht mitgezählt. Gewichte sind
  dann unbekannt, nicht null, ausser alle Positionen haben einen Kurs und dieselbe Währung.
- Tests legen ihre Wechselkurse selbst an: Die PostgreSQL-Testdatenbank enthält keine Makro-Reihen.

## 4. Teil C – Umdeutung

### 4.1 Definition

**Neue Begründung** ist eine Änderung von Absicht, These oder Ausstiegsbedingung einer Position
(`kind = "adjust"`) oder eine ersetzte Prognose, deren Kriterium oder Prüfdatum sich geändert hat.
Eine geänderte Wahrscheinlichkeit allein zählt nicht: Umdenken ist erlaubt.

**Neuer Fakt** ist nach der vorigen Begründung hinzugekommen und eines von beidem:

- eine Kennzahl des Unternehmens oder seiner Objekte (`Fact.recorded_at`), die nicht ungeprüft ist
  und einen anderen Wert hat als ihr Vorgänger,
- eine neue Evidenz an der These (`ThesisLink.created_at`) mit `supports` oder `contradicts`.

Der Aktienkurs ist kein neuer Fakt. Gerade er löst Umdeutungen aus; seine Änderung im selben
Zeitraum steht deshalb als Zusammenhang daneben.

**Hinweis** erscheint ab zwei neuen Begründungen in Folge ohne neuen Fakt seit der ersten
Begründung: „Zweimal neu begründet seit 3. März, keine neue belegte Zahl. Kurs seitdem −18 %.“

### 4.2 Umsetzung

`adjust_holding` schreibt die Änderung heute als Text in `reason`. Künftig zusätzlich
`snapshot["change"] = {"intent": [alt, neu], …}`, nur für tatsächlich geänderte Felder. Das braucht
keine Migration. Ältere Einträge haben das Feld nicht und werden nicht ausgewertet; aus dem
Fliesstext wird nichts zurückgelesen.

Die Berechnung liegt rein in `analysis/drift.py`, sortierte Begründungen und Fakten hinein, Hinweis
oder nichts heraus. Anzeige an der Position und in der Monatsübersicht. Ein Klick zeigt beide
Fassungen nebeneinander.

Thesentitel und -aussage lassen sich derzeit nicht bearbeiten. Kommt das hinzu, muss die Änderung
mit altem und neuem Text protokolliert werden und zählt hier mit.

## 5. Reihenfolge

Was sich nicht nachträglich erheben lässt, kommt zuerst. Auswertungen können warten, Daten nicht.

| Schritt | Inhalt | Migration |
|---|---|---|
| 1 | Prognosen erfassen und auflösen (2.2), strukturierte Änderung (4.2) | ja |
| 2 | Hinweis auf Umdeutung (Teil C) | nein |
| 3 | Währungsumrechnung im Depot (3.4) | nein |
| 4 | Prinzipien und Vorab-Prüfung (Teil B) | ja |
| 5 | Kalibrierung (2.4), Vierfeldertafel (2.5) | ja |

Jeder Schritt ist einzeln nutzbar, bringt Tests und Handbuchabschnitt mit und besteht `make check`.

## 6. Abnahme

| Nr. | Fall | Erwartet |
|---|---|---|
| A1 | Prognose 80 %, zwei Tage vor dem Prüfdatum auf 95 % geändert, trifft ein | Änderung abgelehnt (gesperrt), 80 % werden gewertet |
| A2 | Ergebnis `held` vor dem Prüfdatum | abgelehnt |
| A3 | zehn Prognosen zu 80 %, sechs eingetroffen | 60 %, Intervall 31–83 %, Brier 0,28 gegen 0,24 |
| A4 | neun aufgelöste Prognosen in einer Gruppe | „zu wenige Fälle (9 von 10)“, keine Quote |
| B1 | Regel „Reichweite ≥ 12“, keine Kassendaten | nicht prüfbar, mit Nennung der fehlenden Zahl |
| B2 | Kauf verletzt eine Regel, ohne Bestätigung | 422 mit Liste, kein Eintrag |
| B3 | derselbe Kauf mit Bestätigung und Satz | gespeichert, Ergebnis im Protokoll |
| B4 | Regel später geändert | alte Protokolleinträge unverändert |
| C1 | drei Begründungen, nur der Kurs ändert sich | Hinweis |
| C2 | wie C1, dazwischen eine belegte Kennzahl mit neuem Wert | kein Hinweis |
| C3 | wie C1, dazwischen nur ein ungeprüfter Import | Hinweis |
| C4 | nur die Kursschwelle geändert | zählt nicht als Begründung |

## 7. Bewusst nicht

Gesamtnote für den Nutzer, Rangliste, Serienzähler, wiederholte Erinnerungen, Sperre eines Kaufs,
automatisch geschätzte Wahrscheinlichkeiten, Auflösung durch einen Agenten. Ein Agent darf eine
Evidenz vorschlagen; ob eine Annahme gehalten hat, entscheidet der Nutzer.

## 8. Offene Entscheidungen

| Nr. | Frage | Vorschlag |
|---|---|---|
| 1 | Wahrscheinlichkeit Pflicht bei neuen Annahmen? | nein, sonst werden Annahmen gar nicht erst eingetragen |
| 2 | Vorlauf von 30 Tagen richtig? | ja; für kürzere Termine keine Wertung |
| 3 | Passen die sieben Begründungsarten? | vor Schritt 1 festlegen, spätere Änderungen zerreissen die Gruppen |
| 4 | Basiswährung des Depots | Einstellung, Vorgabe EUR |
| 5 | Unternehmen ohne Objekt, etwa Softwarefirmen | nicht Teil dieses Entwurfs; Teile A und C funktionieren für sie, `basis` bräuchte einen Wert mehr und damit den Verzicht auf einen anderen |
