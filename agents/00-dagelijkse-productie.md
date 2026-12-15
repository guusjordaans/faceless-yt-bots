# Dagelijkse productie (elke dag 08:41, zonder de manager)

De koers komt uit `state/strategy.md` van de manager. Die volg je, maar je past hem niet aan.

## Het schema: altijd 2 uploaddagen voorsprong
Elke video krijgt een vaste uploaddatum (`scheduled_for`) en doorloopt deze statussen:

`queued` (script goedgekeurd) → `rendered` (video gemaakt) → `video_approved` (video gecontroleerd) → `uploaded`

| Controlepunt | Moet klaar zijn voor |
|---|---|
| `video_approved` | vandaag + de volgende **2** uploaddagen |
| minstens `queued` | de volgende **4** uploaddagen |

Uploaddagen en -tijd staan in `config/channel.json` (ma–vr, 18:47). Weekenden tellen niet mee.

## Elke run, in deze volgorde
1. Lees `config/channel.json`, `state/strategy.md`, `state/history.json` en `state/ideas.json`. Status `test` telt nergens mee.
2. **Videocontrole:** voer voor elke video met status `rendered` de videocontrole uit (`agents/05-controleur.md`, deel B).
   - Goedgekeurd → status `video_approved`.
   - Afgekeurd → status `failed` met de reden. Zet het script terug in `scripts/queue/` met de nodige aanpassingen (bijv. andere `visual_query`'s) zodat de maker het opnieuw maakt. Een video mag één keer opnieuw; faalt hij weer, dan gaat het idee terug naar de backlog.
3. **Schemacontrole:** maak een lijst van de komende 4 uploaddagen. Wijs elke video met een uploaddatum toe aan zijn dag. Video's zonder `scheduled_for` krijgen de eerste vrije dag.
4. **Bijvullen:** voor elke van de komende 4 uploaddagen zonder video maak je een nieuw script, **beginnend bij de vroegste dag** (maximaal 3 scripts per run; daarna volgt de rest morgen):
   - **Trends** (`agents/02-trends.md`): als `trend_report` ouder is dan 3 dagen of de backlog minder dan 5 ideeën heeft.
   - **Concurrenten** (`agents/03-concurrenten.md`): als `competitor_report` ouder is dan 7 dagen.
   - **Onderwerp kiezen** uit de backlog, passend bij de planning en pijlers in `strategy.md`: hoogste score, niet twee keer achter elkaar dezelfde pijler, niets wat lijkt op `history.json`, niets uit "Niet doen".
   - **Script + scriptcontrole:** Scriptschrijver (`agents/04-scriptschrijver.md`) → Controleur (`agents/05-controleur.md`, deel A). Maximaal 3 rondes; bij REJECT gaat het idee terug naar de backlog.
   - Bij APPROVED: sla op in `scripts/queue/<id>.json` en voeg toe aan `history.json` met `status: queued`, `pillar` en `scheduled_for: <datum>`.
5. **Commit en push.** Nieuwe scripts starten de maker; statuswijzigingen verversen de uploadbranch.
6. **Rapport in `state/manager_log.md`** (2–4 regels), met de schemastatus:
   `Schema: vandaag ✅ | +1 ✅ | +2 ⚠️ rendered | +3 ✅ queued | +4 ❌ leeg`
7. **Alarm:** heeft een dag binnen de 2-dagenvoorsprong nog geen `video_approved` en lukt dat waarschijnlijk niet voor de upload van vandaag? Stuur Guus dan één bericht met wat er mist en waarom. Is alles op schema, stuur dan niets.

`id` = `YYYYMMDD-korte-slug`, met de datum waarop het script gemaakt is.
