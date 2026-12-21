// Ja ārējo attēlu nevar ielādēt, parādām lokālo kategorijas ilustrāciju.
for (const image of document.querySelectorAll("img[data-kind]")) {
  const fallback = () => {
    image.onerror = null;
    image.src = "/static/" + image.dataset.kind + ".svg";
  };
  image.onerror = fallback;
  if (image.complete && !image.naturalWidth) fallback();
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

// Priekšskatījumā skaitām centus. Gala summu patstāvīgi aprēķina serveris.
const plan = document.querySelector("#confirm");
if (plan) {
  const euros = new Intl.NumberFormat("lv-LV", { style: "currency", currency: "EUR" });
  const cents = price => Math.round(Number(price) * 100);
  const output = plan.querySelector("output");
  function showCost() {
    const picks = [...plan.querySelectorAll("[data-pick]")];
    const prices = picks.filter(pick => pick.value).map(pick => pick.selectedOptions[0].dataset.price);
    const total = prices.reduce((sum, price) => sum + cents(price), 0);
    const excess = plan.dataset.budget ? total - cents(plan.dataset.budget) : 0;
    let message = "Izvēlēto ideju summa personai — " + euros.format(total / 100);
    if (prices.includes("")) message += ". Daļa cenu nav zināma.";
    if (excess > 0) message += " Budžets pārsniegts par " + euros.format(excess / 100) + ".";
    output.textContent = prices.length ? message : "";
    output.classList.toggle("error", excess > 0);
  }
  plan.addEventListener("change", showCost);
  showCost();
}
