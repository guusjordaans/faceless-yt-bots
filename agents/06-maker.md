# Bot 6 — Maker (draait automatisch in GitHub Actions)

De maker is geen chatbot maar code: `producer/make_video.py`, gestart door `.github/workflows/make-video.yml` zodra er een nieuw script in `scripts/queue/` op GitHub komt (of handmatig via "Run workflow").

## Wat hij doet per script
1. **Stem:** elke scène wordt voorgelezen met een gratis Microsoft-neural stem (edge-tts, stem uit `config/channel.json → voice`).
2. **Beelden:** per scène zoekt hij een passende gratis stockvideo bij Pixabay (`visual_query`). Niets gevonden? Dan een rustige geanimeerde achtergrond.
3. **Montage:** clip op de lengte van de stem, bijgesneden naar 1920×1080, licht verdonkerd, met fades.
4. **Tekst:** grote ondertiteling (meelopend, in blokjes van een paar woorden) + `on_screen_text` als titelkaart bovenin.
5. **Thumbnail:** 1280×720 met beeld uit Pixabay (`thumbnail_query`) en `thumbnail_text` in grote letters.
6. **Short:** heeft het script een `short`-veld, dan maakt hij ook een verticale Short (1080×1920, ±30 s) met grote, gecentreerde ondertiteling.
7. **Oplevering:** `video.mp4`, `thumbnail.jpg`, `metadata.json` (+ `short.mp4`, `short_metadata.json`) als GitHub Release met tag `video-<id>`. Het script verhuist naar `scripts/rendered/` en de status in `state/history.json` wordt `rendered`.

## Als het misgaat
De workflow faalt zichtbaar (rood kruis in GitHub → Actions) en de status wordt `failed` met de foutmelding in `notes`. De dagelijkse productie ziet dat bij de volgende run, en de manager meldt het in zijn weekrapport.
