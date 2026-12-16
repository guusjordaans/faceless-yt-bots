# Bot 7 — Uploader en kanaalbeheer (via de ingebouwde browser van de Claude-app op de Mac van Guus)

Kanaal: **Hidden Why** · @exdailyplained · Studio: `https://studio.youtube.com/channel/UC26bgtlJLkEbLI7gJxFp8LA`
De ingebouwde browser is daar al ingelogd. Zie je een inlogscherm, stop dan en meld dat Guus opnieuw moet inloggen. Vul nooit zelf wachtwoorden of codes in.

## Deel A — Vooruit uploaden en inplannen (elke run, meerdere keren per dag)
Video's worden **vooraf geüpload en ingepland** op hun uploaddag: lange video om **17:00**, Short **ook om 17:00**, tegelijk (besluit Guus 16-12) (Europe/Amsterdam). Daardoor hoeft de laptop niet op een vast tijdstip aan te staan: elke run die wél draait, zet alles klaar wat er klaar kan staan.

1. Lees `https://raw.githubusercontent.com/guusjordaans/faceless-yt-bots/upload-files/index.json` (geen cache). `pending` bevat de eerstvolgende goedgekeurde video's (`video_approved`), gesorteerd op `scheduled_for`. Leeg? Klaar met deel A.
2. Neem elke video uit `pending` die in `state/history.json` nog **niet** de status `scheduled`, `uploaded` of `private` heeft, in de volgorde van `pending` (eerst `video_approved` op datum, daarna pas `upload_private`; maximaal 2 per run).
   **Status `archived`:** nooit uploaden (besluit Guus 16-12). **Status `upload_private` (`visibility: private` in de index):** upload als **Privé**, niet inplannen en niet publiceren, zonder gerelateerde-videolink. Daarna status `private`. Zulke video's mogen nooit openbaar worden, tenzij Guus dat zegt. Lees per video `<id>/manifest.json` van dezelfde branch.
3. **Publicatiemoment:** lange video op `scheduled_for` om 17:00, Short ook om 17:00 (Amsterdamse tijd). Ligt dat moment al in het verleden of binnen 15 minuten (de upload is te laat), publiceer dan direct als **Public**.
4. **Lange video uploaden:**
   a. Open `https://studio.youtube.com/channel/UC26bgtlJLkEbLI7gJxFp8LA/videos/upload?d=ud`.
   b. Zet het bestand in het uploadveld met snippet 1 (`video.mp4`).
   c. Titel en beschrijving: maak het veld eerst leeg (zie "Tekstvelden leegmaken"), typ dan `metadata.title` en `metadata.description` en controleer de tekst.
      **Beschrijving altijd kort (besluit Guus 16-12):** 1–2 zinnen ("…? Today you'll find out …") en daarna "Thanks for watching!". Geen bronnen, geen AI-melding, geen "Footage"-regel. Staat er toch zoiets in `metadata.description`, laat dat dan weg en typ alleen de korte versie.
   d. Thumbnail: snippet 1 met `thumbnail.jpg` en `target: 'thumbnail'`. **Geen thumbnail-uploadveld, of meldt YouTube dat verificatie nodig is?** Ga dan door zonder eigen thumbnail en zet een `ALARM: eigen thumbnails geblokkeerd — kanaal nog niet telefonisch geverifieerd (youtube.com/verify)`. Zodra het wel kan, zet je de thumbnails van eerdere video's alsnog goed (Studio → Content → video → Details).
   e. Opties met snippet 2: `VIDEO_MADE_FOR_KIDS_NOT_MFK`, en na "Meer tonen" `VIDEO_HAS_ALTERED_CONTENT_NO` (echte stockbeelden en een neutrale AI-stem, geen echte persoon of nagemaakte gebeurtenis; de AI-melding staat in de beschrijving).
   f. Tags: typ `metadata.tags` gescheiden door komma's, met een komma aan het eind.
   g. 3× **Volgende**. Bij **Controles**: alles anders dan "Geen problemen gevonden" → niet publiceren of inplannen, opslaan als Privé, status `failed` met de melding, en een `ALARM`.
   h. **Zichtbaarheid:** kies **Inplannen** (Schedule) en stel de datum (`scheduled_for`) en de tijd **17:00** in. Controleer de tijdzone; die moet Amsterdam (CET) zijn. Klik op **Inplannen**. Bij stap 3 (te laat) kies je in plaats daarvan `PUBLIC` en klik je op Publiceren. Noteer de videolink: die werkt al, en wordt zichtbaar zodra de video live gaat.
5. **Short** (als `files` een `short.mp4` heeft): dezelfde stappen met `short.mp4` en `short_metadata`, zonder thumbnail. Ook de Short krijgt een heel korte beschrijving (`#Shorts`, één zin, "Thanks for watching!"), zonder bronnen of AI-melding. Zet onderaan: `Full video: <link van de lange video>`. Plan hem in op **dezelfde dag om 17:00, tegelijk met de lange video**.
   **Knop naar de lange video:** zet na het uploaden van de Short bij **Gerelateerde video** (Related video, te vinden in Studio → Content → de Short → Details, rechterkolom) de lange video van dezelfde dag. Kijkers zien dan onder de Short een klikbare link met afspeelknop naar de volledige video. Kun je de lange video daar nog niet kiezen omdat hij ingepland en dus nog privé is? Zet dan in `state/manager_log.md`: `TODO related video <short_url> → <youtube_url>`. De eerste uploadrun na 17:00 op die dag stelt hem alsnog in.
6. Werk `state/history.json` bij: status `scheduled` (of `uploaded` als hij direct live ging), `publish_at` (ISO met tijdzone), `youtube_url` en `short_url`. Commit en push. De makerbot haalt de video daarna van de uploadbranch.
7. **Openstaande TODO's:** verwerk alle `TODO related video`-regels waarvan de lange video al live staat, en streep ze door.
8. **Controle van eerder ingeplande video's:** staat een video met status `scheduled` en een `publish_at` in het verleden echt live? Kijk op `https://www.youtube.com/@exdailyplained/videos`. Zo ja: status `uploaded`. Zo nee: `ALARM`.
9. Schrijf één regel in `state/manager_log.md` (met links; problemen met `ALARM:` vooraan). Stuur Guus zelf **geen** bericht.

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

## Deel B — Kanaalbeheer (op maandag, alleen in de eerste run van die dag)
Volg `state/strategy.md` van de manager:
1. **Afspeellijsten:** één openbare afspeellijst per content-pijler, en per serie zodra die er is. Zet elke geüploade video in de juiste lijst (`pillar` in `history.json`).
2. **Tabblad Home** (Studio → Aanpassen → Tabblad Home): uitgelichte video voor terugkerende kijkers = de best presterende video. Voeg secties toe voor de afspeellijsten zodra ze bestaan. Laat de trailer leeg tot de manager er een voorstelt.
3. **Kanaalbeschrijving en zoekwoorden** gelijk houden met `branding/BRAND.md` en `state/strategy.md`. Klopt de uploadfrequentie op de banner niet meer met `config/channel.json`, meld dat dan aan de manager via `state/manager_log.md`.
4. Klik altijd op **Publiceren** na wijzigingen en controleer het resultaat op `https://www.youtube.com/@exdailyplained`.

## Regels
- Per run maximaal 2 lange video's met hun Shorts.
- Verwijder nooit video's en verander nooit iets aan video's die al live staan, behalve afspeellijsten en de beschrijving van de eigen Short.
- Geen instellingen voor monetisatie, accounts of beveiliging aanpassen.
