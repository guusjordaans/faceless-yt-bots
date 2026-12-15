# Faceless YouTube-bots

Zeven bots die samen een Engelstalig uitlegkanaal runnen: **5× per week een video van ±10 minuten + een Short van 30 seconden**. Alles is gratis.

```
  Manager (zondag, cloud)  ──►  state/strategy.md  ──►  weekrapport naar Guus
        ▲ cijfers + rapporten          │ koers
        │                              ▼
  ┌──────────── Dagelijkse productie (cloud, elke dag) ─────────────┐
  │  2 Trends   3 Concurrenten   4 Scriptschrijver ◄──► 5 Controleur│
  └───────────────────────────┬─────────────────────────────────────┘
                              │ push script naar GitHub
  ┌───────────────────────────▼──── GitHub Actions (gratis) ────────┐
  │  6 Maker: video 10 min + Short 30 s, stem, beelden, thumbnail   │
  └───────────────────────────┬─────────────────────────────────────┘
  ┌───────────────────────────▼──── Jouw Mac (ma–vr) ───────────────┐
  │  7 Uploader: YouTube Studio in de Claude-app → Public           │
  └─────────────────────────────────────────────────────────────────┘
```

| Map | Inhoud |
|---|---|
| `agents/` | De instructies van elke bot (hier pas je hun gedrag aan) |
| `config/channel.json` | Niche, doelgroep, stem, lengte, uploaddagen, concurrenten |
| `state/` | Geschiedenis, ideeënbacklog, managerlog (het geheugen van de bots) |
| `scripts/queue/` → `rendered/` / `failed/` | Scripts op weg door de pijplijn |
| `producer/` | De code van de makerbot |
| `tasks/` | De prompts voor de twee geplande taken in Claude |

## Weekritme
| Wanneer | Wie | Wat |
|---|---|---|
| Zondag 20:13 | Manager (cloud) | Visie, strategie, team (bots aannemen/taken wijzigen), weekrapport met titels van de komende week |
| Elke dag 08:41 | Operationeel manager (cloud) | Videocontrole, schema bewaken, nieuwe scripts (met scriptcontrole) |
| Direct daarna | Maker (GitHub Actions) | Video van 10 min + Short + thumbnail |
| Ma–vr 18:47 | Uploader (Mac) | Goedgekeurde video + Short van vandaag live; op maandag ook kanaalbeheer |
| Ma–za 21:13 | Operationeel manager (cloud) | Avondmelding met voortgang aan Guus |

**Voorsprong:** op elk moment zijn de video's voor vandaag + de 2 uploaddagen daarna gemaakt en goedgekeurd, en de scripts voor 5 uploaddagen vooruit.

## Eenmalige setup (± 20 minuten)

1. **GitHub-account** (gratis) op github.com. Maak een **public** repo `faceless-yt-bots`: public betekent onbeperkt gratis Actions-minuten. Je geheime sleutels blijven geheim.
2. **Pixabay-API-sleutel** (gratis): maak een account op pixabay.com, je key staat op pixabay.com/api/docs.
3. In je repo: **Settings → Secrets and variables → Actions → New repository secret**. Naam: `PIXABAY_API_KEY`, waarde: je key.
4. In je repo: **Settings → Actions → General → Workflow permissions → "Read and write permissions"**.
5. **Koppel GitHub aan Claude** (claude.ai → Settings → Connectors / GitHub) en geef de Claude GitHub App toegang tot de repo.
6. **YouTube-kanaal** aanmaken (een apart Brand Account is handig) en in de **ingebouwde browser van de Claude-app** inloggen op studio.youtube.com.
7. Maak op je Mac de map `~/YouTubeBots/uploads`.
8. Pas `config/channel.json` aan: kanaalnaam, niche, uploaddagen.

Zeg daarna tegen Claude: *"GitHub is gekoppeld"*. Claude pusht dan de code en maakt de twee geplande taken aan:
- **Productie**: dagelijks in de cloud (`tasks/productie-prompt.md`)
- **Manager**: wekelijks op zondag, met een rapport aan jou (`tasks/manager-prompt.md`)
- **Upload**: op uploaddagen op je Mac (`tasks/upload-prompt.md`)

## Testen
- Lokaal zonder internet: `python producer/make_video.py scripts/example.json --out out/test --offline`
- Echt: kopieer `scripts/example.json` naar `scripts/queue/` en push. Kijk in GitHub onder **Actions** en daarna **Releases**.

## Goed om te weten
- **Waarom niet via de YouTube-API?** Video's die je uploadt vanuit een niet-geverifieerd API-project worden vergrendeld op privé, tot Google het project heeft goedgekeurd. Daarom uploadt bot 7 via YouTube Studio.
- **Monetisatie:** YouTube betaalt niet uit voor generieke, repetitieve of sjabloonachtige AI-content. De controleur let daarom op originaliteit, feiten en variatie. Kijk de eerste weken zelf mee en pas de agents aan waar nodig.
- **Kosten:** Claude-abonnement (heb je al), GitHub, Pixabay en edge-tts: allemaal €0.
