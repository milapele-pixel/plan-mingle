# PlanMingle aizstāvēšanas runas piezīmes

## 1. PlanMingle

Ja izmanto prezentācijas HTML versiju, pārlūkā atver `prezentacija.html`. Slaidiem izmanto bultiņas pa labi un pa kreisi. Dažas minūtes pirms demonstrācijas atver lietotnes un Claude cilnes. Pārbaudi, ka lapa atbild un sarunā ir ieslēgts PlanMingle savienotājs. Pirms ekrāna kopīgošanas aizver failus un cilnes ar piekļuves datiem.

“Ja draudzenes grib satikties sestdien, ar jautājumu par brīvu dienu vien nepietiek. Man jāzina, vai mēs visas varam tikties vienā laikā un cik ilgi. Tāpēc izvēlējos veidot PlanMingle.”

Titullapā redzama lietotnes kalendāra ikona no `templates/plans.svg`.

## 2. Kur palika sestdienas plāns?

“Pieņemsim, ka vienai draudzenei jāiet prom astoņos, bet otra tiek tikai sešos. Viņas abas var tikties sestdien, taču trim stundām laika nepietiks. Sarakstē šādu nesakritību var viegli palaist garām.”

## 3. Kā top kopīgais plāns

“Grupas uzaicinājuma saite der vienai reģistrācijai 24 stundās. Profilā varu mainīt vārdu un izvēlēties kādu no astoņām ikonām. Lai piedalītos konkrētā pasākumā, man jābūt tā dalībnieču sarakstā. Ar pasākuma saiti vien nepietiek.”

Parādi idejas kartīti un plānošanas formu. Atzīmē **Visa diena** un parādi, ka stundu izvēlne vairs nav aktīva. Noņem atzīmi, lai atgrieztos pie trim stundām. Organizatore pati ir dalībniece.

“Ja piedāvāts viss decembris un netieku tikai trīs dienas, spiežu **Tieku visās dienās** un izslēdzu trīs datumus. Ar četriem klikšķiem esmu izvēlējusies 28 dienas. Ja darbdienās tieku tikai vakaros, varu vienas dienas stundas piemērot visām darbdienām un beigās norādīt izņēmumus.”

## 4. Viena datubāze lapai un Claude

“Katram pasākumam ir unikāls numurs jeb ID. Tabulas `event_participants` lauks `event_id` atsaucas uz `events.id`. Tādēļ vienam pasākumam var piesaistīt vairākas dalībnieces.”

“Funkcija `create_event` failā `database.py` vienā transakcijā saglabā pasākumu, dalību un atbilstošo ideju kopijas tabulā `event_ideas`. Ja trūkst vajadzīgās kategorijas idejas, nepaliek daļēji izveidots pasākums. Ja vēlāk izdzēšu ideju savā sarakstā, pasākums saglabā agrāko izvēli.”

Parādi, kā `database.py` funkcija `detail` sagatavo pasākuma datus. Pārlūks saņem HTML lapu, bet Claude saņem izvēlētos laukus no MCP rīka. Abi izmanto aprēķinus failā `matching.py`.

## 5. Datubāze. Deviņas Supabase PostgreSQL tabulas

“Piemēram, Anna ir viena lietotāja tabulā `users`. Viņas profils var piedalīties vairākos pasākumos. Tabulā `event_participants` vienā rindā glabājas Annas profila ID un “Meiteņu vakara” ID. Ārējās atslēgas sasaista šo rindu ar abiem ierakstiem.”

“Ja Anna 25. decembrī var ierasties no plkst. 18.00 līdz 21.00, lietotne tabulā `availability` saglabā trīs stundu atzīmes šim pasākumam. Annas balss tabulā `votes` attiecas uz pasākuma idejas kopiju. Ja Render pārstartē lietotni, tā no jauna pieslēdzas tai pašai PostgreSQL datubāzei Supabase vidē, un Annas atzīmes joprojām ir pieejamas.”

Supabase sadaļā Table Editor izvēlos shēmu planmingle un atveru tabulas events un event_participants, lai parādītu, kuras dalībnieces piedalās katrā pasākumā.

“Tabulā `user_sessions` glabājas sesijas atslēgas jaucējvērtība, lietotāja ID un derīguma termiņš. Anna pēc servera pārstartēšanas var iesniegt jau atvērtu formu, ja kopš pieteikšanās nav pagājušas astoņas stundas un sesija nav atsaukta.”

## 6. Kā tabulas ir saistītas?

Anna ir viena dalībniece tabulā users. Gan boulinga, gan piknika idejā lauks user_id norāda uz Annas id. Tā ir saite viens pret daudziem.

Anna var piedalīties vairākos pasākumos, un vienā pasākumā var būt vairākas dalībnieces. Saistību tabulā event_participants abas ārējās atslēgas kopā veido primāro atslēgu. Tādēļ Annu vienā pasākumā var reģistrēt tikai vienreiz.

Ja profils ir saistīts ar pasākumu, lietotne tā dzēšanu atsaka. Tā saglabājas dalība, ideju kopijas un balsis. Pārdēvējot profilu, tā ID nemainās.

## 7. Vai visas tiek uz trim stundām?

Piemērs uz slaida ir izdomāts algoritma skaidrošanai. Pirmajā stundā tiek Anna un Māra, otrajā visas trīs, pēdējā Anna un Elza. Visos sarakstos paliek tikai Anna. Matemātikā to sauc par kopu šķēlumu.

Parādi `matching.py` funkciju `schedule`. Katrā iespējamajā sākuma stundā tā meklē tās pašas personas visā intervālā. Mēneša siltumkartē `day_counts` rāda labāko skaitu katrai dienai. Nospied dienu, lai salīdzinātu to ar atsevišķo stundu skaitļiem. Visas dienas pasākumam skaita, cik dalībnieču atzīmējušas katru datumu.

“Atbilde bez atzīmēm nozīmē, ka netieku. Datubāzē paliek iesniegšanas laiks, tāpēc pārējās redz, ka esmu atbildējusi.”

## 8. Kā rēķināt atbalstu idejai?

“Piemērā viena dalībniece nospieda ‘Negribu’. Ja viņa vēl nebūtu balsojusi, mēs pagaidām redzētu tikai progresu. Atbalstu rēķinu, dalot pozitīvo balsu skaitu ar visu dalībnieču skaitu un reizinot ar 100.”

Parādi `ranking` un `costs` failā `matching.py`. Nezināma cena nozīmē nepilnu summu. Nulle nozīmē, ka par šo variantu nav jāmaksā.

## 9. Ko Claude var noskaidrot?

“Anna jau ir iesniegusi savu pieejamību. Kas mainīsies, ja viņa 25. decembrī tiks tikai no rīta? Pārbaudīšu, vai mainās gan labākais laiks, gan dalībnieču skaits.”

Pirms ekrāna kopīgošanas atver [PlanMingle](https://planmingle-1hem.onrender.com) divos logos. Parastajā logā piesakies Līvas profilā, privātajā logā Annas profilā. Abos atver “Meiteņu vakaru”. Ja plāns jau apstiprināts vai Annas atzīmes atšķiras no zemāk norādītajām, apstājies un pārbaudi datus. Demonstrācijā nebalso, nedzēs ierakstus un neapstiprini pasākumu.

**Abās reizēs uzdod Claude tieši šo jautājumu**

> Kad pasākuma “Meiteņu vakars” dalībnieces var tikties uz trim stundām, un cik dalībnieču no kopējā skaita var ierasties uz visu intervālu?

1. **0–3 min.** Līvas logā parādi pasākuma meklēšanu un sadaļu **Labākie laiki**. Pārbaudi, vai 25.12.26. no 18.00 līdz 21.00 tiek **4 no 4**. Uzdod jautājumu Claude. Atver rīka `find_best_dates` izsaukumu un salīdzini laiku un dalībnieču skaitu ar lapu.
2. **3–6 min.** Annas logā atver **Mana pieejamība · labot** un izvēlies 25. decembri. Noņem atzīmes **18–19, 19–20, 20–21** un atzīmē **09–10, 10–11, 11–12**. Pārējās dienas nemaini. Spied **Saglabāt pieejamību**.
3. **6–11 min.** Pārlādē Līvas lapu. Sagaidāms, ka labākais laiks joprojām būs 18.00–21.00, bet tagad tiks **3 no 4**. Atkārto jautājumu Claude un salīdzini jauno izsaukumu ar lapu. **Atjauno sākuma stāvokli arī tad, ja Claude neatbild.** Annas logā noņem visas trīs rīta atzīmes, atjauno **18–19, 19–20, 20–21** un saglabā. Pārlādē Līvas lapu un pārliecinies, ka atkal tiek **4 no 4**.
4. **11–13 min.** Atver **Manas idejas → Pievienot ideju**. Nosaukumā ievadi tikai atstarpes, izvēlies kategoriju un aizpildi pilsētu. Spied **Saglabāt ideju**. Parādi paziņojumu *Aizpildi lauku “Nosaukums”.* Funkcija `validation.field` noņem atstarpes, tāpēc nosaukums ir tukšs.
5. **13–15 min.** Paskaidro, kā mainījās atbilde. “Forma nosūta atzīmētās stundas. Python tās pārbauda un saglabā datubāzē. Gan lapa, gan Claude rīks izmanto vienu funkciju `schedule`, lai atrastu dalībnieces, kas tiek visas trīs stundas.”

## 10. Kāpēc lēmumu pieņem organizatore?

“Man svarīgākais secinājums ir tas, ka kopējais balsu skaits viens pats nenosaka veiksmīgu plānu. Organizatore redz arī izmaksas un to, kuras dalībnieces var piedalīties.”

“Pēc apstiprināšanas katra dalībniece var atvērt aizpildītu Google Calendar ierakstu un pati to saglabāt. Visas dienas pasākumam beigu datums ir nākamā diena, kuru kalendārs vairs neieskaita.”

Parādi `confirm` failā `database.py`. Serveris pārbauda organizatores tiesības un balsojuma pabeigšanu. Paroles pārbaudei lietotne izmanto Argon2 jaucējvērtību. Publiskajam MCP serverim ir tikai lasīšanas rīki, tāpēc demonstrācijai lietoju izdomātus datus. Pirms lietošanas īstā draugu grupā arī MCP piekļuvei vajadzētu pārbaudīt lietotāja tiesības.

## 11. Ko es plānoju attīstīt tālāk?

Pašlaik PlanMingle izmanto viena demonstrācijas grupa. Vispirms gribētu atdalīt vairākas grupas, lai katra redzētu tikai savus datus. Pirms īstu datu izmantošanas arī MCP rīkiem būtu jāpārbauda piekļuves tiesības.

Pēc tam pievienotu atgādinājumus tikai tiem cilvēkiem, kuri vēl nav atbildējuši. Šodien Google kalendāra saite atver aizpildītu ierakstu, un lietotājs pats nospiež Saglabāt. Nākotnē pēc lietotāja atļaujas šo soli varētu automatizēt.
