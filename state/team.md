# Team Hidden Why (beheerd door de manager)

## Organigram
```
Guus (eigenaar)
 └─ 1 Manager: visie, strategie, team, zondagrapport
     └─ 8 Operationeel manager: schema, productie, avondmelding
         ├─ 2 Trends
         ├─ 3 Concurrenten
         ├─ 4 Scriptschrijver
         ├─ 5 Controleur (script + video)
         ├─ 6 Maker (code, GitHub Actions)
         └─ 7 Uploader + kanaalbeheer (Mac, ingebouwde browser)
```

## Actieve bots en wanneer ze draaien
| Bot | Bestand | Draait in |
|---|---|---|
| 8 Operationeel manager | `agents/08-operationeel-manager.md` | Leidt de teamdag (dagelijks 21:13) |
| 1 Manager | `agents/01-manager.md` | Teamdag op zondag, als eerste |
| 2 Trends | `agents/02-trends.md` | Teamdag, bij de weekplanning als het rapport verouderd is |
| 3 Concurrenten | `agents/03-concurrenten.md` | Teamdag, bij de weekplanning als het rapport verouderd is |
| 4 Scriptschrijver | `agents/04-scriptschrijver.md` | Teamdag |
| 5 Controleur | `agents/05-controleur.md` | Teamdag (deel A: script, deel B: video) |
| 6 Maker | `agents/06-maker.md` | GitHub Actions, na elk nieuw script |
| 7 Uploader | `agents/07-uploader.md` | Uploadruns dagelijks 09:47/13:47/17:47/22:47 (inplannen); maandag ook kanaalbeheer |

## Samenwerken
Alle bots behalve de uploader draaien samen in één sessie: de **teamdag** (dagelijks 21:13). Ze geven elkaar output door en laten berichten achter op `state/board.md`.

## Beschikbare momenten voor nieuwe bots
Teamdag (dagelijks 21:13; op zondag na de manager) · uploadrun (4× per dag, met browser op de Mac).


## Nieuw sinds 16-12: Bot 9 — Animator (`agents/09-animator.md`)
Aangenomen door de manager op verzoek van Guus (doel: 9/10-kwaliteit). Maakt per video eigen getekende sleutelscènes in code (`producer/scenes/<onderwerp>.py`). Volgorde: scriptschrijver → controleur (script) → **animator** → maker → controleur (video, lat 8/10) → uploader.
