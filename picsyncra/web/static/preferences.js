window.PicSyncra = window.PicSyncra || {};
window.PicSyncra.setupPreferences = ({ requestJson, showError, themeToggleButton, render }) => {
  const dialog = document.querySelector("#preferencesDialog");
  const form = document.querySelector("#preferencesForm");
  const openButton = document.querySelector("#preferencesButton");
  const legacy = document.querySelector("#legacyTheme");
  const endpoint = "/api/me/preferences";
  const localKey = "picsyncra-local-preferences";
  const defaults = { theme: "light" };
  let saved = defaults;
  let authenticated = false;
  let generation = 0;

  function busy(value) {
    openButton.disabled = themeToggleButton.disabled = value;
    form.querySelectorAll("button, select, input").forEach(control => control.disabled = value);
  }

  function clear() {
    generation++;
    dialog.close();
    busy(true);
    saved = defaults;
    render(saved.theme);
  }

  async function load(authEnabled) {
    clear();
    const current = generation;
    authenticated = Boolean(authEnabled);
    const values = authenticated
      ? await requestJson(endpoint)
      : JSON.parse(localStorage.getItem(localKey) || "{}");
    if (current !== generation) return;
    saved = { ...defaults, ...values };
    document.querySelector("#preferencesScope").textContent = authenticated
      ? "Ustawienia dotyczą Twojego konta na wszystkich urządzeniach."
      : "Ustawienia dotyczą tej przeglądarki. Logowanie jest wyłączone.";
    render(saved.theme);
    busy(false);
  }

  async function save(values) {
    const current = generation;
    busy(true);
    try {
      if (authenticated) {
        await requestJson(endpoint, {
          method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(values),
        });
      } else {
        localStorage.setItem(localKey, JSON.stringify({ ...values, configured: true }));
      }
      if (current !== generation) return;
      saved = { ...values, configured: true };
      render(saved.theme);
      dialog.close();
    } finally {
      if (current === generation) busy(false);
    }
  }

  function fill(values) {
    form.elements.theme.value = values.theme;
    render(values.theme);
  }

  openButton.onclick = () => {
    fill(saved);
    legacy.hidden = saved.configured || !["light", "dark"].includes(localStorage.getItem("picsyncra-theme"));
    dialog.showModal();
  };
  legacy.onclick = () => fill({ ...saved, theme: localStorage.getItem("picsyncra-theme") });
  form.oninput = () => render(form.elements.theme.value);
  form.onreset = event => {
    event.preventDefault();
    fill(defaults);
  };
  form.onsubmit = event => {
    event.preventDefault();
    save({ theme: form.elements.theme.value }).catch(showError);
  };
  document.querySelector("#preferencesCancel").onclick = () => dialog.close();
  dialog.onclose = () => render(saved.theme);
  themeToggleButton.onclick = () => save({ theme: saved.theme === "dark" ? "light" : "dark" }).catch(showError);
  window.addEventListener("pageshow", event => {
    if (event.persisted) window.location.reload();
  });
  return { load, clear };
};
