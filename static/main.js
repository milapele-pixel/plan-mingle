// Ja attēls nav pieejams, izmantojam vietējo kategorijas foto.
for (const image of document.querySelectorAll("img[data-fallback], img[data-kind]")) {
  const fallback = () => {
    const source = image.dataset.fallback || "/static/photos/art.jpg";
    if (image.getAttribute("src") !== source) image.src = source;
  };
  image.onerror = fallback;
  if (image.complete && !image.naturalWidth) fallback();
}

// Uzaicinājuma kods no saites fragmenta serverim nonāk tikai reģistrācijas formā.
const joinForm = document.querySelector("#join");
if (joinForm) {
  const token = joinForm.elements.namedItem("token");
  if (location.hash) token.value = location.hash.slice(1);
  joinForm.hidden = !token.value;
  document.querySelector("#missing-invite").hidden = !!token.value;
}

const inviteLink = document.querySelector("#invite-link");
if (inviteLink) {
  inviteLink.value = location.origin + "/join#" + inviteLink.dataset.invite;
  document.querySelector("#local-invite").hidden = !["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
  document.querySelector("#copy-invite").onclick = async () => {
    const result = document.querySelector("#copy-result");
    try {
      await navigator.clipboard.writeText(inviteLink.value);
      result.textContent = "Saite nokopēta.";
    } catch {
      // Ja pārlūks neļauj automātisku kopēšanu, saiti var nokopēt manuāli.
      inviteLink.focus();
      inviteLink.select();
      result.textContent = "Nokopē iezīmēto saiti manuāli.";
    }
    result.hidden = false;
  };
}

// Pirms dzēšanas dodam iespēju pārdomāt.
for (const form of document.querySelectorAll("[data-delete]")) {
  form.addEventListener("submit", event => {
    if (!confirm("Dzēst šo ideju? Iepriekšējo pasākumu dati saglabāsies.")) {
      event.preventDefault();
    }
  });
}

// Saitē izmantojam tikai pasākuma ceļu, izlaižot balsošanas parametrus.
const copy = document.querySelector("[data-copy]");
if (copy) {
  copy.addEventListener("click", async () => {
    const link = location.origin + copy.dataset.copy;
    try {
      await navigator.clipboard.writeText(link);
      copy.textContent = "Saite nokopēta";
    } catch {
      prompt("Nokopē pasākuma saiti", link);
    }
  });
}

// Aizpildām mēnesi ar neaktīviem datumiem ārpus pasākuma intervāla.
for (const grid of document.querySelectorAll("[data-month]")) {
  const first = Number(grid.dataset.start);
  // Atkāpjamies no pirmā pieejamā datuma līdz mēneša pirmajam datumam.
  const start = (Number(grid.dataset.first) + 7 - (first - 1) % 7) % 7;
  const last = first + grid.childElementCount - 1;
  const end = new Date(grid.dataset.month + "-01T12:00");
  end.setMonth(end.getMonth() + 1, 0);
  function muted(n) {
    const cell = document.createElement("span");
    cell.textContent = n;
    cell.setAttribute("aria-hidden", "true");
    return cell;
  }
  for (let n = first - 1; n >= 1; n--) grid.prepend(muted(n));
  for (let n = last + 1; n <= end.getDate(); n++) grid.append(muted(n));
  grid.firstElementChild.style.gridColumnStart = start + 1;
}

// Pārslēdzot dienu, pārējo dienu ievades saglabājas formā.
function showDate(group, date) {
  for (const day of group.querySelectorAll("[data-date]")) {
    day.hidden = day.dataset.date !== date;
  }
}
const heatDays = [...document.querySelectorAll("[data-heat-date]:enabled")];
for (const button of heatDays) {
  button.onclick = () => {
    showDate(button.closest("[data-days]"), button.dataset.heatDate);
    for (const other of heatDays) other.setAttribute("aria-pressed", other === button);
  };
}
heatDays[0]?.click();

const availability = document.querySelector("form[data-days]");
if (availability) setupAvailability(availability);

function setupAvailability(form) {
  const allDay = form.hasAttribute("data-all-day");
  if (allDay) form.querySelector("[data-date-inputs]").hidden = true;
  const days = [...form.querySelectorAll("[data-availability-date]")];
  const modes = [...form.querySelectorAll("[data-mode]")];
  const scope = form.querySelector("[data-scope]");
  const message = form.querySelector("[data-applied]");
  const states = {
    all: ["✓", "Tieku visu dienu"], hours: ["◷", "Tieku noteiktās stundās"],
    none: ["×", "Netieku"], empty: ["○", "Vēl neesmu atzīmējusi"]
  };
  let current = days[0];
  const slots = new Map();
  for (const button of days) {
    const date = button.dataset.availabilityDate;
    slots.set(button, [...form.querySelectorAll('input[name=slots][value^="' + date + '"]')]);
    button.dataset.state = form.hasAttribute("data-submitted") ? "none" : "empty";
    button.onclick = () => {
      current = button;
      if (scope) scope.value = "day";
      // Daļēji aizpildītu dienu atveram, nezaudējot atzīmētās stundas.
      const state = button.dataset.state;
      if (state !== "hours") fill(button, state === "all" ? "none" : "all");
      refresh();
    };
  }
  function fill(button, state) {
    for (const input of slots.get(button)) input.checked = state === "all";
    button.dataset.state = state;
  }
  function refresh(editHours = false) {
    let count = 0;
    for (const button of days) {
      const inputs = slots.get(button);
      const n = inputs.filter(input => input.checked).length;
      const state = n === inputs.length ? "all" : n ? "hours" :
        button.dataset.state === "empty" ? "empty" : "none";
      button.dataset.state = state;
      button.querySelector("small").textContent = states[state][0];
      button.setAttribute("aria-label", button.dataset.label + " · " + states[state][1]);
      button.setAttribute("aria-pressed", n === inputs.length ? "true" : n ? "mixed" : "false");
      button.classList.toggle("ev-current", !allDay && button === current);
      if (n) count++;
    }
    form.querySelector("[data-count]").textContent = count ? "Datumi: " + count : "Netieku";
    if (allDay) return;
    message.textContent = "";
    showDate(form, current.dataset.availabilityDate);
    form.querySelector("[data-detail-date]").textContent = current.dataset.label;
    const mode = editHours ? "hours" : current.dataset.state;
    form.querySelector("[data-hour-panel]").hidden = mode !== "hours";
    for (const button of modes) button.setAttribute("aria-pressed", button.dataset.mode === mode);
  }
  for (const button of form.querySelectorAll("[data-quick]")) {
    button.onclick = () => {
      const action = button.dataset.quick;
      for (const day of days) {
        const free = action === "all" || (action === "weekend" && day.dataset.weekend === "1");
        fill(day, free ? "all" : action === "clear" ? "empty" : "none");
      }
      refresh();
    };
  }
  for (const button of modes) {
    button.onclick = () => {
      const mode = button.dataset.mode;
      if (mode !== "hours") fill(current, mode);
      else if (current.dataset.state === "all") fill(current, "empty");
      refresh(mode === "hours");
    };
  }
  if (scope) {
    form.querySelector("[data-apply-hours]").onclick = () => {
      const source = slots.get(current);
      let count = 0;
      for (const day of days) {
        const weekend = day.dataset.weekend === "1";
        if (scope.value === "day" && day !== current || scope.value === "work" && weekend ||
            scope.value === "weekend" && !weekend) continue;
        slots.get(day).forEach((input, i) => { input.checked = source[i].checked; });
        day.dataset.state = current.dataset.state;
        count++;
      }
      refresh();
      message.textContent = count ? "Izvēle piemērota. Datumu skaits: " + count : "Šādu datumu intervālā nav.";
    };
  }
  form.addEventListener("change", event => {
    if (event.target.name === "slots") refresh(true);
  });
  form.addEventListener("slot-change", () => refresh(true));
  refresh();
}

// Pirmā šūna nosaka, vai velkot atzīmējam vai noņemam stundas.
for (const grid of document.querySelectorAll("[data-grid]")) {
  let drag = null;
  grid.addEventListener("pointerdown", event => {
    const input = event.target.closest(".slot")?.querySelector("input");
    if (!input || !event.isPrimary || event.button !== 0) return;
    drag = { input, checked: !input.checked, moved: false };
    grid.setPointerCapture(event.pointerId);
  });

  // Kamēr rādītājs ir notverts, meklējam faktisko šūnu zem pirksta.
  grid.addEventListener("pointermove", event => {
    if (!drag || !event.isPrimary) return;
    const target = document.elementFromPoint(event.clientX, event.clientY);
    const input = target?.closest(".slot")?.querySelector("input");
    if (!input || !grid.contains(input) || input === drag.input) return;
    drag.moved = true;
    drag.input.checked = drag.checked;
    input.checked = drag.checked;
    availability.dispatchEvent(new Event("slot-change"));
  });

  // Viens pieskāriens maina vienu šūnu. Tastatūru apstrādā pārlūks.
  grid.addEventListener("pointerup", event => {
    if (!drag || !event.isPrimary) return;
    if (!drag.moved) drag.input.checked = drag.checked;
    drag = null;
    availability.dispatchEvent(new Event("slot-change"));
  });
  grid.addEventListener("pointercancel", () => { drag = null; });
  grid.addEventListener("click", event => {
    if (event.detail > 0) event.preventDefault();
  });
}

// Priekšskatījumā pieņemam tikai HTTP un HTTPS adreses.
function webAddress(text) {
  try {
    const url = new URL(text);
    if (["http:", "https:"].includes(url.protocol)) return url.href;
  } catch {
    return "";
  }
  return "";
}

// Kartītē priekšskatām formas laukus pirms idejas saglabāšanas.
const editor = document.querySelector("#idea-form");
if (editor) {
  const fields = editor.elements;
  const preview = document.querySelector(".preview");
  const showPhoto = setupPhoto(editor, preview);
  function refreshIdea() {
    const category = fields.category.value;
    const title = fields.title.value.trim();
    const price = fields.price.value;
    const cost = price === "" ? "Cena nav zināma" : Number(price).toLocaleString("lv") + " € personai";
    preview.querySelector("h2").textContent = title || "Idejas nosaukums";
    preview.querySelector("p span").textContent = (fields.city.value || "Pilsēta") + " · " + cost;
    preview.querySelector("[data-note]").textContent = fields.note.value;
    for (const tag of preview.querySelectorAll("[data-type]")) tag.hidden = tag.dataset.type !== category;
    const link = preview.querySelector("a");
    const address = webAddress(fields.url.value);
    link.hidden = !address;
    if (address) link.href = address;
    else link.removeAttribute("href");

    showPhoto(title, category);
  }
  editor.addEventListener("input", event => {
    if (event.target.type !== "file" && event.target.type !== "checkbox") refreshIdea();
  });
  editor.addEventListener("change", refreshIdea);
  refreshIdea();
}

// Saīsinām tikai parādīto datumu. Formā saglabājam ISO vērtību.
function displayRange(start, end) {
  if (!start) return "Izvēlies datumus";
  const shortDate = iso => iso.slice(2).split("-").reverse().join(".");
  if (!end || start === end) return shortDate(start);
  return shortDate(start) + "-" + shortDate(end);
}

// Mēneša kalendārs. Pirmā izvēle ir sākums, otrā izvēle ir beigas.
function setupCalendar(form) {
  const dialog = document.querySelector("#calendar");
  const opener = form.querySelector("[data-open]");
  const dateButton = opener.querySelector("button");
  const start = form.elements.start_date;
  const end = form.elements.end_date;
  const apply = dialog.querySelector("[data-apply]");
  const dates = dialog.querySelector(".dates");
  const summary = dialog.querySelector("[data-selection]");
  const previous = dialog.querySelector("[data-prev]");
  const serverDate = start.min;
  // Zviedru datuma formāts dod YYYY-MM-DD. Dienu nosaka Rīgas laiks.
  const riga = new Intl.DateTimeFormat("sv-SE", { timeZone:"Europe/Riga" });
  let first, last, month, today;
  function refreshDate() {
    const localDate = riga.format(new Date());
    const current = localDate < serverDate ? serverDate : localDate;
    if (today === current) return;
    today = start.min = end.min = current;
    if (start.value < today || end.value < start.value) {
      dateButton.textContent = "Izvēlies datumus";
    }
    if (!dialog.open) return;
    if (first < today) first = last = "";
    if (month.toISOString().slice(0,7) < today.slice(0,7)) month = new Date(today.slice(0,7) + "-01");
    draw();
  }
  // Atjaunojam robežu pusnaktī un pēc atgriešanās no citas cilnes.
  function tick() {
    refreshDate();
    setTimeout(tick, 60000 - Date.now() % 60000);
  }
  tick();
  document.addEventListener("visibilitychange", refreshDate);
  window.addEventListener("pageshow", refreshDate);
  form.querySelector("[data-dates]").hidden = true;
  // Slēpto lauku kļūdas labojam kalendārā, nevis neredzamā pārlūka ievadē.
  start.readOnly = end.readOnly = true;
  opener.hidden = false;
  if (start.value >= today && start.value <= end.value) dateButton.textContent = displayRange(start.value, end.value);

  function draw() {
    dialog.querySelector(".month strong").textContent = month.toLocaleDateString("lv-LV", {
      year:"numeric", month:"long", timeZone:"UTC"
    });
    previous.disabled = month.toISOString().slice(0,7) <= today.slice(0,7);
    dates.replaceChildren();
    const day = new Date(month);
    // Pirmdiena ir pirmā nedēļas diena.
    for (let i = 0; i < (month.getUTCDay()+6)%7; i++) dates.append(document.createElement("span"));
    while (day.getUTCMonth() === month.getUTCMonth()) {
      const key = day.toISOString().slice(0,10);
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = day.getUTCDate();
      button.dataset.key = key;
      button.setAttribute("aria-label", key);
      button.setAttribute("aria-pressed", String(key === first || key === last));
      if (key > first && key < last) button.classList.add("inside");
      button.disabled = key < today;
      if (key === today) button.setAttribute("aria-current", "date");
      dates.append(button);
      day.setUTCDate(day.getUTCDate()+1);
    }
    const length = last ? (Date.parse(last)-Date.parse(first))/86400000 + 1 : 1;
    apply.disabled = !first || length > 31;
    summary.textContent = first ? displayRange(first, last) : "Izvēlies līdz 31 dienai";
    const count = document.createElement("span");
    count.textContent = length > 31 ? "Ne vairāk kā 31 diena" : first ? length + (length === 1 ? " diena" : " dienas") : "";
    summary.append(count);
  }

  dates.addEventListener("click", event => {
    const key = event.target.dataset.key;
    refreshDate();
    if (!key || key < today) return;
    if (!first || last || key < first) {
      first = key;
      last = "";
    } else last = key;
    draw();
    dates.querySelector('[data-key="' + key + '"]').focus({ preventScroll:true });
  });

  // Kamēr datumi nav apstiprināti, iepriekšējās formas vērtības paliek spēkā.
  dateButton.onclick = () => {
    refreshDate();
    first = start.value >= today ? start.value : "";
    last = first && end.value >= first ? end.value : "";
    month = new Date(first || today);
    month.setUTCDate(1);
    draw();
    dialog.showModal();
  };
  previous.onclick = () => { month.setUTCMonth(month.getUTCMonth()-1); draw(); };
  dialog.querySelector("[data-forward]").onclick = () => { month.setUTCMonth(month.getUTCMonth()+1); draw(); };
  dialog.querySelector("[data-close]").onclick = () => dialog.close();
  apply.onclick = () => {
    refreshDate();
    if (apply.disabled) return;
    start.value = first;
    end.value = last || first;
    dateButton.textContent = displayRange(start.value, end.value);
    dialog.close();
  };
  return () => {
    refreshDate();
    return start.value >= today && end.value >= start.value &&
      Date.parse(end.value) - Date.parse(start.value) <= 30 * 86400000;
  };
}

// Kopīga pasākuma forma datoram un telefonam.
const planner = document.querySelector("#plan");
if (planner) {
  const small = matchMedia("(max-width:800px)");
  const fields = planner.elements;
  const stages = planner.querySelectorAll("[data-stage]");
  const next = planner.querySelector("[data-next]");
  const submit = planner.querySelector("[data-submit]");
  const back = document.querySelector(".topbar .back");
  const cancel = planner.querySelector("[data-cancel]");
  const members = [...planner.querySelectorAll("[name=participant_ids]")];
  const chosen = () => members.filter(input => input.checked);
  const validDates = setupCalendar(planner);

  // Atspējojot lauku, saglabājam iepriekš izvēlēto stundu skaitu.
  function syncDuration() {
    fields.duration.disabled = fields.all_day.checked;
  }
  fields.all_day.addEventListener("change", syncDuration);
  syncDuration();

  // Priekšskatījumā ieliekam tikai tekstu un attēlus, neveidojam jaunas ievades.
  function previewPlan() {
    const summary = stages[2];
    summary.querySelector("[data-title]").textContent = fields.title.value;
    summary.querySelector("[data-city]").textContent = fields.city.value;
    summary.querySelector("[data-category]").textContent = planner.querySelector(".kinds input:checked+span").textContent;
    summary.querySelector("[data-range]").textContent = displayRange(fields.start_date.value, fields.end_date.value);
    summary.querySelector("[data-duration]").textContent = fields.all_day.checked ? "Visa diena" : fields.duration.selectedOptions[0].textContent;
    summary.querySelector("[data-budget-text]").textContent = fields.budget.value ? fields.budget.value + " €" : "Nav norādīts";
    const guests = summary.querySelector("[data-guests]");
    guests.replaceChildren();
    for (const input of chosen()) {
      const person = document.createElement("div");
      person.append(input.nextElementSibling.cloneNode(), input.nextElementSibling.nextElementSibling.cloneNode(true));
      guests.append(person);
    }
  }

  // Telefonā vienlaikus redzams viens solis, datorā abus ievades soļus apvienojam.
  function step(number, scroll = true) {
    planner.dataset.step = number;
    stages.forEach((stage, i) => {
      stage.hidden = small.matches ? i + 1 !== number : (number === 3) !== (i === 2);
    });
    planner.querySelector(".steps span").textContent = number + ". solis no 3";
    planner.querySelector("progress").value = number;
    next.hidden = number === 3;
    submit.hidden = number !== 3;
    cancel.textContent = number === 3 ? "Labot" : "Atcelt";
    if (number === 3) previewPlan();
    if (scroll) window.scrollTo(0, 0);
  }
  function count() {
    planner.querySelector("[data-counter]").textContent = chosen().length + " no " + members.length;
  }
  count();
  planner.addEventListener("change", count);
  small.addEventListener("change", () => step(Number(planner.dataset.step), false));

  // Pārbaudes pārlūkā palīdz pamanīt tukšos laukus. Serveris pārbauda visu atkārtoti.
  next.onclick = () => {
    for (const stage of stages) {
      if (stage.hidden) continue;
      for (const field of stage.querySelectorAll("input,textarea,select")) {
        if (!field.reportValidity()) return;
      }
    }
    if (small.matches && planner.dataset.step === "1") return step(2);
    if (!validDates()) {
      planner.querySelector("[data-open] button").click();
      return;
    }
    step(3);
  };
  planner.onsubmit = event => {
    if (planner.dataset.step !== "3") {
      event.preventDefault();
      next.click();
    } else if (!validDates()) {
      event.preventDefault();
      step(2);
      planner.querySelector("[data-open] button").click();
    }
  };
  planner.querySelector("[data-edit]").onclick = () => step(2);
  for (const control of [back,cancel]) {
    control.onclick = event => {
      const current = Number(planner.dataset.step);
      if (current === 3 || (small.matches && current === 2)) {
        event.preventDefault();
        step(small.matches ? current - 1 : 1);
      }
    };
  }
  step(1, false);
}

// Lokālo failu nosūtām serverim tikai kopā ar idejas formu.
function setupPhoto(form, preview) {
  const input = form.elements.image;
  const remove = form.elements.remove_image;
  const cancel = form.querySelector("[data-cancel-photo]");
  const status = form.querySelector("#photo-status");
  const thumb = form.querySelector("[data-thumb]");
  const saved = remove ? thumb.getAttribute("src") : "";
  let local = "";
  let failed = "";

  input.addEventListener("change", () => {
    if (local) URL.revokeObjectURL(local);
    local = failed = "";
    const file = input.files[0];
    const tooBig = file && file.size > 10 * 1024 * 1024;
    const message = tooBig ? "Attēls pārsniedz 10 MiB. Izvēlies mazāku failu." : "";
    input.setCustomValidity(message);
    status.classList.toggle("error", !!message);
    status.textContent = message || file?.name || "";
    cancel.hidden = !file;
    if (remove) {
      if (file) remove.checked = false;
      remove.closest("label").hidden = !!file;
    }
    if (file && !tooBig) local = URL.createObjectURL(file);
  });
  cancel.onclick = () => {
    input.value = "";
    input.dispatchEvent(new Event("change", { bubbles:true }));
    input.focus();
  };

  return (title, category) => {
    // Noklusējuma foto atbilst kartītes izvēlei veidnē.
    let photo = category === "food" ? "pasta" : "art";
    if (/keramik/i.test(title)) photo = "clay";
    else if (/glezn/i.test(title)) photo = "paint";
    else if (/pica/i.test(title)) photo = "pizza";
    const fallback = "/static/photos/" + photo + ".jpg";
    const source = local || (remove?.checked ? "" : saved);
    for (const image of [thumb, preview.querySelector("img")]) {
      const url = source && source !== failed ? source : fallback;
      image.onerror = () => {
        image.onerror = null;
        if (url === fallback) return;
        failed = url;
        // HEIC failu var apstrādāt serveris, arī ja pārlūkā tas neatveras.
        if (local && url === local) {
          status.textContent = input.files[0].name + " · Priekšskatījums nav pieejams. Failu pārbaudīs saglabājot.";
        }
        image.src = fallback;
      };
      if (image.getAttribute("src") !== url) image.src = url;
    }
  };
}
