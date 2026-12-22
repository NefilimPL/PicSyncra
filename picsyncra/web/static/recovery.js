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
      const list = append(dialog, "div", "");
      for (const item of items) {
        const row = append(list, "p", "");
        append(row, "span", [new Date(item.created * 1000).toLocaleString(), item.username,
          item.product_id, item.slot, item.path, item.operation].join(" · ") + " ");
        action(row, "Przywróć lokalnie", async () => {
          await requestJson("/api/recovery/" + item.id + "/restore", {method:"POST"});
          message.textContent = "Przywrócono lokalnie " + item.path;
          row.remove();
        });
      }
    } catch (error) { message.textContent = error.message; }
  };
};
