// One operation can own several slots. Only the latest operation on each can be undone.
globalThis.slotUndo = (() => {
  const history = [];
  const maps = ["files", "loadedPhotos", "slotSources", "slotFits", "deletedSlots", "similarCandidates"];
  const sets = ["userSelectedSlotSources", "dismissedSimilarSlots"];

  function clear() {
    history.length = 0;
  }

  function latest(prefix) {
    const limit = state.settings?.web_display?.slot_undo_limit ?? 20;
    if (history.length > limit) history.splice(0, history.length - limit);
    return history.findLast(entry => entry.some(slot => slot.prefix === prefix));
  }

  function record(...prefixes) {
    const limit = state.settings?.web_display?.slot_undo_limit ?? 20;
    if (!limit) return;
    history.push(prefixes.map(snapshot));
    history.splice(0, Math.max(0, history.length - limit));
    refresh();
  }

  function snapshot(prefix) {
    const item = state.files.get(prefix);
    return {
      prefix,
      placement: item && {prefix, provisional:item.provisional, placementBlocked:item.placementBlocked},
      values: maps.map(key => state[key].get(prefix)),
      flags: sets.map(key => state[key].has(prefix)),
    };
  }

  // A saved photo arrived after the upload started. Keep it when undoing the upload.
  function relocate(prefix, target) {
    const entry = latest(prefix);
    if (!entry || entry.length !== 1) return;
    if (target) {
      history.splice(history.indexOf(entry), 1);
      record(target);
    } else {
      entry[0].values[maps.indexOf("loadedPhotos")] = state.loadedPhotos.get(prefix);
    }
  }

  function restore(entry) {
    if (!entry.every(slot => latest(slot.prefix) === entry)) return;
    history.splice(history.indexOf(entry), 1);
    cancelSimilarFileLookup();
    for (const {prefix, values, flags, placement} of entry) {
      bumpSlotRevision(prefix);
      revokeFilePreviewUrl(prefix);
      maps.forEach((key, i) => {
        if (values[i] === undefined) state[key].delete(prefix);
        else state[key].set(prefix, values[i]);
      });
      sets.forEach((key, i) => flags[i] ? state[key].add(prefix) : state[key].delete(prefix));
      if (placement) Object.assign(state.files.get(prefix), placement);
    }
    recordOcrActivity();
    renderChangedSlots(entry.map(slot => slot.prefix));
    refresh();
    formStatus.textContent = "Cofnięto zmianę w slotach " + entry.map(slot => slot.prefix).join(", ");
  }

  function button(prefix, controls) {
    const entry = latest(prefix);
    controls.querySelector(".slot-undo-button")?.remove();
    if (!entry) return;
    const blocked = entry.find(slot => latest(slot.prefix) !== entry);
    const undo = document.createElement("button");
    undo.type = "button";
    undo.className = "slot-undo-button";
    undo.textContent = "↶";
    undo.disabled = Boolean(blocked);
    undo.title = blocked ? "Najpierw cofnij zmianę w slocie " + blocked.prefix
      : "Cofnij zmianę w slotach " + entry.map(slot => slot.prefix).join(", ");
    undo.setAttribute("aria-label", undo.title);
    undo.onclick = event => {
      event.stopPropagation();
      restore(entry);
    };
    controls.append(undo);
  }

  function refresh() {
    for (const card of slotGrid.querySelectorAll("[data-slot-prefix]")) {
      button(card.dataset.slotPrefix, card.querySelector(".slot-preview-actions"));
    }
  }

  return {record, button, clear, relocate};
})();
