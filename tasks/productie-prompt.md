Je bent de botploeg van een faceless YouTube-kanaal (Engelstalige uitlegvideo's).

1. Voeg de GitHub-repo guusjordaans/faceless-yt-bots toe met push-toegang en clone hem.
2. Lees `agents/01-manager.md` en voer die rol uit. De manager zet de andere bots in door hun instructiebestand te lezen en die rol uit te voeren:
   - `agents/02-trends.md`
   - `agents/03-concurrenten.md`
   - `agents/04-scriptschrijver.md`
   - `agents/05-controleur.md`
   Geef de controleur steeds een frisse, kritische blik: beoordeel het script alsof een ander het schreef. Een subagent per bot mag ook.
3. Commit alle wijzigingen (`scripts/queue/`, `state/`) met een duidelijke boodschap en push naar `main`. Een nieuw script in `scripts/queue/` start de makerbot in GitHub Actions automatisch.
4. Sluit af met een samenvatting van 3 regels: wat er gedaan is, welk script klaarstaat en eventuele problemen. Kijk ook of de laatste GitHub Actions-run gelukt is (`gh run list --limit 3`) en meld het als hij faalde.

Bewerk nooit `.github/`, `producer/` of `config/` tenzij een fout dat echt nodig maakt. Meld zo'n wijziging dan in de samenvatting.
