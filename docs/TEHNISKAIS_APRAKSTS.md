# PlanMingle tehniskais apraksts

PlanMingle palīdz draugu grupai izvēlēties kopīgu laiku, aktivitāti un ēdināšanas vietu. Pasākuma organizatore pieņem gala lēmumu. Tīmekļa lapa un Claude izmanto vienu PostgreSQL datubāzi un vienus aprēķinus.

## Uzbūve

```text
Pārlūks ── HTTPS ──► FastAPI (app.py) ──► Jinja2 veidnes, CSS un JavaScript
                         │
                         ├── sessions.py       profila sesija un pieteikšanās mēģinājumi
                         ├── validation.py     ievades pārbaude serverī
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

Render palaiž vienu Python procesu. Pārlūks nosūta formas datus FastAPI. Serveris pārbauda sesiju un ievadi, izpilda parametrizētu SQL vaicājumu ar psycopg un atgriež HTML vai pāradresē uz atjaunināto lapu. Claude sūta MCP pieprasījumus tam pašam serverim. Lasīšanas rīki saņem datus no kopīgās funkcijas `database.detail`.

Pēc paroles pārbaudes serveris piešķir jaunu nejaušu sesijas atslēgu. Pārlūks to saņem sīkdatnē, bet profila ID paliek serverī. Katrai formas iesniegšanai serveris salīdzina formas CSRF marķieri ar sesijā glabāto. Neveiksmīgi pieteikšanās mēģinājumi tiek ierobežoti gan pēc profila, gan IP adreses.

## Datubāzes saites

| Tabula | Saturs un saites |
|---|---|
| `users` | Profils, segvārds, avatārs un Argon2 paroles jaucējvērtība laukā `pin_hash`. |
| `invitations` | `inviter_id` norāda uz lietotāju. Glabā tikai saites koda SHA-256 jaucējvērtību un derīguma termiņu. |
| `ideas` | Personīgās idejas. Lauks `user_id` norāda uz `users.id`. |
| `events` | Pasākums, ilgums un gala izvēle. `created_by` norāda uz organizatores profilu. |
| `event_participants` | Pāris `(event_id, user_id)` saista pasākumu un profilu. `submitted_at` parāda, vai pieejamība iesniegta. |
| `availability` | Viena brīva stunda vai visas dienas atzīme plkst. 00.00. Dalības un laika kombinācija ir unikāla. |
| `event_ideas` | Pasākuma ideju kopijas. `source_id` norāda uz sākotnējo ideju, kamēr tā pastāv. |
| `votes` | Dalībnieces atbilde `liked`. Atslēgas ietver pasākuma ID, tāpēc nevar nobalsot par cita pasākuma ideju. |

Katram profilam ir līdz vienai aktīvai saitei. Pārlūks nolasa kodu no URL fragmenta un nosūta to reģistrācijas formā. Serveris vienā transakcijā dzēš derīgu uzaicinājumu un izveido profilu. Ja vārds jau aizņemts, transakcija tiek atsaukta un saiti var izmantot vēlreiz.

Izveidojot pasākumu, serveris vienā transakcijā pievieno organizatori, uzaicinātās dalībnieces un ideju kopijas pēc pilsētas un kategorijas. Ja kādā vajadzīgajā kategorijā trūkst ideju, serveris atsauc visu darbību. Personīgās idejas dzēšana kopijai iestata `source_id` vērtību `NULL`. Pasākuma vēsture saglabājas.

## Aprēķini un datu pārbaude

- **Visa diena.** Ja atzīmēta rūtiņa `all_day`, serveris saglabā `events.duration` kā `NULL`. Katrai dienai ir viena izvēle. Lapa un MCP rāda tikai datumu. MCP laukā `all_day` atgriež `true`, un intervāla beigas ir nākamais datums.
- **Mēneša kalendārs.** Ātrā izvēle aizpilda tos pašus formas laukus `slots` kā manuālā izvēle. Siltumkartes laukā `day_counts` katram datumam glabā lielāko vienlaikus pieejamo dalībnieču skaitu visam pasākuma ilgumam. Atsevišķo stundu skaitu rāda `heatmap`.
- **Laiks.** Funkcija `matching.schedule` atrod dalībnieču ID kopu šķēlumu visās pieprasītā intervāla stundās. Ja Līva tiek no 18 līdz 19 un Anna no 19 līdz 20, kopīga divu stundu intervāla nav. Vienādu labāko rezultātu gadījumā atgriež visus intervālus. Tukša iesniegta izvēle nozīmē “netieku”. Neatbildējušās uzskaita atsevišķi.
- **Balsis.** Kombinācija `(event_id, user_id, idea_id)` ir unikāla. Atkārtota balss aizstāj iepriekšējo. Kad visas ir nobalsojušas par katru ideju, `matching.ranking` sakārto katras kategorijas idejas pēc pozitīvo balsu skaita. Trīs balsis no četrām dod 75 %. Vienāds balsu skaits dod vienādu vietu.
- **Izmaksas.** Funkcija `matching.costs` summē zināmās cenas personai. Nulle nozīmē bezmaksas piedāvājumu. Ja trūkst cenas, summa ir nepilnīga. Budžets neierobežo atlasi.
- **Ievade.** Serveris noraida, piemēram, tukšu nosaukumu, beigu datumu pirms sākuma datuma un negatīvu cenu. SQL vaicājumos lietotājas ievadītās vērtības nodod atsevišķi no komandas teksta.
- **Apstiprināšana.** Funkcija `database.lock_event` bloķē konkrēto pasākuma rindu līdz transakcijas beigām. Tikai organizatore var saglabāt gala izvēli, kad savāktas visas balsis. Pēc apstiprināšanas serveris noraida balsojuma un pieejamības izmaiņas.
- **Kalendārs.** Funkcija `app.calendar_url` pārveido izvēlēto Rīgas laiku uz UTC un izveido aizpildītu Google Calendar saiti. Visas dienas saitei izmanto izvēlēto datumu un nākamās dienas datumu bez pulksteņa laika. Lietotāja pati saglabā ierakstu.

## MCP rīki

Katram rīkam ir viens parametrs `event` ar pasākuma ID vai nosaukumu. Vienādu nosaukumu gadījumā jāprecizē ID. Ja ieraksta nav, rīks atbild “Pasākums nav atrasts.”

| Rīks | Kad to izmanto | Ko atgriež |
|---|---|---|
| `get_event_status` | Lai uzzinātu, kuru atbildes vēl gaida | Iesniegušo un gaidāmo dalībnieču segvārdus, iesniegto un gaidāmo balsu skaitu |
| `find_best_dates` | Lai atrastu laiku visam pasākuma ilgumam | Labākos intervālus Rīgas laikā, pieejamo skaitu un gaidāmās atbildes |
| `get_voting_results` | Lai salīdzinātu idejas | Līdz pilnam balsojumam tikai progresu, pēc tam vietas katrā izvēlētajā kategorijā, balsu skaitu un procentus |

Funkcija `database.demo_event` izmanto tikai lasāmu transakciju. Rīku atbildēs nav paroļu jaucējvērtību, sesiju, personīgo piezīmju vai individuālo balsu. Publiski redzamie dati paredzēti demonstrācijai.

## Lokālā palaišana

1. Atver projekta sakni VS Code un izveido PowerShell termināli. Ar Python 3.14 izveido virtuālo vidi un instalē fiksētās pakotņu versijas.

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. Jaunā PostgreSQL datubāzē ar administratora tiesībām vienreiz izpildi `schema.sql`. Izveido atsevišķu lietotnes pieslēgšanās lomu un piešķir tai dalību lomā `planmingle_app`. Lietotnei nav vajadzīgas administratora tiesības.
3. Lokālajā, Git ignorētajā `.env` norādi lietotnes `DATABASE_URL`. Pirmajai datu ielādei papildus norādi `ADMIN_DATABASE_URL` un katram profilam savu `DEMO_PIN_1` līdz `DEMO_PIN_4`. Tukšā shēmā vienreiz izpildi `.\.venv\Scripts\python.exe seed.py`. Iegūsi četrus profilus, 20 idejas un divus pasākumus. Pēc ielādes administratora piekļuvi un PIN mainīgos izņem no lietotnes vides.
4. Pārbaudi aprēķinus un palaid serveri.

   ```powershell
   .\.venv\Scripts\python.exe -m unittest discover -s tests -v
   .\.venv\Scripts\python.exe -m uvicorn app:app --reload
   ```

5. Atver `http://127.0.0.1:8000`. Pievieno ideju, apturi serveri ar Ctrl+C un palaid to vēlreiz. Pēc atkārtotas pieteikšanās idejai jābūt saglabātai.

## Izvietošana un robežas

Supabase projektā sagatavo shēmu un demonstrācijas datus tāpat kā lokāli. Render tīmekļa servisam piesaisti GitHub repozitoriju. Būvēšanas komanda ir `pip install -r requirements.txt`, palaišanas komanda ir `uvicorn app:app --host 0.0.0.0 --port $PORT`. Render vides mainīgajā `DATABASE_URL` glabā lietotnes lomas pieslēgumu. Claude pielāgotajam savienotājam izmanto publicētās HTTPS adreses ceļu `/mcp`. Pārbaudi, vai pēc izmaiņas lapā atkārtots Claude jautājums atspoguļo jaunos datus.

Versija paredzēta vienai demonstrācijas grupai. Izmanto tikai izdomātus datus. Pieejamības režģis aptver līdz 31 dienai, no 08.00 līdz 23.00 pēc Rīgas laika. Pasākuma ilgums ir 1–15 veselas stundas vai viena kalendāra diena. Sesijas un pieteikšanās mēģinājumu skaitītāji glabājas viena procesa atmiņā. Pēc restarta jāpiesakās no jauna, bet PostgreSQL ieraksti saglabājas.
