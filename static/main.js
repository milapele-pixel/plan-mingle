// Ja attēls nav pieejams, izmantojam vietējo kategorijas foto.
for (const image of document.querySelectorAll("img[data-fallback], img[data-kind]")) {
  const fallback = () => {
    const source = image.dataset.fallback || "/static/photos/art.jpg";
    if (image.getAttribute("src") !== source) image.src = source;
  };
  image.onerror = fallback;
  if (image.complete && !image.naturalWidth) fallback();
}

// Izvēloties profilu, pārejam uz PIN ievadi.
const login = document.querySelector("#login");
if (login) {
  login.classList.add("js-login");
  const pin = login.elements.pin;
  const profiles = login.querySelectorAll("[name=user_id]");
  const dots = login.querySelectorAll(".dots i");
  let sending = false;
  function chooseProfile(input) {
    login.querySelector("#selected").replaceChildren(input.nextElementSibling.cloneNode());
    login.querySelector("#unlock h2 span").textContent = input.parentElement.textContent.trim();
    login.classList.add("pin-mode");
    pin.focus({ preventScroll:true });
  }
  for (const profile of profiles) {
    profile.addEventListener("change", () => chooseProfile(profile));
    if (profile.checked) chooseProfile(profile);
  }

  // Atļaujam arī tastatūru un ielīmēšanu. Kad ir visi cipari, pārbaudām PIN serverī.
  function showPin() {
    pin.value = pin.value.replace(/\D/g, "").slice(0, 6);
    dots.forEach((dot, i) => dot.classList.toggle("filled", i < pin.value.length));
    if (pin.value.length === 6 && !sending) login.requestSubmit();
  }
  pin.addEventListener("input", showPin);
  login.addEventListener("submit", event => {
    if (sending || pin.value.length !== 6) event.preventDefault();
    else sending = true;
  });
  for (const button of login.querySelectorAll("[data-digit]")) {
    button.addEventListener("click", () => {
      pin.value += button.dataset.digit;
      showPin();
    });
  }
  function erase() {
    pin.value = pin.value.slice(0, -1);
    showPin();
  }
  login.querySelector("[data-erase]").addEventListener("click", erase);
  document.addEventListener("keydown", event => {
    if (!login.classList.contains("pin-mode") || event.target === pin) return;
    if (/^[0-9]$/.test(event.key)) {
      pin.value += event.key;
      showPin();
    } else if (event.key === "Backspace") erase();
  });

  // Mainot profilu, iztīrām iepriekšējo ievadi.
  for (const reset of login.querySelectorAll("[data-reset]")) {
    reset.addEventListener("click", () => {
      pin.value = "";
      showPin();
      for (const profile of profiles) profile.checked = false;
      login.classList.remove("pin-mode");
      profiles[0]?.focus({ preventScroll:true });
    });
  }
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

// Slēpjam citu dienu laukus, bet atstājam to vērtības nosūtāmajā formā.
for (const group of document.querySelectorAll("[data-days]")) {
  const picker = group.querySelector("[data-day]");
  function showDay() {
    for (const day of group.querySelectorAll("[data-date]")) {
      day.hidden = day.dataset.date !== picker.value;
    }
  }
  picker.addEventListener("change", showDay);
  showDay();
}

// Saskaitām arī stundas pašlaik neredzamajās dienās.
const availability = document.querySelector("form[data-days]");
function countSlots() {
  const count = availability.querySelectorAll("input[name=slots]:checked").length;
  availability.querySelector("[data-count]").textContent =
    count ? "Izvēlēts " + count + " h" : "Netieku";
}
if (availability) {
  availability.addEventListener("change", countSlots);
  countSlots();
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
    countSlots();
  });

  // Viens pieskāriens maina vienu šūnu. Tastatūru apstrādā pārlūks.
  grid.addEventListener("pointerup", event => {
    if (!drag || !event.isPrimary) return;
    if (!drag.moved) drag.input.checked = drag.checked;
    drag = null;
    countSlots();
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

// Priekšskatījuma attēlu ielādējam pēc nelielas pauzes rakstīšanā.
const editor = document.querySelector("#idea-form");
if (editor) {
  const fields = editor.elements;
  const preview = document.querySelector(".preview");
  const pictures = [editor.querySelector("[data-thumb]"), preview.querySelector("img")];
  let timer;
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

    // Arī pirms saglabāšanas parādām lokālo attēlu, ja saite neder.
    let photo = category === "food" ? "pasta" : "art";
    if (/keramik/i.test(title)) photo = "clay";
    else if (/glezn/i.test(title)) photo = "paint";
    else if (/pica/i.test(title)) photo = "pizza";
    const fallback = "/static/photos/" + photo + ".jpg";
    const source = webAddress(fields.image_url.value) || fallback;
    clearTimeout(timer);
    timer = setTimeout(() => {
      for (const image of pictures) {
        image.onerror = () => { image.onerror = null; image.src = fallback; };
        if (image.getAttribute("src") !== source) image.src = source;
      }
    }, 200);
  }
  editor.addEventListener("input", refreshIdea);
  refreshIdea();
}

// Datumu vērtības veidojam kalendāra dienās, izvairoties no laika joslu nobīdēm.
function displayRange(start, end) {
  if (!start) return "Izvēlies datumus";
  const format = new Intl.DateTimeFormat("lv-LV", { day:"numeric", month:"long", year:"numeric", timeZone:"UTC" });
  return format.formatRange(new Date(start), new Date(end || start));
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
  let first, last, month;
  form.querySelector("[data-dates]").hidden = true;
  start.required = end.required = false;
  opener.hidden = false;
  if (start.value && start.value <= end.value) dateButton.textContent = displayRange(start.value, end.value);

  function draw() {
    dialog.querySelector(".month strong").textContent = month.toLocaleDateString("lv-LV", {
      year:"numeric", month:"long", timeZone:"UTC"
    });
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
      if (key === new Date().toISOString().slice(0,10)) button.setAttribute("aria-current", "date");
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
    if (!key) return;
    if (!first || last || key < first) {
      first = key;
      last = "";
    } else last = key;
    draw();
    dates.querySelector('[data-key="' + key + '"]').focus({ preventScroll:true });
  });

  // Kamēr datumi nav apstiprināti, iepriekšējās formas vērtības paliek spēkā.
  dateButton.onclick = () => {
    first = start.value;
    last = end.value >= first ? end.value : "";
    month = first ? new Date(first) : new Date();
    month.setUTCDate(1);
    draw();
    dialog.showModal();
  };
  dialog.querySelector("[data-prev]").onclick = () => { month.setUTCMonth(month.getUTCMonth()-1); draw(); };
  dialog.querySelector("[data-forward]").onclick = () => { month.setUTCMonth(month.getUTCMonth()+1); draw(); };
  dialog.querySelector("[data-close]").onclick = () => dialog.close();
  apply.onclick = () => {
    start.value = first;
    end.value = last || first;
    dateButton.textContent = displayRange(start.value, end.value);
    dialog.close();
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
  setupCalendar(planner);

  // Priekšskatījumā ieliekam tikai tekstu un attēlus, neveidojam jaunas ievades.
  function previewPlan() {
    const summary = stages[2];
    summary.querySelector("[data-title]").textContent = fields.title.value;
    summary.querySelector("[data-city]").textContent = fields.city.value;
    summary.querySelector("[data-category]").textContent = planner.querySelector(".kinds input:checked+span").textContent;
    summary.querySelector("[data-range]").textContent = displayRange(fields.start_date.value, fields.end_date.value);
    summary.querySelector("[data-duration]").textContent = fields.duration.selectedOptions[0].textContent;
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
    if (!fields.start_date.value || !fields.end_date.value || fields.start_date.value > fields.end_date.value) {
      planner.querySelector("[data-open] button").click();
      return;
    }
    step(3);
  };
  planner.onsubmit = event => {
    if (planner.dataset.step !== "3") {
      event.preventDefault();
      next.click();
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
