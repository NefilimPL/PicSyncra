window.panelHelp = (() => {
  const button = document.getElementById("helpButton");
  const dialog = document.getElementById("helpDialog");
  const language = document.getElementById("helpLanguage");
  const search = document.getElementById("helpSearch");
  const results = document.getElementById("helpResults");
  const start = document.getElementById("helpStart");
  const back = document.getElementById("helpBack");
  const next = document.getElementById("helpNext");
  const skip = document.getElementById("helpSkip");
  const settings = () => state.settings?.web_display?.help;
  let step = -1;

  const translations = {
    pl: {
      title: "Pomoc", search: "Szukaj w pomocy", empty: "Brak wyników. Spróbuj innego hasła.",
      start: "Rozpocznij samouczek", back: "Wstecz", next: "Dalej", skip: "Pomiń", close: "Zamknij",
      example: "Przykład",
      product: ["Produkt", "Uzupełnij pola z gwiazdką. W podpowiedziach zatwierdź wybraną pozycję klawiszem Enter."],
      photos: ["Zdjęcia", "Przeciągnij zdjęcie do odpowiedniego slotu. Sprawdź podgląd i nazwę pliku."],
      similar: ["PODOBNE", "Kliknij PODOBNE, aby obejrzeć propozycję. Dopiero „Wczytaj z podobnego” dodaje zdjęcie do slotu."],
      optional: ["Zapis lokalny bez EAN", "Zostaw pole EAN puste."],
      required: ["Zapis lokalny", "W tej konfiguracji EAN jest wymagany."],
      hidden: ["Zapis lokalny bez EAN"],
      submit: "Po uzupełnieniu danych wybierz „Aktualizuj”. Wynik sprawdzisz w sekcji „Kolejka”.",
      pim: ["PIM", "Przed wysłaniem do Pimcore uzupełnij 13-cyfrowy EAN."],
      admin: ["Ustawienia", "Wybierz Ustawienia → Konfiguracja aplikacji → Sloty. Przy wybranym slocie rozwiń „Wskazówka i przykład”, wpisz tekst i zapisz ustawienia."],
    },
    uk: {
      title: "Довідка", search: "Пошук у довідці", empty: "Нічого не знайдено. Спробуйте інший запит.",
      start: "Почати навчання", back: "Назад", next: "Далі", skip: "Пропустити", close: "Закрити",
      example: "Приклад",
      product: ["Товар", "Заповніть поля із зірочкою. У підказках підтвердьте вибір клавішею Enter."],
      photos: ["Фотографії", "Перетягніть фото у відповідний слот. Перевірте зображення та назву файлу."],
      similar: ["PODOBNE", "Натисніть PODOBNE для перегляду. Щоб додати фото до слота, виберіть «Wczytaj z podobnego»."],
      optional: ["Локальне збереження без EAN", "Залиште поле EAN порожнім."],
      required: ["Локальне збереження", "За поточних налаштувань EAN обов’язковий."],
      hidden: ["Локальне збереження без EAN"],
      submit: "Заповніть дані й натисніть «Aktualizuj». Перевірте результат у розділі «Kolejka».",
      pim: ["PIM", "Перед надсиланням до Pimcore введіть 13-значний EAN."],
      admin: ["Налаштування", "Відкрийте Ustawienia → Konfiguracja aplikacji → Sloty. Розгорніть «Wskazówka i przykład», введіть текст і збережіть налаштування."],
    },
    en: {
      title: "Help", search: "Search help", empty: "No results. Try another search.",
      start: "Start tutorial", back: "Back", next: "Next", skip: "Skip", close: "Close",
      example: "Example",
      product: ["Product", "Fill in the starred fields. Press Enter to accept a highlighted suggestion."],
      photos: ["Photos", "Drag a photo into the matching slot. Check the preview and file name."],
      similar: ["PODOBNE", "Select PODOBNE to preview a suggestion. Choose “Wczytaj z podobnego” to add it to the slot."],
      optional: ["Save locally without EAN", "Leave EAN blank."],
      required: ["Save locally", "Your current settings require an EAN."],
      hidden: ["Save locally without EAN"],
      submit: "After entering the details, select “Aktualizuj”. Check the result in “Kolejka”.",
      pim: ["PIM", "Enter a 13-digit EAN before sending to Pimcore."],
      admin: ["Settings", "Open Ustawienia → Konfiguracja aplikacji → Sloty. Expand “Wskazówka i przykład” for a slot, enter the text and save the settings."],
    },
  };

  function topics(t) {
    const items = [t.product];
    if (state.slots.length) {
      items.push(t.photos);
      for (const slot of state.slots) {
        const info = settings()?.slots?.[slot.prefix];
        if (!info?.hint && !info?.example) continue;
        items.push([`${slot.prefix} – ${slot.label}`, info.hint, info.example && `${t.example} — ${info.example}`]);
      }
      const similar = state.settings?.similar_file_detection;
      if (similar?.enabled && state.slots.some(slot => similar.slot_prefixes?.includes(slot.prefix))) {
        items.push(t.similar);
      }
    }
    const ean = state.productFields.ean;
    const save = ean?.required ? t.required : ean?.enabled ? t.optional : t.hidden;
    items.push([...save, t.submit]);
    if (state.pimcoreRuntimeEnabled && ean?.enabled) items.push(t.pim);
    if (state.isAdmin) items.push(t.admin);
    return items;
  }

  function render() {
    const t = translations[language.value];
    const items = topics(t);
    const tour = step >= 0;
    step = Math.min(step, items.length - 1);
    dialog.lang = language.value;
    document.getElementById("helpTitle").textContent = t.title;
    search.placeholder = t.search;
    search.setAttribute("aria-label", t.search);
    search.hidden = start.hidden = tour;
    back.hidden = next.hidden = !tour;
    back.disabled = step <= 0;
    start.textContent = t.start;
    back.textContent = t.back;
    next.textContent = step === items.length - 1 ? t.close : t.next;
    skip.textContent = tour ? t.skip : t.close;
    const words = search.value.toLowerCase().trim().split(/\s+/);
    results.replaceChildren();
    items.forEach((item, index) => {
      const text = item.join(" ").toLowerCase();
      if (tour ? index !== step : !words.every(word => text.includes(word))) return;
      const section = document.createElement("section");
      const heading = document.createElement("h3");
      heading.textContent = (tour ? `${step + 1}/${items.length} · ` : "") + item[0];
      section.append(heading);
      for (const line of item.slice(1).filter(Boolean)) {
        const paragraph = document.createElement("p");
        paragraph.textContent = line;
        section.append(paragraph);
      }
      results.append(section);
    });
    if (!results.childElementCount) results.textContent = t.empty;
    results.scrollTop = 0;
  }

  function open(query = "") {
    step = -1;
    search.value = query;
    render();
    dialog.showModal();
  }

  button.onclick = () => open();
  search.oninput = render;
  language.onchange = () => { search.value = ""; render(); };
  start.onclick = () => { step = 0; render(); next.focus(); };
  back.onclick = () => { step--; render(); };
  next.onclick = () => {
    if (step === topics(translations[language.value]).length - 1) dialog.close();
    else { step++; render(); }
  };
  skip.onclick = () => dialog.close();

  return {
    refresh() {
      button.hidden = settings()?.enabled === false;
      if (button.hidden) dialog.close();
      else if (dialog.open) render();
    },
    addSlotHint(meta, slot) {
      const info = settings()?.slots?.[slot.prefix];
      if (button.hidden || (!info?.hint && !info?.example)) return;
      const hint = document.createElement("button");
      hint.type = "button";
      hint.className = "slot-help secondary-button";
      hint.textContent = info.hint || info.example;
      hint.title = [info.hint, info.example].filter(Boolean).join(" · ");
      hint.onclick = () => open(`${slot.prefix} – ${slot.label}`);
      meta.append(hint);
    },
  };
})();
