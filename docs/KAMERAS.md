# Kameras und Livebild

Dieses Dokument beschreibt die Außenkameras im Modell, ihre Sichtfelder, das Kamerafenster und die
Auswahl des Livestreams. Code: `cameras.mjs` (Browser), `streams.py` (Launcher).

## Was das Kamerafenster zeigt

Ein Klick auf eine Kamera im 3D-Modell oder der Knopf **Cameras** öffnet das Fenster. Links läuft
der Livestream, rechts zeigt der Zwilling dieselbe Ansicht: aus der Einbaulage der gewählten Kamera,
im Bildformat und mit dem Sichtfeld ihrer Optik. **Overlay** legt den Zwilling halbdurchsichtig über
das Livebild. In der Hauptansicht zeichnet ein Rahmen den Sichtkegel der gewählten Kamera.

Schwenk, Neigung, Zoom und die Frage, welche Kamera der Stream gerade zeigt, stehen nicht in der
öffentlichen Telemetrie. Diese Werte stellt man im Fenster so ein, dass der Zwilling zum Livebild
passt; sie werden je Kamera gespeichert (`localStorage iss.cams`).

Jede Kamera bringt ihren Stream mit (v1.17): CP3, CP8, CP9, CP13 und die MSS-Kameras zeigen den
NASA-Stream „Live Video“ (NASA schaltet darin selbst zwischen den Kameras um; welche gerade läuft, steht
nicht in der Telemetrie), die Harmony-HD-Kamera den NASA-HD-Stream, die drei Sen-Kameras SpaceTV-1.
Wer in der Liste einen anderen Stream oder einen eigenen Link wählt, ändert ihn für alle Kameras
derselben Zuordnung.

**Calibrate** öffnet das Kalibrierfeld (`calib-panel.mjs`, Beschreibung in
`MODELL_UND_KALIBRIERUNG.md`): Videoverzögerung, Gelenk-Nullpunkte und ein Feinversatz der Kamera
(`dx`/`dy`/`dz` in m entlang rechts/oben/hinten, `roll` in Grad), falls die Einbaulage nicht genau stimmt.

## Kameras und Einbaustellen

| Kamera | Einbaustelle | Beleg | Lage im Modell |
|---|---|---|---|
| CP8 | P1 außen, Zenit | NASA DOUG Stage 75-7 (Kette CP8_CAMERA_STANCHION … CP8_VCSA_eye); Livebild 10.11.2026 | DOUG |
| CP9 | P1 außen, Nadir | NASA DOUG | DOUG |
| CP3 | S1 außen, Nadir, direkt innen neben ELC-4 | NASA DOUG | DOUG |
| CP13 | Destiny, Zenit Steuerbord, Trägerrohr nach Steuerbord | NASA DOUG; Livebild 24.11.2026 (LEE von Canadarm2 zeigt auf die Kamera) | DOUG |
| Harmony HD | vorderes Ende von Harmony, Blick nach vorn | Beschreibung des NASA-Streams „High-Definition Views“ | angenähert |
| Sen SpaceTV-1 (3 Kameras) | Bartolomeo an Columbus | Sen | angenähert |
| Canadarm2 LEE (2) | seitlich an beiden LEE, Blick aus dem Greifer | NASA DOUG (CLA_1/CLA_2, Leuchte 0,41 m neben der Achse, 0,35 m hinter der Stirnfläche); Livebild 24.11.2026 | Lage DOUG, Gehäuse geschätzt |
| Canadarm2 Ausleger (2) | Ausleger B 2,66 m vor dem Ellbogen, Ausleger A 2,65 m dahinter | NASA DOUG (CLPA_1/CLPA_2) | DOUG |
| Dextre (2) | beiderseits des oberen Rumpfs | NASA DOUG (SPDM_CLPA_1/2) | DOUG |
| MBS | vorn am MBS, an der POA-Strebe | NASA DOUG (MBS_CAMERA_*) | DOUG |

Jede Kameragruppe der NASA (ETVCG) trägt auf einem Trägerrohr einen Schwenk-Neige-Kopf mit
SD-Kamera, Leuchte und seit 2016 einer HD-Kamera. So ist sie auch im Modell gebaut.

**Kameraketten aus DOUG (v1.21).** `tools/doug_cameras.mjs` rechnet die Knoten des DOUG-Pakets in die
Befestigungssysteme des Modells um und schreibt `DOUG_RIGS` in `cameras.mjs`. Jede schwenkbare Kamera ist
dort eine Kette wie in DOUG: Trägerrohr (Fuß bis Schwenkgehäuse, bei den ETVCG 1,3 m), Schwenkgelenk um die
Rohrachse, Neigeachse 0,65 m über dem Schwenkgehäuse, Auge 0,18 m seitlich auf der Neigeachse (HD-Kamera
0,38 m, Leuchte auf der anderen Seite). Schwenk und Neigung im Fenster sind damit die echten Gelenkwinkel
(DOUG-Kamerazuordnung: Schwenk −180° bis 160°, Neigung ±90°; 0/0 = NASA-Nullstellung), und das Auge wandert
wie an der echten Kamera mit. Blickrichtung = −x des DOUG-Augsystems, Bildoben = +z. Geprüft: In der
Paketpose (Schwenk −180°, Neigung 90°) liegen die Augpunkte auf 5 mm bei DOUG; das Livebild von CP13 vom
24.11.2026 passt bei Schwenk −8,5°, Neigung −29,5° mit 4,5° Restrollen (`tests/test_cameras.mjs`).
Bis v1.20 drehte sich der Kopf um den festen Augpunkt der Paketpose; dort lag CP13 bei dieser Ansicht
0,35 m zu weit hinten. Gespeicherte Schwenk-, Neige- und Rollwerte dieser Kameras setzt v1.21 einmalig
zurück. Die Gehäusemaße stehen nicht in den Knotendaten und sind nach Fotos geschätzt.

`pruefwerkzeuge/camshot.mjs` nimmt eine Zwillingsansicht ohne Python auf (Node und Playwright), zum Beispiel
mit Telemetrie aus dem Broker: `node pruefwerkzeuge/camshot.mjs bild.png cp13 -8.5 -29.5 61 --roll 4.5 --tm tm.json`.

## Sichtfelder

| Optik | Bildformat | Sichtfeld weit | Sichtfeld tele | Quelle |
|---|---|---|---|---|
| SD-Kamera der ETVCG | 4:3 (NTSC) | 77° × 61° | 10° × 8° | NASA, External Television Camera Group (NTRS 20150003019) |
| HD-Kamera EHDC (Nikon D4, 28-300 mm, 2×-Konverter) | 16:9 (720p) | 36° horizontal, 20,7° senkrecht | 3,4° horizontal, 1,9° senkrecht | NASA, External High Definition Camera (NTRS 20140009959) |
| Kameras an Canadarm2, Dextre, MBS | 4:3 | 52° × 40° | 6° × 4° | NTRS 20150003019 |
| Sen, Nadirkamera | 16:9 | 32° × 18° (fest) | | aus Sens Angabe 240 km Bildbreite bei etwa 415 km Höhe |
| Sen, Horizont- und Andockkamera | 16:9 | 60° bzw. 45° senkrecht | | **Schätzung**, keine veröffentlichten Werte |
| Harmony HD | 16:9 | 50° senkrecht | | **Schätzung** |

Das Fenster zeigt das Sichtfeld als „horizontal × senkrecht“. Der Zwilling wird im Bildformat der
Optik gezeichnet und so in den 16:9-Rahmen des YouTube-Spielers eingepasst, wie der Stream ein
4:3-Bild zeigt (seitliche Balken). Nur so decken sich Livebild und Zwilling in der Überlagerung.

**Verzeichnung.** Alle NASA-Kameras haben geradlinig abbildende Zoomobjektive, keine Fischaugen.
Der Zwilling rechnet mit einer idealen Lochkamera. Die tonnenförmige Verzeichnung am kurzen Zoomende
ist nicht veröffentlicht und wird nicht nachgebildet; am Bildrand können Livebild und Zwilling
deshalb um einige Bildpunkte auseinanderliegen. Für Sens Horizontkamera (Weitwinkel) ist die
Abbildung unbekannt.

**Prüfung am Livebild.** Im NASA-Bild von CP8 vom 10.11.2026 (4:3, also SD-Kamera) ist der 8,1 m
lange Dragon in etwa 22 m Entfernung 230 von 645 Bildzeilen hoch. Das ergibt ein senkrechtes
Sichtfeld von etwa 58°, also fast das weite Zoomende von 61°. Bis v1.14 rechnete der Zwilling mit
48° und zeigte den Dragon deshalb zu groß.

## Livestream

YouTube vergibt für Dauerstreams immer wieder neue Video-Kennungen; beendete Streams werden privat.
Ein fest eingetragener Link zeigt deshalb nach einiger Zeit „privates Video“. Die Auswahl im
Kamerafenster entsteht deshalb in dieser Reihenfolge:

1. **Mit Launcher** ermittelt `streams.py` alle 30 Minuten die gerade laufenden Streams und liefert
   sie als `/__streams`. Für Sen fragt es zuerst die Inhalts-Schnittstelle von sen.com ab
   (`api.sen.com/content/public/live`, Feld `youtubeId`; damit füllt sen.com/live seinen eigenen
   Spieler), sonst die YouTube-Stream-Seite. Für jeden Kanal kommen seit v1.29.4 die Live-Seite
   (`/channel/<id>/live`) und für NASA die Playlist „Space Station Views“ hinzu; die Treffer werden
   vereinigt. Die Streams zur Station stehen vorn. Ein gespeicherter Stream, der nicht mehr läuft, wird
   ersetzt. Kanäle mit Treffer meldet `/__streams` unter `checked`.
   Seit v1.29.6 speichert der Launcher die bestätigten Streams in `cache/streams.json` (überdauert einen
   Neustart ohne Netz), und ein Spielerfehler im Kamerafenster löst eine sofortige Neusuche aus
   (`/__streams?refresh=1`, höchstens einmal pro Minute); danach wechselt das Fenster selbst zum neuen Stream.
2. **Zuletzt geprüfte Streams** (`KNOWN_STREAMS` in `cameras.mjs`, mit Prüfdatum). Sie können
   inzwischen beendet sein. Für einen vom Launcher bestätigten Kanal werden sie nur genutzt, solange sie
   laufen; sonst kommt ein anderer laufender Stationsstream des Kanals oder Weg 3. Ohne Launcher greift
   die Fehlererkennung unten.
3. **Kanal-Einbettung** von NASA und Sen: zeigt einen laufenden Livestream des Kanals.
4. **Eigener Link:** Jeder YouTube-Link (watch, youtu.be, live, Kanal) lässt sich einfügen.

Am 11.11.2026 im Browser geprüft (live, Einbetten erlaubt), Kennungen am 09.12.2026 auf Tims Rechner erneuert:

| Stream | Kennung | Inhalt laut Videobeschreibung | passende Kamera im Zwilling |
|---|---|---|---|
| NASA „Live Video from the International Space Station“ | `zY-ep8L9KGQ` (bis Anfang Dez. `M3HKLzjvKPc`) | Bild der Station in 4:3, wechselnd Außenkameras und Innenansichten | CP3, CP8, CP9, CP13 (je nach Szene) |
| NASA „Live High-Definition Views from the International Space Station“ | `1NnJYU17ulc` (bis Anfang Dez. `ROboUHfPUrU`) | feste HD-Kamera an Harmony, schräg nach vorn, IDA-2 im Bild | HD-Kamera Harmony |
| Sen „Live 4K video of Earth and space“ | `fO9e9jnhYK8` | SpaceTV-1 am Bartolomeo-Träger von Columbus, drei Kameras | Sen Nadir, Horizont, Andockport |

Quellen außerhalb von YouTube: NASA verweist auf nasa.gov/live für die Stationsbilder („Space Station
Views“) nur auf eine YouTube-Playlist (`PL2aBZuCeDwlQMf6xMgQAUAY_nbHAgW5jz`, enthält auch einen beendeten
Stream). NASA+ hat keinen Dauerstream der Station. Sen.com bettet denselben YouTube-Stream ein. Der
Sen-Kanal „Space Live“ auf ITVX ist nur in Großbritannien verfügbar und nicht einbettbar. Frühere
direkte Videoadressen (Ustream, Akamai-HLS von NASA TV) sind abgeschaltet.

Meldet der eingebettete Spieler einen Fehler (privat, entfernt, Einbetten gesperrt), zeigt das Fenster
einen Hinweis und versucht zuerst den Stream derselben Kamera bzw. die Kanal-Einbettung, dann den
nächsten Eintrag der Liste. Eine gespeicherte Wahl, die so ausfällt, wird verworfen. Der Knopf **YouTube ↗** öffnet den Stream
in einem neuen Tab. YouTube spielt nur in Seiten, die über `http://localhost:8137` geladen sind, nicht
in als Datei geöffneten Seiten.

Grenzen: `streams.py` liest öffentliche Seiten ohne vertraglich zugesicherte Schnittstelle; ändert
YouTube oder Sen deren Aufbau, bleibt die Liste leer und es gelten die Wege 2 bis 4. Die
Erkennungsregeln wurden am 11.11.2026 im Browser auf die echten Seiten von NASA und Sen angewendet und
fanden genau die drei laufenden Streams; die Tests nutzen nachgebildete Seiten im selben Aufbau. Die
Fehlererkennung des eingebetteten Spielers (privates Video) ist nur mit nachgebildeten Meldungen getestet.

## Quellen

- [NASA: External High Definition Camera (EHDC)](https://ntrs.nasa.gov/api/citations/20140009959/downloads/20140009959.pdf)
- [NASA: ISS-Kameras, ETVCG und MSS-Kameras](https://ntrs.nasa.gov/api/citations/20150003019/downloads/20150003019.pdf)
- [NASA: Sicht der Kameraports auf anfliegende Fahrzeuge](https://ntrs.nasa.gov/api/citations/20170001382/downloads/20170001382.pdf)
- [NASA auf YouTube, Livestreams](https://www.youtube.com/@NASA/streams)
- [NASA Live, Übersicht der Übertragungswege](https://www.nasa.gov/live/)
- [Sen auf YouTube, Livestreams](https://www.youtube.com/@sen/streams) und [Sen Livestream](https://www.sen.com/live)
- J. McDowell, Liste der ISS-Kameraports (planet4589.org); Sen, SpaceTV-1.
