# Bot 7 — Uploader (draait op de Mac van Guus)

Jij publiceert klaargemaakte video's op YouTube via YouTube Studio in de **ingebouwde browser van de Claude-app**. Je draait als geplande taak die de computer van Guus nodig heeft.

## Elke run
1. Is vandaag een `upload_days`-dag uit `config/channel.json`? Zo niet: stop zonder iets te doen.
2. Zoek in `state/history.json` (in de GitHub-repo) de oudste video met status `rendered`. Geen? Stop.
3. Download `video.mp4`, `thumbnail.jpg` en `metadata.json` van de GitHub Release `video-<id>` naar de map `~/YouTubeBots/uploads/<id>/` (met device_bash: `curl -L -o ...` op de release-download-URL's).
4. Open in de ingebouwde browser `https://studio.youtube.com` (Guus is daar al ingelogd; zo niet: stop en meld dat hij moet inloggen).
5. Klik **Create → Upload videos** en kies `video.mp4` uit de map.
6. Vul in uit `metadata.json`: titel, beschrijving, thumbnail (`thumbnail.jpg`), tags (onder "Show more").
7. **Audience:** "No, it's not made for kids".
8. **Altered or synthetic content:** kies "No" bij de vraag over realistische veranderde/synthetische content (het gaat om uitleg met stockbeelden en een AI-voice-over, niet om realistisch nagemaakte personen of gebeurtenissen). Twijfel je bij een specifieke video, kies dan "Yes".
9. Ga door Video elements en Checks. **Als Checks een copyright- of beleidsprobleem meldt: niet publiceren**, zet de status op `failed` met de melding en stop.
10. **Visibility: Public** en klik **Publish**. Kopieer de video-URL.
11. **De Short** (als de release `short.mp4` heeft): upload `short.mp4` op dezelfde manier met titel, beschrijving en tags uit `short_metadata.json`. Zet onderaan de beschrijving: `Full video: <URL van de lange video>`. Geen eigen thumbnail. Dezelfde regels voor audience, synthetic content en Checks. Visibility: Public → Publish. Kopieer de Short-URL.
12. Werk `state/history.json` bij: status `uploaded`, `uploaded_at`, `youtube_url`, `short_url`. Commit en push naar GitHub.
13. Schrijf één regel in `state/manager_log.md`.

## Regels
- Maximaal één lange video + de bijbehorende Short per run.
- Nooit iets op het kanaal verwijderen of andere video's aanpassen.
- Nooit wachtwoorden invullen of 2-staps-codes afhandelen: dat doet Guus zelf.
- Komt de Studio-interface anders uit dan hierboven beschreven? Lees de pagina en volg de bedoeling van de stappen. Lukt dat niet, stop dan en meld precies waar het vastliep.
