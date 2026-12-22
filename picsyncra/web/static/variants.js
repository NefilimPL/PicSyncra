// Shared classic script. Remote presence comes only from already loaded products.
function updateVariantsButton() {
  const button = document.querySelector("#variantsButton");
  if (button) button.hidden = !state.settings?.photo_checks?.variants;
}

function rememberVariantSources(entry, source, photos, presence = {}) {
  if (!entry.product_id || !entry.ean || entry.ean === "BRAK-EAN") return;
  state.variantSources ??= new Map();
  const cached = state.variantSources.get(entry.product_id);
  const known = cached?.ean === entry.ean ? cached : {};
  for (const key of ["ftp", "sql"]) {
    if (source !== key && source !== "all") continue;
    // Empty responses can also mean a disabled or unavailable integration.
    known[key] = photos.some(photo => photo[key]) ? true : presence[key] ?? null;
  }
  state.variantSources.set(entry.product_id, {...known, ean: entry.ean});
}

function openVariant(entry) {
  if (hasPendingUserChanges() && !window.confirm("Wczytać wariant i zastąpić niezapisane zmiany?")) return;
  resetCurrentDraft();
  fillForm(entry, {loadPhotos: true});
  closeModals();
}

async function showVariants() {
  const {name, type_name, model} = formPayload();
  if (!name.trim() || !model.trim()) {
    formStatus.textContent = "Wpisz nazwę i model produktu.";
    return;
  }
  const params = new URLSearchParams({name, type_name, model});
  const request = state.variantRequest = Symbol();
  const {variants} = await requestJson(`/api/entries/variants?${params}`);
  const current = formPayload();
  if (request !== state.variantRequest || current.name !== name ||
      current.type_name !== type_name || current.model !== model) return;
  entryMatches.replaceChildren();
  if (!variants.length) entryMatches.textContent = "Brak wariantów.";
  for (const entry of variants) {
    const row = document.createElement("article");
    row.className = "entry-match";
    const text = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = [entry.color1, entry.color2, entry.color3, entry.extra].filter(Boolean).join(" / ") || entry.name;
    const details = document.createElement("span");
    details.textContent = `${entry.product_id} · ${entry.ean || "BRAK-EAN"} · Zdjęcia lokalne ${entry.photo_count ?? "?"}`;
    const status = document.createElement("span");
    const known = state.variantSources?.get(entry.product_id);
    status.textContent = ["local", "ftp", "sql"].map(key => {
      const value = entry[key] ?? (known?.ean === entry.ean ? known?.[key] : null);
      return `${key.toUpperCase()} ${value == null ? "?" : value ? "tak" : "brak"}`;
    }).join(" · ");
    text.append(title, details, status);
    if (entry.thumb_url) {
      const image = document.createElement("img");
      image.width = image.height = 64;
      image.style.objectFit = "contain";
      image.loading = "lazy";
      image.alt = "";
      image.src = entry.thumb_url;
      text.prepend(image);
    }
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = "Wczytaj";
    button.addEventListener("click", () => openVariant(entry));
    row.append(text, button);
    entryMatches.append(row);
  }
  document.querySelector("#entryModal").classList.add("active");
}
