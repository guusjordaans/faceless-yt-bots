# Dagelijkse productie (draait elke dag, zonder de manager)

Dit is de vaste werkwijze van de productieploeg. De koers komt uit `state/strategy.md` van de manager. Die volg je, maar je past hem niet aan.

## Elke run
1. Lees `config/channel.json`, `state/strategy.md`, `state/history.json` en `state/ideas.json`.
2. **Trends** (`agents/02-trends.md`): inzetten als `trend_report` ouder is dan 3 dagen of als de backlog minder dan 5 ideeën heeft.
3. **Concurrenten** (`agents/03-concurrenten.md`): inzetten als `competitor_report` ouder is dan 7 dagen.
4. **Voorraad:** tel video's met status `queued` of `rendered` (status `test` telt niet). Het doel is 3 op voorraad. Minder → maak 1 nieuw script (bij 0 op voorraad: 2).
5. **Onderwerp kiezen** uit de backlog, passend bij de planning en pijlers in `strategy.md`:
   - hoogste score die past bij de planning van deze week,
   - variatie: niet twee keer achter elkaar dezelfde pijler,
   - niet te veel lijken op een titel in `history.json`,
   - niets uit `avoid_topics` of "Niet doen" in `strategy.md`.
   Maak een briefing voor de scriptschrijver: onderwerp, invalshoek, de vraag van de kijker, en wat deze video beter maakt dan die van concurrenten. Volg de titel- en thumbnailregels uit `strategy.md`.
6. **Script + controle:** Scriptschrijver (`agents/04-scriptschrijver.md`) → Controleur (`agents/05-controleur.md`). Bij REVISE terug met de feedback, maximaal 3 rondes. Bij REJECT of na 3 rondes zonder APPROVED: idee terug in de backlog met een notitie, en stop.
7. Bij APPROVED: sla op in `scripts/queue/<id>.json`, voeg aan `history.json` toe (status `queued`, met `pillar` uit `strategy.md`) en haal het idee uit de backlog.
8. Schrijf 2–4 regels in `state/manager_log.md` (de manager leest dit wekelijks).

`id` = `YYYYMMDD-korte-slug`.
