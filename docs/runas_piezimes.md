# PlanMingle aizstāvēšanas runas piezīmes

Atver `prezentacija.html` pārlūkā. Slaidiem izmanto bultiņas pa labi un pa kreisi. Dažas minūtes pirms demonstrācijas atver lietotnes un Claude cilnes. Pārbaudi, ka lapa atbild un sarunā ir ieslēgts PlanMingle savienotājs. Pirms ekrāna kopīgošanas aizver failus un cilnes ar piekļuves datiem.

## 1. PlanMingle

“Ja draudzenes grib satikties sestdien, ar jautājumu par brīvu dienu vien nepietiek. Man jāzina, vai mēs visas varam tikties vienā laikā un cik ilgi. Tāpēc izvēlējos veidot PlanMingle.”

Titullapā redzama lietotnes kalendāra ikona no `templates/plans.svg`.

## 2. Sestdienas plāns

“Pieņemsim, ka vienai draudzenei jāiet prom astoņos, bet otra tiek tikai sešos. Viņas abas var tikties sestdien, taču trim stundām laika nepietiks. Sarakstē šādu nesakritību var viegli palaist garām.”

## 3. Dalībnieču ceļš

“Grupas uzaicinājuma saite der vienai reģistrācijai 24 stundās. Profilā varu mainīt vārdu un izvēlēties kādu no astoņām ikonām. Lai piedalītos konkrētā pasākumā, man jābūt tā dalībnieču sarakstā. Ar pasākuma saiti vien nepietiek.”

Parādi idejas kartīti un plānošanas formu. Atzīmē **Visa diena** un parādi, ka stundu izvēlne vairs nav aktīva. Noņem atzīmi, lai atgrieztos pie trim stundām. Organizatore pati ir dalībniece.

“Ja piedāvāts viss decembris un netieku tikai trīs dienas, spiežu **Tieku visās dienās** un izslēdzu trīs datumus. Ar četriem klikšķiem esmu izvēlējusies 28 dienas. Ja darbdienās tieku tikai vakaros, varu vienas dienas stundas piemērot visām darbdienām un beigās norādīt izņēmumus.”

## 4. Tehniskā uzbūve

“Katram pasākumam ir unikāls numurs jeb ID. Tabulas `event_participants` lauks `event_id` atsaucas uz `events.id`. Tādēļ vienam pasākumam var piesaistīt vairākas dalībnieces.”

“Funkcija `create_event` failā `database.py` vienā transakcijā saglabā pasākumu, dalību un atbilstošo ideju kopijas tabulā `event_ideas`. Ja trūkst vajadzīgās kategorijas idejas, nepaliek daļēji izveidots pasākums. Ja vēlāk izdzēšu ideju savā sarakstā, pasākums saglabā agrāko izvēli.”

Parādi, kā `database.py` funkcija `detail` sagatavo pasākuma datus. Pārlūks saņem HTML lapu, bet Claude saņem izvēlētos laukus no MCP rīka. Abi izmanto aprēķinus failā `matching.py`.

## 5. Kopīgais laiks

Piemērs uz slaida ir izdomāts algoritma skaidrošanai. Pirmajā stundā tiek Anna un Māra, otrajā visas trīs, pēdējā Anna un Elza. Visos sarakstos paliek tikai Anna. Matemātikā to sauc par kopu šķēlumu.

Parādi `matching.py` funkciju `schedule`. Katrā iespējamajā sākuma stundā tā meklē tās pašas personas visā intervālā. Mēneša siltumkartē `day_counts` rāda labāko skaitu katrai dienai. Nospied dienu, lai salīdzinātu to ar atsevišķo stundu skaitļiem. Visas dienas pasākumam skaita, cik dalībnieču atzīmējušas katru datumu.

“Atbilde bez atzīmēm nozīmē, ka netieku. Datubāzē paliek iesniegšanas laiks, tāpēc pārējās redz, ka esmu atbildējusi.”

## 6. Balsošana

“Piemērā viena dalībniece nospieda ‘Negribu’. Ja viņa vēl nebūtu balsojusi, mēs pagaidām redzētu tikai progresu. Atbalstu rēķinu, dalot pozitīvo balsu skaitu ar visu dalībnieču skaitu un reizinot ar 100.”

Parādi `ranking` un `costs` failā `matching.py`. Nezināma cena nozīmē nepilnu summu. Nulle nozīmē, ka par šo variantu nav jāmaksā.

## 7. Dzīvā demonstrācija

Slaida jautājumi ir piemēri. Aizstāvēšanai sagatavo atsevišķu atvērtu pasākumu, jo pēc ceturtās T2 pārbaudes Anna jau būs atbildējusi. Izveido jaunu pasākumu ar atšķirīgu nosaukumu, piemēram, “Draudzeņu kino vakars”. Izvēlies pilsētu un kategoriju, kurā ir ideja, un uzaicini vēl vienu demonstrācijas profilu. Atstāj savu pieejamību neiesniegtu, lai demonstrācijā nebūtu jāmaina profils.

1. Atver pasākuma sadaļu **Dalībnieces**. Parādi, pie kuriem vārdiem rakstīts **Gaida pieejamību**.
2. Jautā Claude, piemēram, *Kuras dalībnieces vēl nav iesniegušas pieejamību pasākumam “Draudzeņu kino vakars”?* Lieto sava pasākuma precīzo nosaukumu. Atver rīka izsaukumu un pārbaudi, vai `get_event_status` saraksts `waiting` sakrīt ar lapu.
3. Lapā atzīmē trīs stundas, spied **Saglabāt pieejamību** un pārbaudi savu jauno statusu. Claude precīzi atkārto iepriekšējo jautājumu. Parādi jauno rīka izsaukumu un pārbaudi, vai tavs vārds tagad ir sarakstā `submitted` un vairs nav sarakstā `waiting`.
4. Atver **Manas idejas**, spied **Pievienot ideju** un nosaukumā ievadi tikai dažas atstarpes. Aizpildi pilsētu, izvēlies kategoriju un spied **Saglabāt ideju**. Serveris noņem atstarpes teksta sākumā un beigās, tāpēc nosaukums ir tukšs. Parādi paziņojumu *Aizpildi lauku “Nosaukums”.* Izlabo nosaukumu.
5. Kopīgu laiku pārbaudi ar `find_best_dates`, bet pabeigtu topu ar `get_voting_results` pasākumam “Sestdienas brančs”. Ja plāns jau apstiprināts, lapā atver **Balsojuma rezultāti**.

Rīku apraksti un atgriežamie lauki ir failā `mcp_server.py`. Rezultātus nosauc pēc faktiskā izsaukuma.

## 8. Secinājums un drošība

“Man svarīgākais secinājums ir tas, ka kopējais balsu skaits viens pats nenosaka veiksmīgu plānu. Organizatore redz arī izmaksas un to, kuras dalībnieces var piedalīties.”

“Pēc apstiprināšanas katra dalībniece var atvērt aizpildītu Google Calendar ierakstu un pati to saglabāt. Visas dienas pasākumam beigu datums ir nākamā diena, kuru kalendārs vairs neieskaita.”

Parādi `confirm` failā `database.py`. Serveris pārbauda organizatores tiesības un balsojuma pabeigšanu. Paroles pārbaudei lietotne izmanto Argon2 jaucējvērtību. Publiskajam MCP serverim ir tikai lasīšanas rīki, tāpēc demonstrācijai lietoju izdomātus datus. Pirms lietošanas īstā draugu grupā arī MCP piekļuvei vajadzētu pārbaudīt lietotāja tiesības.
