# PlanMingle aizstāvēšanas runas piezīmes

Atver `prezentacija.html` pārlūkā. Slaidiem izmanto bultiņas pa labi un pa kreisi. Pirms demonstrācijas atver arī lietotnes un Claude cilnes.

## 1. PlanMingle

“Ja draudzenes grib satikties sestdien, ar jautājumu par brīvu dienu vien nepietiek. Man jāzina, vai mēs visas varam tikties vienā laikā un cik ilgi. Tāpēc izvēlējos veidot PlanMingle.”

Titullapā redzama lietotnes kalendāra ikona no `templates/plans.svg`.

## 2. Sestdienas plāns

“Pieņemsim, ka vienai draudzenei jāiet prom astoņos, bet otra tiek tikai sešos. Viņas abas var tikties sestdien, taču trim stundām laika nepietiks. Sarakstē šādu nesakritību var viegli palaist garām.”

## 3. Dalībnieču ceļš

Parādi idejas kartīti un plānošanas formu. Paskaidro, ka organizatore arī ir dalībniece. Veidojot pasākumu, lietotne nokopē tobrīd atbilstošās idejas tabulā `event_ideas`. Ja vēlāk izdzēšu ideju savā sarakstā, pasākums saglabā agrāko izvēli.

Koda piemērs ir `create_event` failā `database.py`.

## 4. Tehniskā uzbūve

“Katram pasākumam ir unikāls numurs jeb ID. Tabulas `event_participants` lauks `event_id` atsaucas uz `events.id`. Tādēļ vienam pasākumam var piesaistīt vairākas dalībnieces.”

Parādi, kā `database.py` funkcija `detail` sagatavo pasākuma datus. Pārlūks saņem HTML lapu, bet Claude saņem izvēlētos laukus no MCP rīka. Abi izmanto aprēķinus failā `matching.py`.

## 5. Kopīgais laiks

Piemērs uz slaida ir izdomāts algoritma skaidrošanai. Pirmajā stundā tiek Anna un Māra, otrajā visas trīs, pēdējā Anna un Elza. Visos sarakstos paliek tikai Anna. Matemātikā to sauc par kopu šķēlumu.

Parādi `matching.py` funkciju `schedule`. Atšķirība starp tukšu iesniegtu izvēli un neatbildēšanu redzama dalībnieču sarakstā.

## 6. Balsošana

“Piemērā viena dalībniece nospieda ‘Negribu’. Ja viņa vēl nebūtu balsojusi, mēs pagaidām redzētu tikai progresu. Atbalstu rēķinu, dalot pozitīvās balsis ar uzaicināto skaitu.”

Parādi `ranking` un `costs` failā `matching.py`. Nezināma cena nozīmē nepilnu summu. Nulle nozīmē, ka par šo variantu nav jāmaksā.

## 7. Dzīvā demonstrācija

1. Atver “Meiteņu vakars” un atrodi dalībnieci, kura vēl nav atbildējusi. Ja visas jau atbildējušas, izvēlies citu atvērtu piemēru ar neatbildējušu dalībnieci.
2. Jautā Claude, kuras dalībnieces vēl nav iesniegušas pieejamību, norādot pasākuma nosaukumu vai ID. Atver rīka izsaukumu un pārbaudi tā nosaukumu.
3. Neizrādot paroli, ar attiecīgo demonstrācijas profilu saglabā pieejamību lapā. Atkārto jautājumu Claude un pārbaudi, vai jaunajā rīka atbildē gaidītāju saraksts sakrīt ar lapu.
4. Atver **Manas idejas**, spied **Pievienot ideju** un nosaukumā ievadi tikai dažas atstarpes. Aizpildi pilsētu, izvēlies kategoriju un spied **Saglabāt ideju**. Serveris noņem atstarpes teksta sākumā un beigās, tāpēc nosaukums ir tukšs. Parādi servera kļūdas paziņojumu un izlabo nosaukumu.
5. Kopīgu laiku pārbaudi ar `find_best_dates`, bet pabeigtu topu ar `get_voting_results` pasākumam “Sestdienas brančs”.

Rīku apraksti un atgriežamie lauki ir failā `mcp_server.py`. Rezultātus nosauc pēc faktiskā izsaukuma.

## 8. Secinājums un drošība

“Man svarīgākais secinājums ir tas, ka kopējais balsu skaits viens pats nenosaka veiksmīgu plānu. Organizatore redz arī izmaksas un to, kuras dalībnieces var piedalīties.”

Parādi `confirm` failā `database.py`. Serveris pārbauda organizatores tiesības un balsojuma pabeigšanu. Paroles pārbaudei lietotne izmanto Argon2 jaucējvērtību. Publiskajam MCP serverim ir tikai lasīšanas rīki, tāpēc demonstrācijai lietoju izdomātus datus. Pirms lietošanas īstā draugu grupā arī MCP piekļuvei vajadzētu pārbaudīt lietotāja tiesības.

