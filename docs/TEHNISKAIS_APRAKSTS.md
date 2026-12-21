# PlanMingle tehniskais apraksts

PlanMingle palīdz draugu grupai izvēlēties kopīgu laiku, aktivitāti un ēdināšanas vietu. Pasākuma organizatore pieņem gala lēmumu. Tīmekļa lapa un Claude izmanto vienu PostgreSQL datubāzi un vienus aprēķinus.

## Uzbūve

```text
Pārlūks ── HTTPS ──► FastAPI (app.py) ──► Jinja2 veidnes, CSS un JavaScript
                         │
                         ├── sessions.py       profila sesija un pieteikšanās mēģinājumi
                         ├── validation.py     ievades pārbaude serverī
                         ├── images.py         foto pārbaude un samazināšana
                         │
Claude ── HTTPS ──► /mcp │
                 mcp_server.py
                     │   │
                     ▼   ▼
                  database.py ──► matching.py (laiki, vietas un izmaksas)
                     │
                     ▼
           PostgreSQL (Supabase, shēma planmingle)
```

Viens Python process apkalpo gan FastAPI lapas, gan FastMCP rīkus. Pārlūks nosūta formas datus FastAPI. Serveris pārbauda sesiju un ievadi, izpilda parametrizētu SQL vaicājumu ar `psycopg` un atgriež HTML vai pāradresē uz atjaunināto lapu. Pasākuma skats izsauc `database.event`, bet Claude rīki izmanto `database.demo_event`. Abas funkcijas nodod vaicājumu funkcijai `database.detail`, kas aprēķina rezultātus no viena datu stāvokļa.

| Lapas darbība | HTTP pieprasījums | Servera darbība |
|---|---|---|
| Dzēst savu profilu | `POST /profile/delete` | `app.delete_profile` izmanto ID no sesijas. Vajag CSRF marķieri, apstiprinājumu un pašreizējo paroli. `sessions.allowed` ierobežo mēģinājumus pēc profila ID un IP adreses. |
| Meklēt savus pasākumus | `GET /events?q=Rīga` | `database.events` atlasa dalībnieces pasākumus pēc nosaukuma vai pilsētas. |
| Atvērt pasākumu | `GET /events/{event_id}` | `database.event` pārbauda dalību un nolasa pasākumu. |
| Pievienot vai labot ideju | `POST /ideas/save` | `database.save_idea` pārbauda ievadi ar `validation.idea`. Labojot ideju, SQL pārbauda idejas ID no formas un īpašnieces ID no sesijas. |
| Atvērt pievienotu foto | `GET /photos/{collection}/{idea_id}` | `database.photo` pārbauda īpašnieci (`ideas`) vai dalību attiecīgajā pasākumā (`events`). |
| Izveidot pasākumu | `POST /events/new` | `database.create_event` pārbauda formu un izveido saistītos ierakstus. |
| Mainīt pieejamību, balsot vai apstiprināt | `POST /events/{event_id}/{action}` | `app.change_event` pēc darbības nosaukuma izvēlas `save_availability`, `vote` vai `confirm`. |

Pēc paroles pārbaudes serveris piešķir jaunu nejaušu sesijas atslēgu. Pārlūks to saņem sīkdatnē ar `HttpOnly` un `SameSite=Lax`, Render vidē arī ar `Secure`. Funkcija `sessions._start_login` privātajā tabulā `planmingle.user_sessions` saglabā atslēgas SHA-256 jaucējvērtību, profila ID un derīguma termiņu. Astoņas stundas skaita no pieteikšanās brīža. Jauna pieteikšanās atstāj spēkā ne vairāk kā desmit jaunākās sesijas šim profilam. Izrakstoties `sessions.logout` dzēš konkrētās sesijas ierakstu.

Funkcija `sessions.current` pēc sīkdatnes jaucējvērtības atrod derīgu sesiju. Funkcija `sessions._user_session` no tās pašas atslēgas ar prefiksu `csrf:` aprēķina formas CSRF marķieri. Pēc servera pārstartēšanas tas ir tāds pats, tāpēc `app.check_session` var pārbaudīt arī iepriekš atvērtu formu. Funkcija `sessions.allowed` ierobežo pieteikšanās mēģinājumus piecu minūšu intervālā pēc profila vārda un IP adreses.

## Datubāzes saites

Primārā atslēga (PK) identificē vienu ierakstu. Piemēram, `users.id` norāda uz vienu profilu. Ārējā atslēga (FK) `ideas.user_id` atsaucas uz `users.id`. Vienam profilam var būt vairākas idejas (1:N). Profilu un pasākumu saite ir daudzi pret daudziem (N:M). Anna var piedalīties vairākos pasākumos, un vienā pasākumā var būt vairākas dalībnieces. Tabulā `event_participants` abas ārējās atslēgas uz `events.id` un `users.id` kopā veido primāro atslēgu `(event_id, user_id)`. Tā neļauj vienu profilu vienā pasākumā pievienot divreiz.

| Tabula | Saturs un saites |
|---|---|
| `users` | Profils, segvārds, avatārs un Argon2 paroles jaucējvērtība laukā `pin_hash`. |
| `invitations` | `inviter_id` norāda uz lietotāju. Glabā tikai saites koda SHA-256 jaucējvērtību un derīguma termiņu. |
| `user_sessions` | `token_hash` ir primārā atslēga. `user_id` norāda uz `users.id`, un `expires_at` nosaka sesijas derīguma termiņu. |
| `ideas` | Personīgās idejas. Lauks `user_id` norāda uz `users.id`. |
| `events` | Pasākums, ilgums un gala izvēle. `created_by` norāda uz organizatores profilu. |
| `event_participants` | Pāris `(event_id, user_id)` saista pasākumu un profilu. `submitted_at` parāda, vai pieejamība iesniegta. |
| `availability` | Viena brīva stunda vai visas dienas atzīme plkst. 00.00. Dalības un laika kombinācija ir unikāla. |
| `event_ideas` | Pasākuma ideju kopijas. `source_id` norāda uz sākotnējo ideju, kamēr tā pastāv. |
| `votes` | Dalībnieces atbilde `liked`. Atslēgas ietver pasākuma ID, tāpēc nevar nobalsot par cita pasākuma ideju. |

Katram profilam var būt viena aktīva grupas uzaicinājuma saite. Tā der 24 stundas, un jauna saite aizstāj iepriekšējo. Pārlūks nolasa kodu no URL fragmenta un nosūta to reģistrācijas formā. Serveris vienā transakcijā dzēš derīgu uzaicinājumu un izveido profilu. Ja vārds jau aizņemts, serveris atsauc transakciju un saiti var izmantot vēlreiz. Unikālais indekss `users_nickname_lower` pārbauda vārdu neatkarīgi no burtu lieluma. Jaunais profils automātiski nekļūst par iepriekšējo pasākumu dalībnieci.

**Profila dzēšana.** `database.delete_profile` pārbauda paroli un vienā transakcijā bloķē profilus ID secībā. Tādējādi divi vienlaicīgi pieprasījumi nevar izdzēst abus pēdējos profilus. Serveris atsaka dzēšanu pēdējam profilam un ikvienam profilam, kas izveidojis pasākumu vai piedalās tajā. Tas attiecas arī uz apstiprinātiem pasākumiem. Pasākumi, ideju kopijas un balsis saglabājas.

Ja dzēšana atļauta, serveris neatgriezeniski noņem lietotājas personīgās idejas un profila rindu ar paroles jaucējvērtību. Ārējās atslēgas noteikums `ON DELETE CASCADE` noņem viņas izsniegto uzaicinājumu un visas šī profila sesijas. Ja kāds solis neizdodas, datubāze atsauc arī ideju dzēšanu. Vārda vai ikonas labošana šīs darbības neveic.

Izveidojot pasākumu, serveris vienā transakcijā pievieno organizatori, uzaicinātās dalībnieces un ideju kopijas pēc pilsētas un kategorijas. Ja kādā vajadzīgajā kategorijā trūkst ideju, serveris atsauc visu darbību. Personīgās idejas dzēšana kopijai iestata `source_id` vērtību `NULL`. Pasākuma vēsture saglabājas.

## Attēli no datora vai telefona

1. Idejas forma lieto `multipart/form-data`. Laukā `image` var izvēlēties vienu failu. Saite uz idejas vietni paliek laukā `url`. Pārlūka priekšskatījums izmanto pagaidu adresi `blob:`, ko lapas drošības politika atļauj attēliem.
2. Funkcija `app.read_form` skaita saņemtos baitus. Tikai idejas saglabāšanai papildus formas 64 KiB atļauts viens attēls līdz 10 MiB. `images.from_form` noraida patvaļīgu attēla adresi. `images.thumbnail` pārbauda formātu pēc satura un ierobežo izmēru līdz 25 megapikseļiem. Atbalstīti JPEG, PNG, WebP un HEIC/HEIF. SVG failus nepieņem.
3. Lai taupītu servera atmiņu, programma vienlaikus apstrādā vienu foto. Pillow un pillow-heif nolasa attēlu, pielāgo orientāciju un samazina garāko malu līdz 1024 pikseļiem. Jaunais JPEG satur tikai attēlu bez sākotnējiem EXIF un GPS datiem. Tā izmērs nepārsniedz 200 KiB.
4. Serveris pārvērš JPEG baitus Base64 tekstā un ar formāta norādi glabā esošajā laukā `ideas.image_url`. Labošana bez jauna faila saglabā arī agrāko ārējo attēla saiti. Izvēle `remove_image=1` noņem personīgās idejas foto. Agrāk izveidotās kopijas tabulā `event_ideas` paliek nemainīgas.
5. Saraksts un pasākums saņem īsas iekšējas adreses. Pārlūks attēlu ielādē atsevišķi pēc piekļuves pārbaudes. MCP vaicājumā attēla lauks ir tukšs. Katrs pasākums glabā savu kopiju, tāpēc daudzām lielām kolekcijām vajadzētu atsevišķu failu glabātuvi.

## Aprēķini un datu pārbaude

- **Visa diena.** Ja atzīmēta rūtiņa `all_day`, serveris saglabā `events.duration` kā `NULL`. Katrai dienai ir viena izvēle. Lapa un MCP rāda tikai datumu. MCP laukā `all_day` atgriež `true`, un intervāla beigas ir nākamais datums.
- **Mēneša kalendārs.** Ātrā izvēle, datumu izņēmumi un stundu atkārtošana darbdienām, brīvdienām vai visām dienām aizpilda tos pašus formas laukus `slots` kā manuālā izvēle. `database.save_availability` vienā transakcijā aizstāj dalībnieces iepriekšējās atzīmes un atjaunina `submitted_at`. Siltumkartē `day_counts` rāda katra datuma lielāko vienlaikus pieejamo dalībnieču skaitu visam pasākuma ilgumam. Izvēloties datumu, `heatmap` rāda pieejamo dalībnieču skaitu katrā stundā.
- **Laiks.** Funkcija `matching.schedule` atrod dalībnieču ID kopu šķēlumu visās pieprasītā intervāla stundās. Ja Līva tiek no 18 līdz 19 un Anna no 19 līdz 20, kopīga divu stundu intervāla nav. Vienādu labāko rezultātu gadījumā atgriež visus intervālus. Tukša iesniegta izvēle nozīmē “netieku”. Neatbildējušās uzskaita atsevišķi.
- **Balsis.** Pēc pieejamības iesniegšanas katra dalībniece drīkst balsot. Kombinācija `(event_id, user_id, idea_id)` ir unikāla. Atkārtota balss aizstāj iepriekšējo. Kad visas ir nobalsojušas par katru ideju, `matching.ranking` sakārto katras kategorijas idejas pēc pozitīvo balsu skaita dilstoši. Trīs balsis “Gribu” no četrām dalībniecēm dod 75 %. Vienāds balsu skaits dod vienādu vietu.
- **Izmaksas.** Funkcija `matching.costs` summē zināmās cenas personai. Nulle nozīmē bezmaksas piedāvājumu. Ja trūkst cenas, summa ir nepilnīga. Budžets neierobežo atlasi.
- **Ievade.** Funkcija `validation.field` noņem atstarpes teksta sākumā un beigās un noraida tukšu nosaukumu. `validation.money` noraida negatīvu cenu, bet `validation.event` noraida beigu datumu pirms sākuma datuma. Serveris atgriež formu ar HTTP statusu 400 un paskaidrojumu latviski. SQL vaicājumos lietotājas ievadītās vērtības nodod atsevišķi no komandas teksta.
- **Jauna pasākuma datumi.** Funkcija `validation.riga_today` nosaka šodienu laika joslā `Europe/Riga`. Abiem datumu laukiem formā agrākais datums ir šodiena. Iesniedzot formu, `validation.event` pārbauda datumu no jauna arī tad, ja forma atvērta pirms pusnakts. Ja sākums ir pagātnē, serveris atgriež HTTP 400, parāda kļūdu un nesaglabā pasākumu. Gan stundu, gan visas dienas pasākumu šodienai drīkst izveidot jebkurā stundā. Šī pārbaude neskar jau saglabātos pasākumus un to pieejamību.
- **Apstiprināšana.** Funkcija `database.lock_event` bloķē konkrēto pasākuma rindu līdz transakcijas beigām. Tikai organizatore var saglabāt gala izvēli, kad savāktas visas balsis. Pēc apstiprināšanas serveris noraida balsojuma un pieejamības izmaiņas.
- **Kalendārs.** Funkcija `app.calendar_url` pārveido izvēlēto Rīgas laiku uz UTC un izveido aizpildītu Google Calendar saiti. Visas dienas saitei izmanto izvēlēto datumu un nākamās dienas datumu bez pulksteņa laika. Lietotāja pati saglabā ierakstu.

## MCP rīki

Claude savienotājā ievada `https://planmingle-1hem.onrender.com/mcp`. Rezultātus salīdzina ar [publisko lapu](https://planmingle-1hem.onrender.com).

Claude pēc jautājuma un rīku aprakstiem izvēlas rīku un izsauc to pa HTTP ceļā `/mcp`. Katram rīkam ir viens parametrs `event`. Veselu skaitli vai tekstu tikai ar cipariem serveris uztver kā ID. Citu tekstu salīdzina ar pilnu pasākuma nosaukumu, neņemot vērā burtu lielumu. Vienādu nosaukumu gadījumā jāprecizē ID. Ja ieraksta nav, rīks atbild “Pasākums nav atrasts.”

| Rīks | Kad to izmanto | Ko atgriež |
|---|---|---|
| `get_event_status` | Lai uzzinātu, kuras ir atbildējušas un kuras netiek nevienā laikā | Iesniegušo, tukšu izvēli iesniegušo un vēl neatbildējušo segvārdus, saņemto balsu skaitu un kopējo vajadzīgo balsu skaitu |
| `find_best_dates` | Lai atrastu laiku visam pasākuma ilgumam | Labākos intervālus Rīgas laikā, pieejamo dalībnieču skaitu katrā intervālā un atsevišķus sarakstus ar tām, kuras netiek vai vēl nav atbildējušas |
| `get_voting_results` | Lai salīdzinātu idejas | Līdz pilnam balsojumam tikai progresu, pēc tam vietas katrā izvēlētajā kategorijā, balsu skaitu un procentus |

**Pieejamības piemērs.** Kamēr Anna nav atbildējusi, abi pieejamības rīki viņu rāda sarakstā `waiting`. Ja Anna iesniedz tukšu izvēli, `database.detail` redz iesniegšanas laiku un nevienu atzīmētu stundu vai dienu. Anna ir atbildējusi (`submitted`) un netiek nevienā laikā (`unavailable`). Abi rīki to paskaidro laukā `availability_message`. Ja Anna atzīmē tikai pēcpusdienu, viņa vairs nav sarakstā `unavailable`. Rīta intervāla sarakstā `missing` viņa joprojām būs, jo tajā iekļauj visas atbildējušās, kuras netiek uz visu konkrēto intervālu.

**Balsošanas piemērs.** Četrām dalībniecēm un 12 idejām vajag 48 balsis (`expected_votes`). Ja saņemtas 36 (`votes`), vēl trūkst 12. Kad savāktas visas balsis, `complete` ir `true` un tops ir redzams. Līdz organizatores apstiprinājumam pasākuma statuss paliek `open` un balsis var labot. Pēc apstiprinājuma statuss ir `confirmed`.

Katram rīkam ir norāde `readOnlyHint=True`. Rakstīšanu datubāzē šī pieprasījuma laikā liedz PostgreSQL transakcijas režīms `READ ONLY` funkcijā `database.demo_event`. Režīms `REPEATABLE READ` nodrošina, ka visi viena izsaukuma vaicājumi redz vienu datu stāvokli. Nākamais izsaukums sāk jaunu transakciju un redz lapā saglabātās izmaiņas. Rīkos nav nepieciešama profila sesija, tāpēc izmanto tikai izdomātus datus. Atbildēs nav paroļu jaucējvērtību, sesiju, personīgo piezīmju vai individuālo balsu.

## Lokālā palaišana

1. Atver projekta sakni VS Code un izveido PowerShell termināli. Ar Python 3.14 izveido virtuālo vidi un instalē fiksētās pakotņu versijas.

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. Ja datubāze jau sagatavota ar aktuālo shēmu, norādi tikai lietotnes `DATABASE_URL` lokālajā `.env` un pārej uz 4. soli. Jaunā PostgreSQL datubāzē ar administratora tiesībām vienreiz izpildi [schema.sql](../schema.sql). Izveido atsevišķu lietotnes pieslēgšanās lomu un piešķir tai dalību lomā `planmingle_app`. Lietotnei nav vajadzīgas administratora tiesības. Esošai shēmai bez profila dzēšanas tiesībām tabulas īpašnieks izpilda [003_delete_profile.sql](../migrations/003_delete_profile.sql). Tā piešķir lietotnes lomai tikai papildu `DELETE` tiesību tabulai `planmingle.users`. Ja vēl nav tabulas `planmingle.user_sessions`, pirms jaunās versijas palaišanas shēmas īpašnieks vienreiz izpilda [004_user_sessions.sql](../migrations/004_user_sessions.sql). Vecākas shēmas atjaunināšana aprakstīta [README](../README.md).
3. Lokālajā, Git ignorētajā `.env` norādi lietotnes `DATABASE_URL`. Pirmajai datu ielādei papildus norādi `ADMIN_DATABASE_URL` un katram profilam savu `DEMO_PIN_1` līdz `DEMO_PIN_4`. Tukšā shēmā vienreiz izpildi `.\.venv\Scripts\python.exe seed.py`. Iegūsi četrus profilus, 20 idejas un divus pasākumus. Pēc ielādes administratora piekļuvi un PIN mainīgos izņem no lietotnes vides.
4. Pārbaudi aprēķinus un palaid serveri.

   ```powershell
   .\.venv\Scripts\python.exe -m unittest discover -s tests -v
   .\.venv\Scripts\python.exe -m uvicorn app:app --reload
   ```

5. Atver `http://127.0.0.1:8000` un piesakies. Pievieno izdomātu ideju, apturi serveri ar Ctrl+C un palaid to vēlreiz. Pēc atkārtotas pieteikšanās atrodi saglabāto ideju pēc nosaukuma.
6. Kamēr serveris darbojas, citā terminālī izpildi `.\.venv\Scripts\python.exe tests/check_mcp.py`. Skripts pārbauda trīs MCP rīkus ar abiem sākotnējiem pasākumiem un neesošu ID. Atsevišķo PostgreSQL testu iestatījumi ir [README pārbaudes sadaļā](../README.md#pārbaudes).

## Izvietošana un robežas

1. Izmanto sagatavoto Supabase PostgreSQL datubāzi. Tikai tukšai datubāzei vajadzīga shēmas izveide un demonstrācijas datu ielāde.
2. Render panelī piesaisti GitHub repozitorija zaru `main` un izmanto [render.yaml](../render.yaml) kā Blueprint. Pārbaudi, ka paredzēts viens Python tīmekļa serviss ar plānu `free`. Būvēšanas komanda ir `pip install -r requirements.txt`, palaišanas komanda ir `python -m uvicorn app:app --host 0.0.0.0 --port $PORT --no-access-log`.
3. Render slepenajā vides mainīgajā `DATABASE_URL` norādi Supabase lietotnes lomas pieslēgumu ar SSL. Failā `render.yaml` šim mainīgajam ir `sync: false`, tā vērtību Git nesaglabā. Administratora piekļuve un demonstrācijas profilu paroles Render nav vajadzīgas.
4. Pārbaudi izvietotā Git komita identifikatoru. Atver HTTPS adresi ar ceļu `/health`. Atbilde `{"status":"ok"}` apliecina servera darbību. Datubāzes pieslēgumu pārbaudi atsevišķi, piesakoties, saglabājot ideju un atrodot to pēc servisa pārstartēšanas. Pārbaudi arī sesiju. Pirms pārstartēšanas atver testa pasākuma pieejamības formu. Pēc pārstartēšanas tajā pašā pārlūkā iesniedz formu un pārbaudi, vai atbilde saglabāta bez atkārtotas pieteikšanās. Pārbaudi sarakstu, pasākumu un formu datorā un telefonā.
5. Skriptam `tests/check_mcp.py` kā argumentu nodod pilno publisko HTTPS adresi ar ceļu `/mcp`. Pievieno šo pašu adresi Claude kā pielāgotu savienotāju. Salīdzini atbildes ar lapā redzamo un pēc datu maiņas atkārto to pašu jautājumu. Savienošanas soļi ir [lietotāja pamācībā](LIETOTAJA_PAMACIBA.md).

Versija paredzēta vienai demonstrācijas grupai. Izmanto tikai izdomātus datus. Pieejamības režģis aptver līdz 31 dienai, no 08.00 līdz 23.00 pēc Rīgas laika. Pasākuma ilgums ir 1–15 veselas stundas vai viena kalendāra diena. Anonīmās sesijas un pieteikšanās mēģinājumu skaitītāji glabājas viena procesa atmiņā. Pēc restarta iepriekš atvērta pieteikšanās vai reģistrācijas forma jāatver no jauna. Pārejot no vecās versijas uz datubāzē glabātām sesijām, visām lietotājām vienreiz jāpiesakās no jauna.
