(() => {
  const byId = id => document.getElementById("catalog" + id);
  const dialog = byId("");
  const form = byId("Filters");
  const rows = byId("Rows");
  const status = byId("Status");
  const selected = new Map();
  let filters, page, sequence = 0;

  const report = byId("Report");
  const actions = dialog.querySelectorAll("[data-bulk]");
  const base = "/api/products/bulk";
  let busy = false, batchToken = 0;
  const updateCount = () => {
    byId("Count").textContent = "Wybrano " + selected.size + " / 100";
    actions.forEach(button => button.disabled = busy || !selected.size || selected.size > 100);
  };
  const labels = {
    queued: "W kolejce", running: "W toku", done: "Gotowe", cancelled: "Anulowano",
    error: "Błąd", denied: "Cofnięto dostęp", interrupted: "Przerwano po restarcie",
    conflict: "Konflikt wersji", ok: "OK"
  };
  function reportButton(text, handler) {
    const button = document.createElement("button");
    button.className = "secondary-button";
    button.textContent = text;
    button.onclick = handler;
    report.append(button);
  }
  async function track(url, scope, resume = false) {
    const token = ++batchToken;
    busy = true;
    updateCount();
    report.textContent = "Wczytywanie partii…";
    try {
      const { id } = resume ? { id: url } : await requestJson(url, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(scope)
      });
      if (token !== batchToken) return;
      sessionStorage.setItem("catalogBatch", id);
      const path = base + "/" + encodeURIComponent(id);
      while (token === batchToken) {
        const job = await requestJson(path);
        if (token !== batchToken) return;
        const results = Object.entries(job.results);
        report.textContent = labels[job.status] + " · Przetworzono " + results.length + " ";
        if (["queued", "running"].includes(job.status)) {
          reportButton("Anuluj resztę", () => requestJson(path + "/cancel", { method: "POST" })
            .catch(error => status.textContent = error.message));
          await new Promise(resolve => setTimeout(resolve, 900));
          continue;
        }
        if (job.status === "done" && job.action !== "check" && results.some(([, result]) => result === "ok")) {
          const link = document.createElement("a");
          link.href = path + "/file";
          link.textContent = job.action === "export" ? "Pobierz Excel" : "Pobierz ZIP";
          report.append(link);
        }
        if (results.some(([, result]) => result === "error")) {
          reportButton("Ponów błędy", () => track(path + "/retry"));
        }
        const details = document.createElement("details");
        details.innerHTML = "<summary>Raport partii</summary>";
        for (const [pid, result] of results) {
          const missing = job.missing[pid];
          details.append(pid + " · " + labels[result] + (missing?.length ? " · Braki " + missing.join(", ") : "") + "\n");
        }
        if (job.remaining.length) details.append("Pominięto " + job.remaining.join(", "));
        report.append(details);
        break;
      }
    } catch (error) {
      if (token === batchToken) report.textContent = error.message;
    } finally {
      if (token === batchToken) {
        busy = false;
        updateCount();
      }
    }
  }
  actions.forEach(button => {
    button.onclick = () => {
      const action = button.dataset.bulk;
      const scope = Array.from(selected, ([pid, item]) =>
        [pid, action === "export" ? item.version : item.photo_version]);
      track(base + "?action=" + action, Object.fromEntries(scope));
    };
  });
  byId("All").onclick = () => {
    for (const box of rows.querySelectorAll("input:not(:checked)")) {
      if (selected.size >= 100) break;
      box.click();
    }
  };
  byId("Clear").onclick = () => {
    selected.clear();
    rows.querySelectorAll("input").forEach(box => box.checked = false);
    updateCount();
  };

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
      if (box.checked) selected.set(item.product_id, item);
      else selected.delete(item.product_id);
      updateCount();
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
    actions.forEach(button => button.hidden = true);
    updateCount();
    rows.replaceChildren();
    byId("Prev").disabled = byId("Next").disabled = true;
    try {
      const data = await requestJson("/api/products?" + filters + "&page=" + number);
      if (token !== sequence) return;
      page = number;
      actions.forEach(button => button.hidden = !data.permissions.includes(button.dataset.bulk));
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
    const id = sessionStorage.getItem("catalogBatch");
    if (id) track(id, null, true);
  };
  byId("Close").onclick = () => dialog.close();
  dialog.onclose = () => {
    sequence++;
    batchToken++;
    busy = false;
    report.replaceChildren();
    selected.clear();
    rows.replaceChildren();
    form.reset();
    refreshAccess();
  };
  window.addEventListener("load", refreshAccess);
  window.addEventListener("focus", refreshAccess);
  window.addEventListener("catalog-access", refreshAccess);
})();
