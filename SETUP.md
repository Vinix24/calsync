# calsync — reproduceerbare setup-runbook

Stap-voor-stap opzet van de tweerichtings-kalendersync tussen een Microsoft 365
(Outlook) werkagenda en een persoonlijke Google-agenda. Geschreven zodat je het van nul
kunt reproduceren.

Tijd: ~30-45 min als de M365-tenant meewerkt. Reken extra tijd in als de tenant
admin-consent vereist (zie Deel A, stap 6).

---

## Wat het oplevert

Twee aparte een-richtings-pipes met verschillende privacy per richting:

| Pipe | Wat er overkomt |
|------|-----------------|
| Outlook -> Google | volledige details (titel, body, locatie, tijd) als echte events |
| Google -> Outlook | alleen "Bezet", geblokkeerde tijd, geen details |

Beide kanten worden echte gekloonde events (harde boekingen), geen overlay-view. Zo
ziet een gedeelde kijker op de Google-agenda ook de werkafspraken, terwijl de werkagenda
alleen geblokkeerde tijd binnenkrijgt zonder privé-details.

---

## Waarden die je onderweg verzamelt

Vul deze in terwijl je door de delen loopt. Je hebt ze nodig in Deel C.

| Waarde | Waar vandaan | Voorbeeld |
|--------|--------------|-----------|
| Graph client-id | Entra app -> Overzicht (Deel A) | `xxxxxxxx-xxxx-...` (GUID) |
| Graph tenant-id | Entra app -> Overzicht (Deel A) | `xxxxxxxx-xxxx-...` (GUID) |
| Google credentials.json | Google Auth Platform -> Clients (Deel B) | bestand |
| Doel Google-account | het account dat je autoriseert (Deel D) | `naam@gmail.com` |

---

## Deel A — Microsoft Entra (Outlook-kant)

De werkagenda zit achter Microsoft 365. Een extern script mag daar alleen bij na een
app-registratie. Microsoft Graph is altijd de lastige kant; reken hier de meeste tijd.

1. Ga naar [entra.microsoft.com](https://entra.microsoft.com), log in met het
   **werkaccount** (de M365-gebruiker wiens agenda je synct).

2. **Toepassingen -> App-registraties -> + Nieuwe registratie**.
   - Naam: `calsync`
   - Ondersteunde accounttypen: **Alleen accounts in deze organisatiemap** (single tenant)
   - Omleidings-URI: leeg laten
   - **Registreren**

3. Op de **Overzicht**-pagina: noteer **Toepassings-id (client)** en **Map-id (tenant)**.

4. Zet device-code-login aan (anders werkt de hele flow niet):
   **Verificatie** (linkermenu, onder Beheren) -> tabblad **Instellingen** (of in de
   oude weergave: **Geavanceerde instellingen**) -> **Openbare clientstromen toestaan**
   / "Mobiele en bureaubladstromen inschakelen" -> op **Ja** -> **Opslaan**.

5. Voeg de juiste rechten toe:
   **API-machtigingen -> + Een machtiging toevoegen -> Microsoft Graph ->
   Gedelegeerde machtigingen** -> voeg toe: **`Calendars.ReadWrite`** en
   **`offline_access`**.
   - Gedelegeerd (niet Toepassing) is cruciaal: de app werkt dan alleen namens de
     ingelogde gebruiker, op diens eigen agenda. Toepassing zou alle agenda's van de
     hele organisatie kunnen lezen, dat wil je niet.

6. **Beheerder-toestemming (de grote variabele).**
   Veel bedrijfstenants zetten gebruiker-consent uit. Dan staat er bij de machtigingen
   een geel "Niet verleend" en moet een Entra-beheerder klikken op
   **"Beheerderstoestemming verlenen voor <organisatie>"**.
   - Heb je zelf de rol Global of Application Administrator: zelf klikken, klaar.
   - Zo niet: stuur je Entra-beheerder de client-id en vraag of die de toestemming
     verleent voor `Calendars.ReadWrite` + `offline_access`.
   - Test of het nodig is met de probe in Deel D-0; krijg je `AADSTS65001`, dan is dit
     de oorzaak.

---

## Deel B — Google Cloud (Google-kant)

Het script heeft een eigen OAuth-koppeling naar de persoonlijke Google nodig. Let op:
Google heeft de console herzien naar het "Google Auth Platform"; de oude menunamen
("OAuth consent screen", "Credentials") heten nu anders.

1. Ga naar [console.cloud.google.com](https://console.cloud.google.com). Het maakt niet
   uit met welk Google-account je het **project** maakt; dat bepaalt niet welke agenda
   gesynct wordt. Maak een project, bv. `calsync`.

2. Zet de Calendar API aan:
   **☰ -> APIs & Services -> Library** -> zoek **Google Calendar API** -> **Enable**.

3. Open het **Google Auth Platform** (zoek "Auth" of ga naar APIs & Services ->
   OAuth-overzicht). Linkermenu:
   - **Branding**: app-naam + support-mail invullen.
   - **Audience**: publicatiestatus op **Testing** laten. Onder **Test users** ->
     **+ Add users** -> voeg het **doel-Google-account** toe (het account wiens agenda
     je synct). Zonder dit krijg je later "Access blocked: app not verified".
   - **Clients**: **+ Create client** -> Application type **Desktop app** -> naam ->
     **Create**. Daarna **Download JSON**.

4. Sla dat bestand op als **`credentials.json`** in de calsync-map.

---

## Deel C — Code en omgeving

1. Zorg dat je in de projectmap zit (veel fouten komen door de verkeerde map):
   ```bash
   cd ~/Desktop/BUSINESS/development/calsync
   ```

2. Virtuele omgeving + dependencies:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

3. Configureer de Microsoft-waarden in een `.env`:
   ```bash
   cp .env.example .env
   # vul CALSYNC_GRAPH_CLIENT_ID en CALSYNC_GRAPH_TENANT in
   ```
   `credentials.json` voor Google staat al op zijn plek uit Deel B. De `.env`, `data/`
   en `credentials.json` blijven lokaal en worden nooit gecommit.

---

## Deel D — Eerste run

**D-0 (optioneel maar aanbevolen): test eerst alleen de Outlook-toegang.**
```bash
export CALSYNC_GRAPH_CLIENT_ID="<client-id>"
export CALSYNC_GRAPH_TENANT="<tenant-id>"
python3 probe_graph_access.py
```
`[groen]` = toegang werkt. `[rood] AADSTS65001` = terug naar Deel A stap 6 (admin-consent).

**D-1: dry-run (schrijft niets).**
```bash
python3 cli.py --dry-run
```
- Je browser opent voor Google: kies het **doel-account**. Bij "niet geverifieerd":
  **Geavanceerd -> Ga door naar calsync**.
- In de terminal verschijnt eenmalig een Graph device-code (microsoft.com/devicelogin):
  log in met het werkaccount.
- Daarna print hij per richting wat hij **zou** doen, met `[dry]` ervoor.

Controleer de aantallen: werkafspraken als "NIEUW" richting Google, privé-afspraken als
"NIEUW" richting Outlook. Klopt het beeld, ga door.

**D-2: echte run.**
```bash
python3 cli.py
```
Vanaf nu staan de tokens bewaard in `data/` en verlopen de logins stil.

**D-3: delen met de meekijker.**
Sharing staat los van calsync. In [calendar.google.com](https://calendar.google.com)
(ingelogd als het doel-account) -> instellingen van de agenda -> "Delen met specifieke
personen" -> de meekijker toevoegen. Zorg dat de meekijker exact het doel-account ziet,
niet een ander Google-account.

---

## Deel E — Laten draaien

Voor nu, in een terminal of tmux:
```bash
python3 cli.py --loop 5     # elke 5 minuten
```

Robuuster op macOS via launchd. Maak `~/Library/LaunchAgents/nl.calsync.plist`:
```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>nl.calsync</string>
  <key>ProgramArguments</key>
  <array>
    <string>/Users/<jij>/Desktop/BUSINESS/development/calsync/.venv/bin/python</string>
    <string>/Users/<jij>/Desktop/BUSINESS/development/calsync/cli.py</string>
    <string>--loop</string><string>5</string>
  </array>
  <key>EnvironmentVariables</key>
  <dict>
    <key>CALSYNC_GRAPH_CLIENT_ID</key><string><client-id></string>
    <key>CALSYNC_GRAPH_TENANT</key><string><tenant-id></string>
  </dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>/tmp/calsync.log</string>
  <key>StandardErrorPath</key><string>/tmp/calsync.err</string>
</dict></plist>
```
Laden: `launchctl load ~/Library/LaunchAgents/nl.calsync.plist`.

Op een Linux-VM kan hetzelfde met een cron (`*/5 * * * *`) die `cli.py` een keer draait
(zonder `--loop`), of een systemd-service met `--loop`.

---

## Veelvoorkomende fouten (uit de praktijk)

| Symptoom | Oorzaak | Fix |
|----------|---------|-----|
| `No such file or directory: requirements.txt` / `can't open probe_...py` | je staat in de verkeerde map (vaak `~`) | altijd eerst `cd ~/Desktop/BUSINESS/development/calsync` |
| `.venv/bin/activate: No such file or directory` | venv staat in de verkeerde map | venv opnieuw maken in de projectmap |
| `ModuleNotFoundError: No module named 'msal'` | deps in verkeerde venv geinstalleerd | `pip install -r requirements.txt` met de juiste venv actief |
| Graph `AADSTS65001` | tenant vereist admin-consent | Entra-beheerder laat "Beheerderstoestemming verlenen" klikken (Deel A-6) |
| Graph `AADSTS50020` | account hoort niet bij de app-tenant | app multi-tenant maken, of `CALSYNC_GRAPH_TENANT` op de juiste tenant zetten |
| device-code start niet | "Openbare clientstromen toestaan" staat uit | Entra -> Verificatie -> op Ja (Deel A-4) |
| Google "Access blocked: app not verified" | doel-account niet als test-user toegevoegd | Auth Platform -> Audience -> Test users -> account toevoegen (Deel B-3) |
| Outlook-events landen in verkeerde Google-agenda | verkeerd account gekozen bij Google-consent | token wissen (`data/google_token.json`) en opnieuw, juiste account kiezen |
| meekijker ziet de afspraken niet | gedeeld vanaf een ander account dan het doel-account | deel exact het doel-account (Deel D-3) |

---

## Hergebruik voor een klant of andere gebruiker

Per nieuwe gebruiker verandert alleen:

1. **Eigen Entra app-registratie** in hun tenant (Deel A), met hun eigen client-id +
   tenant-id. Reken hier op de admin-consent-stap; bij veel MKB-tenants staat
   gebruiker-consent uit.
2. **Eigen Google credentials.json** (Deel B), met hun Google-account als test-user.
3. **Eigen omgevingsvariabelen** (`CALSYNC_GRAPH_CLIENT_ID`, `CALSYNC_GRAPH_TENANT`) of
   een eigen kopie van `config.py`. De `data/`-map (tokens + db) is per gebruiker; nooit
   delen of committen.

De code zelf (`engine.py`, `providers/`, `transforms.py`) blijft ongewijzigd. Wil je
afwijkende privacy (bv. ook Outlook -> Google alleen als "Bezet"), pas dan alleen de
transform-keuze in `cli.py` aan.
