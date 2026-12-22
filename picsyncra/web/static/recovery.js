globalThis.setupRecovery = function setupRecovery() {
  const button = document.getElementById("recoveryButton");
  const dialog = document.getElementById("recoveryDialog");
  button.hidden = !(state.isAdmin && state.processing?.recovery_enabled);
  dialog.close();
  dialog.replaceChildren();

  function append(parent, tag, text) {
    const node = document.createElement(tag);
    node.textContent = text;
    parent.append(node);
    return node;
  }

  function action(parent, label, handler) {
    const el = append(parent, "button", label);
    el.type = "button";
    el.onclick = async () => {
      el.disabled = true;
      try { await handler(); }
      catch (error) { message.textContent = error.message; }
      finally { el.disabled = false; }
    };
  }

  let message;
  button.onclick = async () => {
    dialog.replaceChildren();
    action(dialog, "Zamknij", () => dialog.close());
    append(dialog, "h2", "Kosz zdjęć lokalnych");
    append(dialog, "p", "Tylko kopie od włączenia ochrony. FTP, SQL i PIM pozostają bez zmian.");
    message = append(dialog, "p", "Ładowanie…");
    message.role = "status";
    dialog.showModal();
    try {
      const {items} = await requestJson("/api/recovery");
      message.textContent = items.length ? "" : "Kosz jest pusty";
      const reports = append(dialog, "section", "");
      let paused = false;
      dialog.onclose = () => { paused = true; };
      const labels = {ready:"gotowy", restored:"przywrócono", conflict:"konflikt", error:"błąd"};
      function renderReport(report) {
        reports.replaceChildren();
        append(reports, "h3", "Partia z " + new Date(report.created * 1000).toLocaleString());
        for (const item of report.items) {
          append(reports, "p", [item.product_id, item.file, labels[item.local], item.detail,
            "FTP, SQL i PIM bez synchronizacji"].filter(Boolean).join(" · "));
        }
        if (report.remaining) action(reports, "Przywróć lokalnie / wznów (" + report.remaining + ")", async () => {
          paused = false;
          reports.replaceChildren();
          action(reports, "Wstrzymaj po pliku", () => { paused = true; });
          try {
            while (report.remaining && !paused && dialog.open) {
              report = await requestJson("/api/recovery/batches/" + report.id + "/next", {method:"POST"});
              message.textContent = "Pozostało plików: " + report.remaining;
            }
          } finally { renderReport(report); }
        });
        reports.scrollIntoView({block:"nearest"});
      }
      const history = await requestJson("/api/recovery/batches");
      if (history.items.length) {
        const previous = append(dialog, "details", "");
        append(previous, "summary", "Raporty i wznawianie");
        for (const batch of history.items) {
          action(previous, new Date(batch.created * 1000).toLocaleString() + " · pozostało " + batch.remaining,
            () => renderReport(batch));
        }
      }
      const filters = append(dialog, "div", "");
      function filter(label, type = "text") {
        const field = append(append(filters, "label", label), "input", "");
        field.type = type;
        return field;
      }
      const product = filter("Produkt (ID)");
      const operation = filter("Operacja");
      const username = filter("Użytkownik");
      const start = filter("Od", "date");
      const end = filter("Do", "date");
      const rows = [];
      function update() {
        for (const {row, item} of rows) {
          const day = new Date(item.created * 1000).toLocaleDateString("sv-SE");
          row.hidden = Boolean((product.value && item.product_id !== product.value.trim()) ||
            (operation.value && item.operation !== operation.value.trim()) ||
            (username.value && item.username !== username.value.trim()) ||
            (start.value && day < start.value) || (end.value && day > end.value));
        }
      }
      filters.oninput = update;
      action(filters, "Zaznacz widoczne", () => rows.forEach(r => r.box.checked = !r.row.hidden));
      action(filters, "Podgląd konfliktów", async () => {
        const ids = rows.filter(r => !r.row.hidden && r.box.checked).map(r => r.item.id);
        const report = await requestJson("/api/recovery/batches", {method:"POST",
          headers:{"Content-Type":"application/json"}, body:JSON.stringify({ids})});
        renderReport(report);
      });
      const list = append(dialog, "div", "");
      for (const item of items) {
        const row = append(list, "p", "");
        const box = append(row, "input", "");
        box.type = "checkbox";
        box.setAttribute("aria-label", item.path);
        rows.push({row, item, box});
        append(row, "span", [new Date(item.created * 1000).toLocaleString(), item.username,
          item.product_id, item.slot, item.path, item.operation].join(" · ") + " ");
        action(row, "Przywróć lokalnie", async () => {
          await requestJson("/api/recovery/" + item.id + "/restore", {method:"POST"});
          message.textContent = "Przywrócono lokalnie " + item.path;
          row.remove();
          rows.splice(rows.findIndex(r => r.row === row), 1);
        });
      }
    } catch (error) { message.textContent = error.message; }
  };
};
