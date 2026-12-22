(() => {
  const byId = id => document.getElementById("catalog" + id);
  const dialog = byId("");
  const form = byId("Filters");
  const rows = byId("Rows");
  const status = byId("Status");
  const selected = new Map();
  let filters, page, sequence = 0;

  async function refreshAccess() {
    if (dialog.open) return;
    try {
      const response = await fetch("/api/products/access", { cache: "no-store" });
      byId("Open").hidden = !response.ok;
    } catch {
      byId("Open").hidden = true;
    }
  }

  function renderRow(item) {
    const row = document.createElement("label");
    const box = document.createElement("input");
    box.type = "checkbox";
    box.checked = selected.has(item.product_id);
    box.onchange = () => {
      if (box.checked) selected.set(item.product_id, item.version);
      else selected.delete(item.product_id);
    };
    const image = document.createElement("img");
    image.alt = "";
    image.width = 56;
    image.height = 48;
    image.loading = "lazy";
    if (item.thumbnail) image.src = "/api/products/thumbnail?" + new URLSearchParams({ product_id: item.product_id });
    row.append(box, image);
    for (const value of [
      [item.name, item.type_name, item.model, item.color1, item.color2, item.color3, item.extra].filter(Boolean).join(" · ")
        + "\n" + (item.ean || "BRAK-EAN") + " · " + item.product_id,
      [item.author, item.time].filter(Boolean).join("\n") || "—",
      [item.missing === null ? "Brak indeksu" : item.missing.length ? "Braki " + item.missing.join(", ") : "Komplet",
       ...item.errors].join("\n")
    ]) {
      const span = document.createElement("span");
      span.textContent = value;
      row.append(span);
    }
    return row;
  }

  async function load(number) {
    const token = ++sequence;
    status.textContent = "Wczytywanie…";
    rows.replaceChildren();
    byId("Prev").disabled = byId("Next").disabled = true;
    try {
      const data = await requestJson("/api/products?" + filters + "&page=" + number);
      if (token !== sequence) return;
      page = number;
      rows.replaceChildren(...data.items.map(renderRow));
      rows.scrollTop = 0;
      status.textContent = "Wyniki " + data.total + (data.indexed ? "" : " · Indeks lokalny niedostępny");
      byId("Page").textContent = "Strona " + page + " z " + Math.max(1, Math.ceil(data.total / data.size));
      byId("Prev").disabled = page <= 1;
      byId("Next").disabled = page * data.size >= data.total;
    } catch (error) {
      if (token === sequence) status.textContent = error.message;
    }
  }

  form.onsubmit = event => {
    event.preventDefault();
    selected.clear();
    filters = new URLSearchParams(new FormData(form));
    load(1);
  };
  byId("Prev").onclick = () => load(page - 1);
  byId("Next").onclick = () => load(page + 1);
  byId("Open").onclick = () => {
    dialog.showModal();
    form.requestSubmit();
  };
  byId("Close").onclick = () => dialog.close();
  dialog.onclose = () => {
    sequence++;
    selected.clear();
    rows.replaceChildren();
    form.reset();
    refreshAccess();
  };
  window.addEventListener("load", refreshAccess);
  window.addEventListener("focus", refreshAccess);
})();
