// Observe the final slot assignments, including drag, upload completion and undo.
globalThis.webDrafts = (() => {
  const button = document.getElementById("draftButton");
  const dialog = document.getElementById("draftDialog");
  const status = document.getElementById("draftStatus");
  let current, timer, interval, session;

  function snapshot() {
    const slots = state.slots.map(({prefix}) => {
      const file = state.files.get(prefix);
      return {
        prefix, fit: isSlotFit(prefix), source: state.slotSources.get(prefix),
        deleted: state.deletedSlots.get(prefix), photo: state.loadedPhotos.get(prefix),
        file: file && {token: slotFileToken(file), name: slotFileName(file),
          size: slotFileSize(file), type: slotFileType(file), preprocessed: file.preprocessed}
      };
    });
    return JSON.stringify({fields: formPayload(), original: state.loadedEntryOriginal, slots});
  }

  function reset() {
    clearTimeout(timer);
    status.textContent = "";
    current = {id: Array.from(crypto.getRandomValues(new Uint32Array(4))).join("-"), revision: ""};
  }

  function observe() {
    if (!state.processing?.drafts_enabled || !current || current.busy || current.submitting) return;
    const value = snapshot();
    if (value === current.last) return;
    clearTimeout(timer);
    current.last = value;
    if (!hasPendingUserChanges() && !current.revision) return;
    if (Array.from(state.files.values()).some(file => !slotFileToken(file))) {
      status.textContent = "Szkic czeka na przesłanie zdjęć";
      return;
    }
    const draft = current;
    timer = setTimeout(() => {
      if (current !== draft || !state.processing.drafts_enabled) return;
      persist(draft, value).catch(error => {
        if (current === draft) status.textContent = error.message;
      });
    }, state.processing.draft_delay * 1000);
  }

  async function persist(draft, value) {
    status.textContent = "Zapisywanie szkicu…";
    try {
      draft.busy = requestJson("/api/drafts/" + draft.id, {
        method: "PUT", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({...JSON.parse(value), revision: draft.revision})
      });
      draft.revision = (await draft.busy).revision;
      draft.saved = value;
      if (current === draft) status.textContent = "Szkic zapisany";
    } finally {
      draft.busy = null;
    }
  }

  async function attach(data) {
    if (!state.processing?.drafts_enabled) return;
    clearTimeout(timer);
    const draft = current;
    draft.submitting = true;
    if (draft.busy) await draft.busy;
    const value = snapshot();
    if (value !== draft.saved && (hasPendingUserChanges() || draft.revision)) {
      await persist(draft, value);
    }
    if (current !== draft || value !== snapshot()) throw new Error("Formularz zmienił się podczas zapisu.");
    if (draft.revision) {
      data.set("draft_id", draft.id);
      data.set("draft_revision", draft.revision);
    }
  }

  function resume() {
    if (current?.submitting) {
      current.submitting = false;
      current.last = null;
    }
  }

  function read(path) {
    return requestJson(path, {headers: {"X-PicSyncra-CSRF": state.csrfToken || ""}});
  }

  async function restore(id) {
    const before = current;
    const value = snapshot();
    const draft = await read("/api/drafts/" + encodeURIComponent(id));
    if (current !== before || snapshot() !== value) return;
    if (draft.slots.some(s => !state.slots.some(t => t.prefix === s.prefix))) {
      throw new Error("Zmieniono konfigurację slotów. Szkic zachowano.");
    }
    if (hasPendingUserChanges() && !confirm("Zastąpić bieżący formularz szkicem?")) return;
    resetCurrentDraft();
    fillForm(draft.fields);
    cancelSimilarFileLookup();
    state.loadedEntryOriginal = draft.base;
    for (const slot of draft.slots) {
      const p = slot.prefix;
      if (slot.file) state.files.set(p, {...slot.file, id: ++state.slotUploadRequestId, prefix:p});
      if (slot.photo) state.loadedPhotos.set(p, slot.photo);
      if (slot.deleted) state.deletedSlots.set(p, slot.deleted);
      if (slot.source) state.slotSources.set(p, slot.source);
      state.slotFits.set(p, slot.fit);
    }
    renderSlots();
    updateSubmitButtonState();
    current = {id, revision: draft.revision, last: snapshot()};
    current.saved = current.last;
    status.textContent = "Przywrócono szkic";
    dialog.close();
  }

  async function show(auto = false) {
    const active = session;
    const {items} = await read("/api/drafts");
    if (active !== session || (auto && (!items.length || hasPendingUserChanges()))) return;
    const message = document.createElement("p");
    message.textContent = items.length ? "Moje szkice" : "Nie masz szkiców";
    dialog.replaceChildren(message);
    function action(parent, label, handler) {
      const el = document.createElement("button");
      el.type = "button";
      el.textContent = label;
      el.onclick = async () => {
        el.disabled = true;
        try { await handler(); }
        catch (error) { message.textContent = error.message; }
        finally { el.disabled = false; }
      };
      parent.append(el);
    }
    for (const item of items) {
      const row = document.createElement("p");
      row.textContent = item.title + " · " + new Date(item.updated * 1000).toLocaleString() + " ";
      action(row, "Przywróć", () => restore(item.id));
      action(row, "Odrzuć", async () => {
        await requestJson("/api/drafts/" + encodeURIComponent(item.id) + "?revision=" + item.revision,
          {method:"DELETE"});
        if (current.id === item.id) { reset(); current.last = snapshot(); }
        row.remove();
      });
      dialog.append(row);
    }
    action(dialog, "Później", () => dialog.close());
    dialog.showModal();
  }

  function start() {
    const user = state.currentUser?.id || state.currentUser?.username;
    const enabled = state.processing?.drafts_enabled;
    button.hidden = !enabled;
    if (session === user && Boolean(interval) === Boolean(enabled)) return;
    clearInterval(interval);
    interval = null;
    dialog.close();
    dialog.replaceChildren();
    if (session && session !== user) resetCurrentDraft();
    session = user;
    reset();
    if (!enabled) return;
    button.onclick = () => show().catch(error => status.textContent = error.message);
    interval = setInterval(observe, 350);
    show(true).catch(error => status.textContent = error.message);
  }
  return {start, reset, attach, resume};
})();
