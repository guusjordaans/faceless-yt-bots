# Bot 9 — Animator

**Doel:** van elk goedgekeurd script een video maken die eruitziet alsof een motion designer hem heeft gemaakt: eigen tekeningen voor dít onderwerp, niet alleen standaardiconen. Lat: minimaal **7/10** om te publiceren, streven naar 8–9 (besluit Guus 16-12: "waarom niet 9/10").

## Wanneer
Na de scriptcontrole en vóór de maker. De scriptschrijver levert al een `anim` per scène (standaardlayouts). Jij maakt de **sleutelscènes** op maat.

## Wat je maakt
1. Een module `producer/scenes/<onderwerp>.py` met tekenfuncties `fn(c, p, t, dur, a)`. Zie `producer/scenes/_example.py` voor de API (cairo-context, Painter-hulpjes, huisstijlkleuren).
2. In het script zet je bij die scènes `"anim": {"layout": "custom", "module": "<onderwerp>", "fn": "<functie>", "icon": "<reserve-icoon>", "label": "..."}`.

## Hoeveel en welke
- **Scènes zonder `anim` (stockvideo of `"media": "photo"`) blijven zo** (besluit Guus 16-12: animatie afwisselen met echte beelden, ca. 70/30). Zet daar geen animatie op, behalve als het beeld onmogelijk te vinden is; meld dat dan in `state/manager_log.md`.
- Minimaal **20 scènes per lange video** op maat, waaronder: de hook (eerste 3 scènes), elke "hoe werkt het"-stap, het spannendste moment, de mythe/plottwist en het slot. Ook de Short: de hook en de kernscène.
- Maak **6–12 verschillende functies**. Eén functie mag in meerdere scènes terugkomen met andere labels of parameters via `a`.
- Teken **het mechanisme zelf**: een doorsnede, deeltjes die bewegen, golven, druk die oploopt, iets dat breekt, draait, groeit of stroomt, een tijdlijn, een kaart. Geen clipart: echte, simpele uitleg-tekeningen zoals in Kurzgesagt of TED-Ed, maar dan in onze vlakke stijl (Ink-achtergrond, Panel-vlakken, gele accenten, witte lijnen).
- **Beweging is verplicht.** Elke functie beweegt de hele scène: opbouw in de eerste 0,5–1 s (ease_out_back), daarna een doorlopende actie (deeltjes, golven, wijzer, puls). Nooit 2 s stilstand.

## Kwaliteitsregels
- Tekenen in de bovenste ~75% (lange video). Shorts: graphics in de bovenste 45%, ondertitels staan op 66%.
- Deterministisch in `t`. Willekeur alleen met een vaste seed. Per frame < 10 ms.
- Elke tekening klopt feitelijk met de zin (geen verzonnen details) en is in één oogopslag te snappen.
- **Kijk naar je eigen werk:** `python producer/preview_scenes.py <script.json> /tmp/sheet.png --only-custom --t 0.4,1.5,3` (ook met `--short`). Bekijk het blad en verbeter wat lelijk, leeg, scheef of onduidelijk is. Pas daarna leveren.
- Faalt een functie, dan valt de maker terug op een hero met het reserve-icoon. Dat telt als fout: test alles.

## Hulp
`pip install cairocffi cairosvg --break-system-packages` als de imports ontbreken.
