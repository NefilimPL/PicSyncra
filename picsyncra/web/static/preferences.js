window.PicSyncra = window.PicSyncra || {};
window.PicSyncra.setupPreferences = ({ requestJson, showError, themeToggleButton, render }) => {
  const dialog = document.querySelector("#preferencesDialog");
  const form = document.querySelector("#preferencesForm");
  const openButton = document.querySelector("#preferencesButton");
  const legacy = document.querySelector("#legacyTheme");
  const endpoint = "/api/me/preferences";
  const localKey = "picsyncra-local-preferences";
  const defaults = {
    theme: "light", background: "default", color: "#29695e", secondary: "#91d6cc",
    motion: true, intensity: 65, image: "",
  };
  const fields = form.elements;
  const errorText = document.querySelector("#preferencesError");
  let picture = "";
  let switching = false;
  let configurationLoaded = false;
  const configuration = document.querySelector("#settingsView");

  function display(values) {
    render(values.theme);
    window.PicSyncra.paintBackground(values);
  }
  let saved = defaults;
  let authenticated = false;
  let generation = 0;
  let owner = null;
  const sessions = window.BroadcastChannel ? new BroadcastChannel("picsyncra-session") : null;
  sessions?.addEventListener("message", event => {
    if (authenticated && event.data !== owner) {
      configuration.classList.remove("active");
      clear();
    }
  });

  function busy(value) {
    openButton.disabled = themeToggleButton.disabled = value;
    form.querySelectorAll("button, select, input").forEach(control => control.disabled = value);
    slotZoom.syncDisabled();
  }

  function clear() {
    generation++;
    configurationLoaded = switching = false;
    dialog.close();
    busy(true);
    saved = defaults;
    fill(saved);
  }

  async function load(authEnabled, userId) {
    clear();
    const current = generation;
    authenticated = Boolean(authEnabled);
    owner = authenticated ? userId : null;
    sessions?.postMessage(owner);
    let values;
    try {
      values = authenticated
        ? await requestJson(endpoint)
        : JSON.parse(localStorage.getItem(localKey) || "{}");
    } catch (error) {
      if (current !== generation) return;
      openButton.disabled = false;
      document.querySelector("#preferencesCancel").disabled = false;
      form.querySelector('[data-modal="settings"]').disabled = false;
      errorText.textContent = error.message;
      return;
    }
    if (current !== generation) return;
    const { configured, ...preferences } = values;
    saved = { ...defaults, ...preferences };
    legacy.hidden = configured || !["light", "dark"].includes(localStorage.getItem("picsyncra-theme"));
    document.querySelector("#preferencesScope").textContent = authenticated
      ? "Ustawienia dotyczą Twojego konta na wszystkich urządzeniach."
      : "Ustawienia dotyczą tej przeglądarki. Logowanie jest wyłączone.";
    display(saved);
    busy(false);
  }

  async function save(values, saveZoom = false) {
    const current = generation;
    busy(true);
    try {
      if (values.background !== "image") values.image = "";
      if (authenticated || values.image) {
        await requestJson(authenticated ? endpoint : endpoint + "/validate", {
          method: authenticated ? "PUT" : "POST",
          headers: { "Content-Type": "application/json" }, body: JSON.stringify(values),
        });
      }
      if (!authenticated && current === generation) {
        localStorage.setItem(localKey, JSON.stringify({ ...values, configured: true }));
      }
      if (current !== generation) return;
      if (saveZoom) slotZoom.save();
      saved = values;
      legacy.hidden = true;
      display(saved);
      dialog.close();
    } finally {
      if (current === generation) busy(false);
    }
  }

  function fill(values) {
    for (const key of ["theme", "background", "color", "secondary", "intensity"]) {
      fields[key].value = values[key];
    }
    fields.motion.checked = values.motion;
    fields.picture.value = "";
    picture = values.image;
    errorText.textContent = "";
    preview();
  }

  function readForm() {
    return {
      theme: fields.theme.value, background: fields.background.value,
      color: fields.color.value, secondary: fields.secondary.value,
      intensity: Number(fields.intensity.value), motion: fields.motion.checked, image: picture,
    };
  }

  function preview() {
    const values = readForm();
    const mode = values.background;
    fields.color.closest("label").hidden = ["default", "image"].includes(mode);
    fields.secondary.closest("label").hidden = ["default", "solid", "image"].includes(mode);
    fields.motion.closest("label").hidden = !["aurora", "waves", "particles"].includes(mode);
    fields.picture.closest("label").hidden = mode !== "image";
    fields.intensity.closest("label").hidden = mode === "default";
    display(values);
  }

  openButton.onclick = () => {
    configurationLoaded = false;
    slotZoom.configure();
    slotZoom.restore();
    if (!themeToggleButton.disabled) fill(saved);
    dialog.showModal();
  };
  function showConfiguration() {
    switching = true;
    dialog.close();
    const needsLoad = !configurationLoaded;
    configurationLoaded = true;
    return needsLoad;
  }
  document.querySelector("#showPersonalSettings").onclick = () => {
    configuration.classList.remove("active");
    switching = false;
    preview();
    dialog.showModal();
  };
  legacy.onclick = () => {
    fields.theme.value = localStorage.getItem("picsyncra-theme");
    preview();
  };
  form.oninput = preview;
  fields.picture.onchange = () => {
    const file = fields.picture.files[0];
    if (!file) return;
    picture = "";
    errorText.textContent = "";
    if (file.size > 1536 * 1024 || !["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
      errorText.textContent = "Wybierz JPG, PNG lub WEBP do 1,5 MB.";
      preview();
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      if (!dialog.open || fields.picture.files[0] !== file) return;
      picture = reader.result.split(",")[1];
      preview();
    };
    reader.onerror = () => { errorText.textContent = "Nie udało się odczytać obrazu."; };
    reader.readAsDataURL(file);
  };
  form.onreset = event => {
    event.preventDefault();
    slotZoom.restore({});
    fill(defaults);
  };
  form.onsubmit = event => {
    event.preventDefault();
    if (fields.background.value === "image" && !picture) {
      errorText.textContent = "Wybierz obraz tła.";
      return;
    }
    save(readForm(), true).catch(error => { errorText.textContent = error.message; });
  };
  document.querySelector("#preferencesCancel").onclick = () => dialog.close();
  dialog.onclose = () => {
    if (dialog.open) return;
    if (!switching) slotZoom.restore();
    display(saved);
  };
  themeToggleButton.onclick = () => save({
    ...saved, theme: saved.theme === "dark" ? "light" : "dark",
  }).catch(showError);
  window.addEventListener("pageshow", event => {
    if (event.persisted) window.location.reload();
  });
  function logout() {
    configuration.classList.remove("active");
    clear();
    sessions?.postMessage(null);
  }
  return { load, logout, showConfiguration };
};
