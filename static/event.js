// Kopēšanas pogas abos ekrānu izmēros izmanto to pašu adresi.
const mobileCopy = document.querySelector("[data-mobile-copy]");
const desktopCopy = document.querySelector("[data-copy]");
if (mobileCopy && desktopCopy) {
  mobileCopy.onclick = () => desktopCopy.click();
  new MutationObserver(() => {
    mobileCopy.textContent = desktopCopy.textContent;
  }).observe(desktopCopy, { childList: true });
}

// Garāku topu sākumā saīsinām līdz divām vietām, vienmēr rādot arī izvēlēto.
for (const button of document.querySelectorAll("[data-expand]")) {
  const group = button.closest(".ev-group");
  const title = button.textContent;
  function expand(open) {
    button.setAttribute("aria-expanded", String(open));
    button.textContent = open ? "Rādīt mazāk" : title;
    group.querySelectorAll("[data-result]").forEach((item, index) => {
      item.hidden = !open && index >= 2 && !item.querySelector(":checked");
    });
  }
  expand(false);
  button.onclick = () => expand(button.getAttribute("aria-expanded") !== "true");
  group.onchange = () => expand(button.getAttribute("aria-expanded") === "true");
}

// Telefonā pārslēdzam tās pašas formas sadaļas, nezaudējot izvēli.
const decision = document.querySelector("#confirm");
if (decision) {
  const selectedTime = () => decision.querySelector("[name=start_at]:checked");
  const submit = decision.querySelector("[type=submit]");
  function switchTab(key) {
    decision.dataset.view = key;
    for (const tab of decision.querySelectorAll("[data-tab]")) {
      tab.setAttribute("aria-pressed", String(tab.dataset.tab === key));
    }
  }
  for (const button of decision.querySelectorAll("[data-tab],[data-go]")) {
    button.onclick = () => {
      const key = button.dataset.tab || button.dataset.go;
      switchTab(key);
      if (button.dataset.go) {
        decision.querySelector('[data-tab="' + key + '"]').focus({ preventScroll:true });
        document.querySelector("#results").scrollIntoView();
      }
    };
  }

  // Priekšskatījuma summēšanai izmantojam centus. Gala summu pārrēķina serveris.
  const cents = price => Math.round(Number(price) * 100);
  const number = new Intl.NumberFormat("lv-LV", { maximumFractionDigits:2 });
  const euros = amount => number.format(amount / 100) + " €";
  function updateCosts() {
    const prices = [];
    for (const pick of decision.querySelectorAll("[data-pick]:checked")) {
      const row = decision.querySelector('[data-preview="' + pick.name + '"]');
      const photo = pick.closest(".ev-card").querySelector("img");
      const preview = row.querySelector("img");
      preview.dataset.fallback = photo.dataset.fallback;
      preview.onerror = () => {
        preview.onerror = null;
        preview.src = preview.dataset.fallback;
      };
      preview.src = photo.src;
      row.querySelector("h3").textContent = pick.dataset.title;
      row.querySelector("[data-author]").textContent = pick.dataset.author;
      const price = pick.dataset.price;
      row.querySelector("[data-cost]").textContent = price ? euros(cents(price)) : "Cena nav zināma";
      prices.push(price);
    }
    const total = prices.reduce((sum, price) => sum + cents(price), 0);
    const unknown = prices.includes("");
    const budget = decision.dataset.budget;
    const remaining = budget ? cents(budget) - total : null;
    const message = [];
    if (unknown) message.push("Daļa cenu nav zināma.");
    if (remaining < 0) message.push("Par " + euros(-remaining) + " virs budžeta (" + euros(cents(budget)) + ").");
    else if (budget && !unknown) message.push("Budžetā paliek " + euros(remaining));
    decision.querySelector("[data-total-label]").textContent = unknown ? "Zināmā summa personai" : "Kopā personai";
    decision.querySelector("[data-total]").textContent = euros(total);
    decision.querySelector("[data-difference]").textContent = message.join(" ");
    decision.querySelector(".ev-budget").classList.toggle("ev-warn", remaining < 0);
  }

  // Dalībnieču foto attēlo izvēlētā intervāla pieejamību tikai zināmiem laikiem.
  function updateTime() {
    const input = selectedTime();
    submit.disabled = !input;
    decision.querySelector('[data-go="preview"]').disabled = !input;
    decision.querySelector('[data-tab="preview"]').disabled = !input;
    if (!input) return;
    const card = input.closest(".ev-card");
    const names = [...card.querySelectorAll("img")].map(image => image.alt);
    const others = input.hasAttribute("data-other");
    const date = decision.querySelector(".ev-preview .ev-date");
    // ISO datumu bez laika interpretējam kā lokālu kalendāra dienu.
    const day = new Date(input.value.slice(0, 10) + "T12:00");
    date.textContent = day.getDate();
    const month = document.createElement("small");
    month.textContent = day.toLocaleDateString("lv-LV", {month:"short"});
    date.append(month);
    decision.querySelector("[data-date-title]").textContent = input.dataset.dateText;
    decision.querySelector("[data-time-text]").textContent = input.dataset.interval;
    const people = decision.querySelectorAll(".ev-people img");
    for (const image of people) {
      image.parentElement.classList.toggle("ev-away", !others && !names.includes(image.alt));
    }
    const fit = names.length === people.length ? "visām" : names.length + " no " + people.length;
    decision.querySelector("[data-fit]").textContent = others ? "Dalībnieces" :
      input.value.length === 10 ? "Šis datums der " + fit :
      "Plkst. " + input.dataset.interval.slice(0,5) + " der " + fit;
  }
  decision.addEventListener("change", () => { updateTime(); updateCosts(); });
  switchTab("time");
  updateTime();
  updateCosts();
}

// Pēc saīsināšanas aktīvais variants paliek redzams.
for (const toggle of document.querySelectorAll("[data-more-times]")) {
  const title = toggle.textContent;
  const list = toggle.nextElementSibling;
  function expandTimes(open) {
    toggle.setAttribute("aria-expanded", open);
    toggle.textContent = open ? "Rādīt mazāk" : title;
    [...list.children].forEach((row, i) => {
      row.hidden = !open && i >= 3 && !row.querySelector(":checked");
    });
  }
  toggle.onclick = () => expandTimes(toggle.getAttribute("aria-expanded") !== "true");
  expandTimes(false);
}
