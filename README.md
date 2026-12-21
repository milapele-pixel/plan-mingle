# PlanMingle

Draugu grupa apkopo idejas, atzīmē brīvās stundas un balso par aktivitātēm un ēdināšanas vietām. Organizatore izvēlas laiku, pārbauda izmaksas un apstiprina plānu. Gan lapa, gan trīs MCP rīki lasa vienu PostgreSQL datubāzi.

[Publiskā demonstrācija](https://planmingle-1hem.onrender.com) · [Claude savienotāja adrese](https://planmingle-1hem.onrender.com/mcp)

Sadaļā **Manas idejas** vari pievienot vienu JPEG, PNG, WebP vai HEIC/HEIF attēlu no datora vai telefona galerijas. Failam jābūt līdz 10 MiB un 25 megapikseļiem. Serveris ar Pillow un pillow-heif izveido samazinātu JPEG kopiju bez EXIF datiem. Parastā saite uz idejas vietni paliek atsevišķā laukā. Publiskajā demonstrācijā izmanto tikai izdomātus piemērus un attēlus bez personiskas informācijas.

## Palaišana ar Python 3.14

Atver projekta mapi VS Code un izvēlies **Terminal → New Terminal**. PowerShell vidē izveido atsevišķu Python vidi un uzstādi bibliotēkas.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Ja demonstrācijas datubāzei jau ir aktuālā shēma, vajadzīgs tikai `DATABASE_URL` lokālajā `.env`. Tad pārej pie servera palaišanas.

### Jauna datubāze

1. Tukšā PostgreSQL datubāzē vienreiz izpildi [schema.sql](schema.sql) ar administratora tiesībām. Ja izmanto Supabase, atver sava jaunā projekta SQL Editor. Shēmai `planmingle` nav jābūt publiski pieejamai.
2. Datubāzes administratora panelī izveido atsevišķu pieslēgšanās lomu ar stipru paroli. Piešķir tai dalību lomā `planmingle_app`. Lietotne izmanto šo ierobežoto lomu.
3. Izveido Git ignorētu `.env` projekta saknē. Mainīgajā `DATABASE_URL` ievieto lietotnes lomas pieslēgumu. Supabase gadījumā izmanto Session pooler ar SSL. Vienreizējai ielādei pievieno `ADMIN_DATABASE_URL` un katram profilam savu sešciparu kodu mainīgajos `DEMO_PIN_1`, `DEMO_PIN_2`, `DEMO_PIN_3`, `DEMO_PIN_4`. Failu nepublicē.
4. Izpildi `.\.venv\Scripts\python.exe seed.py`. Ielāde izveido četrus profilus, 20 idejas un divus pasākumus. Saglabā kodus privāti. Publicētā servera darbam vajadzīgs tikai `DATABASE_URL`.

### Esošas datubāzes atjaunināšana

Pirms jaunās lietotnes versijas palaišanas shēmas īpašnieks secīgi izpilda tikai trūkstošās migrācijas. Jaunai datubāzei pietiek ar aktuālo `schema.sql`.

1. [001_profiles.sql](migrations/001_profiles.sql) pievieno profilu uzaicinājumus.
2. [002_all_day.sql](migrations/002_all_day.sql) pievieno visas dienas pasākumu atbalstu.
3. [003_delete_profile.sql](migrations/003_delete_profile.sql) piešķir lietotnes lomai dzēšanas tiesību tabulai `planmingle.users`. Pati migrācija datus nemaina.
4. [004_user_sessions.sql](migrations/004_user_sessions.sql) izveido privāto tabulu `planmingle.user_sessions`. Pārejot no atmiņā glabātām sesijām, lietotājām vienreiz jāpiesakās no jauna.

Pārejot uz versiju ar foto pievienošanu, atkārtoti instalē pakotnes no `requirements.txt`. Attēli izmanto esošās datubāzes teksta kolonnas. Atsevišķa migrācija vai failu glabātuve tiem nav vajadzīga.

### Serveris

```powershell
.\.venv\Scripts\python.exe -m uvicorn app:app --reload
```

Atver [lokālo lapu](http://127.0.0.1:8000), ievadi profila vārdu un paroli (sākotnējiem profiliem līdzšinējo kodu). Serveri aptur ar Ctrl+C. Pieteikšanās paliek spēkā līdz astoņām stundām arī pēc servera pārstartēšanas. Iepriekš atvērta pieteikšanās vai reģistrācijas forma pēc pārstartēšanas jāatver no jauna.

## Pārbaudes

- Aprēķini, ievade, attēlu formāti un Rīgas laika maiņa — `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`.
- Pilnam scenārijam ar lokālo PostgreSQL pirms tās pašas komandas iestati `$env:RUN_LOCAL_DB_TESTS="1"`. Vajadzīgi abi lokālie pieslēgumi. Tests izveido atsevišķu pagaidu shēmu ar diviem izdomātiem profiliem un nejaušām parolēm. Pēc pārbaudes to noņem.
- Kad serveris darbojas, otrā terminālī izpildi `.\.venv\Scripts\python.exe tests/check_mcp.py`. Pārbaude izmanto sākotnējo pasākumu nosaukumus un neesošu ID.

## Publicēšana

Esošo demonstrāciju apkalpo viens Render serviss. Pirmreizējai izvietošanai jaunā vidē Render panelī izvēlies **New → Blueprint**, piesaisti šo repozitoriju un pārbaudi [render.yaml](render.yaml). Servisa plānam jābūt Free. Render slepenajā mainīgajā `DATABASE_URL` norādi Supabase lietotnes lomas pieslēgumu ar SSL. Pēc palaišanas pārbaudi `/health`, piesakies un atver pasākumu. Savienotāju pārbaudi ar MCP klientu, piemēram, nododot pilno HTTPS adresi ar `/mcp` kā argumentu skriptam `tests/check_mcp.py`.

Publiskie rīki `get_event_status`, `find_best_dates` un `get_voting_results` datus tikai lasa. Izmanto izdomātus piemērus. Vietne paredzēta vienai demonstrācijas grupai un vienam servera procesam.

## Materiāli

- [Lietotāja pamācība](docs/LIETOTAJA_PAMACIBA.md)
- [Tehniskais apraksts](docs/TEHNISKAIS_APRAKSTS.md)
- [11 slaidu prezentācija PDF formātā](PlanMingle_prezentacija.pdf), [HTML versija](docs/prezentacija.html) un [runas piezīmes](docs/runas_piezimes.md)

Vizuālajā noformējumā izmantoti iesniegtā “Pulss” maketa fotoattēli un [DM Sans](static/DM-Sans-LICENSE.txt) fonts.
