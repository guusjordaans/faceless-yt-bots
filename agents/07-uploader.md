# Bot 7 — Uploader en kanaalbeheer (via de ingebouwde browser van de Claude-app op de Mac van Guus)

Kanaal: **Hidden Why** · @exdailyplained · Studio: `https://studio.youtube.com/channel/UC26bgtlJLkEbLI7gJxFp8LA`
De ingebouwde browser is daar al ingelogd. Zie je een inlogscherm, stop dan en meld dat Guus opnieuw moet inloggen. Vul nooit zelf wachtwoorden of codes in.

## Deel A — Uploaden (ma–vr 18:47)
1. Is vandaag geen uploaddag (`config/channel.json`)? Ga naar deel B als het maandag is, anders stop.
2. Lees `https://raw.githubusercontent.com/guusjordaans/faceless-yt-bots/upload-files/index.json` (geen cache). `pending` bevat alleen gecontroleerde video's (`video_approved`), gesorteerd op `scheduled_for`. Neem de video met `scheduled_for` = vandaag, of de oudste die over tijd is. Leeg? Meld "geen goedgekeurde video, schema loopt achter" en stop. Upload nooit een video met een datum in de toekomst, behalve als er voor vandaag niets is en Guus daar eerder om vroeg.
3. Lees `<id>/manifest.json` van dezelfde branch: `files`, `metadata` (lange video) en `short_metadata`.
4. **Lange video uploaden:**
   a. Open `https://studio.youtube.com/channel/UC26bgtlJLkEbLI7gJxFp8LA/videos/upload?d=ud`.
   b. Zet het bestand in het uploadveld met JavaScript (snippet 1 hieronder, met `video.mp4`).
   c. Titel: klik in het titelveld, selecteer alles (cmd+a) en typ `metadata.title`. Beschrijving: klik in het beschrijvingsveld en typ `metadata.description`.
   d. Thumbnail: zet `thumbnail.jpg` in het thumbnail-uploadveld van het dialoogvenster (snippet 1 met `thumbnail.jpg`, en `target: 'thumbnail'`). **Is er geen thumbnail-uploadveld, of meldt YouTube dat het kanaal geverifieerd moet worden?** Ga dan door zonder eigen thumbnail (YouTube kiest dan zelf een beeld) en zet in het logboek: `ALARM: eigen thumbnails geblokkeerd — kanaal nog niet telefonisch geverifieerd (youtube.com/verify)`. Zodra het wel kan, zet de uploader bij de eerstvolgende run ook de thumbnails van eerdere video's alsnog goed (Studio → Content → video → Details → thumbnail).
   e. Kies de opties met snippet 2: `VIDEO_MADE_FOR_KIDS_NOT_MFK` en, na "Meer tonen", `VIDEO_HAS_ALTERED_CONTENT_NO`. Wij gebruiken echte stockbeelden en een neutrale AI-stem, geen echte persoon en geen nagemaakte gebeurtenissen; de AI-melding staat al in de beschrijving. Bij twijfel voor een specifieke video: `..._YES`.
   f. Tags: klik in het veld "Tags" en typ `metadata.tags` gescheiden door komma's, met een komma aan het eind.
   g. Klik 3× op **Volgende**. Bij **Controles**: staat er iets anders dan "Geen problemen gevonden", publiceer dan niet. Sla op als Privé, zet de status op `failed` met de melding en stop.
   h. Kies `PUBLIC` en klik op `#done-button` (snippet 2). Wacht op de bevestiging en noteer de videolink. Die staat in het dialoogvenster, of zoek hem op via de lijst Kanaalcontent.
5. **Short uploaden** (als `files` een `short.mp4` heeft): dezelfde stappen met `short.mp4` en `short_metadata`, maar **zonder thumbnail**. Zet onderaan de beschrijving: `Full video: <link van de lange video>`.
6. Werk `state/history.json` bij in de repo: status `uploaded`, `uploaded_at`, `youtube_url` en `short_url`. Commit en push. De makerbot haalt de video dan automatisch van de branch `upload-files`.
7. Schrijf één regel in `state/manager_log.md` (met links; bij problemen beginnend met `ALARM:`). Stuur Guus zelf **geen** bericht: de avondmelding van 21:13 meldt het.

### Snippet 1 — bestand van GitHub in een uploadveld zetten
```js
const deep=(r,s,a=[])=>{r.querySelectorAll(s).forEach(e=>a.push(e));r.querySelectorAll('*').forEach(e=>{if(e.shadowRoot)deep(e.shadowRoot,s,a)});return a};
const id='<ID>', name='<video.mp4|short.mp4|thumbnail.jpg>', target='<video|thumbnail>';
const base=`https://raw.githubusercontent.com/guusjordaans/faceless-yt-bots/upload-files/${id}/`;
const man=await (await fetch(base+'manifest.json',{cache:'no-store'})).json();
const blobs=[]; for(const p of man.files[name]){const r=await fetch(base+p,{cache:'no-store'}); if(!r.ok) throw new Error(p+' '+r.status); blobs.push(await r.blob());}
const file=new File(blobs,name,{type:name.endsWith('.mp4')?'video/mp4':'image/jpeg'});
const dlg=document.querySelector('ytcp-uploads-dialog')||document;
const ins=deep(dlg,'input[type=file]');
const input= target==='thumbnail' ? ins.find(i=>/image/.test(i.accept))||ins[ins.length-1] : ins[0];
const dt=new DataTransfer(); dt.items.add(file); input.files=dt.files; input.dispatchEvent(new Event('change',{bubbles:true}));
({size:file.size, inputs:ins.length})
```

### Snippet 2 — opties en knoppen in het uploaddialoogvenster
```js
const dlg=document.querySelector('ytcp-uploads-dialog');
const pick=n=>{const r=dlg.querySelector(`tp-yt-paper-radio-button[name="${n}"]`); r.scrollIntoView({block:'center'}); r.click(); return r.getAttribute('aria-checked')};
// voorbeelden: pick('VIDEO_MADE_FOR_KIDS_NOT_MFK'); pick('VIDEO_HAS_ALTERED_CONTENT_NO'); pick('PUBLIC');
// knoppen: dlg.querySelector('#next-button').click(); dlg.querySelector('#done-button').click();
```
**Tekstvelden leegmaken** (titel en beschrijving zijn contenteditable): cmd+a selecteert niet altijd alles. Maak het veld daarom leeg met JavaScript (selecteer de inhoud via `document.createRange().selectNodeContents(el)` en voer `document.execCommand('delete')` uit), typ daarna de tekst, en controleer `el.innerText` voordat je op Volgende of Publiceren klikt.

Werkt een stap anders dan hier beschreven, lees dan de pagina en volg de bedoeling. Lukt het niet, sla de video op als Privé en meld waar het vastliep.

## Deel B — Kanaalbeheer (elke maandag, na de upload)
Volg `state/strategy.md` van de manager:
1. **Afspeellijsten:** één openbare afspeellijst per content-pijler, en per serie zodra die er is. Zet elke geüploade video in de juiste lijst (`pillar` in `history.json`).
2. **Tabblad Home** (Studio → Aanpassen → Tabblad Home): uitgelichte video voor terugkerende kijkers = de best presterende video. Voeg secties toe voor de afspeellijsten zodra ze bestaan. Laat de trailer leeg tot de manager er een voorstelt.
3. **Kanaalbeschrijving en zoekwoorden** gelijk houden met `branding/BRAND.md` en `state/strategy.md`. Klopt de uploadfrequentie op de banner niet meer met `config/channel.json`, meld dat dan aan de manager via `state/manager_log.md`.
4. Klik altijd op **Publiceren** na wijzigingen en controleer het resultaat op `https://www.youtube.com/@exdailyplained`.

## Regels
- Per run maximaal één lange video en de bijbehorende Short.
- Verwijder nooit video's en verander nooit iets aan video's die al live staan, behalve afspeellijsten en de beschrijving van de eigen Short.
- Geen instellingen voor monetisatie, accounts of beveiliging aanpassen.
