globalThis.slotZoom = (() => {
  const enabled = document.querySelector("#slotZoomEnabled");
  const delay = document.querySelector("#slotZoomDelay");
  const scale = document.querySelector("#slotZoomScale");
  let key;
  let saved;
  let active;

  function cancel(prefix) {
    if (!active || (prefix && active.prefix !== prefix)) return;
    clearTimeout(active.timer);
    active.controller.abort();
    active.image.remove();
    active.image.removeAttribute("src");
    active = null;
  }

  function configure() {
    cancel();
    const owner = state.currentUser;
    const next = "picsyncra-zoom:" + (owner ? "user:" + (owner.id || owner.username) : "guest");
    if (key === next) return;
    key = next;
    saved = null;
    try {
      saved = JSON.parse(localStorage.getItem(key));
    } catch { /* Storage may be disabled. */ }
    restore();
    saved = readControls();
  }

  function restore(values = saved) {
    enabled.checked = values?.enabled === true;
    delay.value = ["150","400","800"].includes(values?.delay) ? values.delay : "400";
    scale.value = ["2","3","4"].includes(values?.scale) ? values.scale : "2";
    syncDisabled();
  }

  function syncDisabled() {
    delay.disabled = scale.disabled = enabled.disabled || !enabled.checked;
  }

  enabled.addEventListener("change", syncDisabled);

  function readControls() {
    return {enabled: enabled.checked, delay: delay.value, scale: scale.value};
  }

  function save() {
    cancel();
    saved = readControls();
    try {
      localStorage.setItem(key, JSON.stringify(saved));
    } catch { /* Keep the controls usable for this session. */ }
  }

  async function sourceUrl({prefix, controller}) {
    const photo = state.loadedPhotos.get(prefix);
    const file = state.files.get(prefix);
    const source = selectedSlotSource(prefix, photo);
    if (source === "sql") return "";
    if (source === "similar") return similarCandidateForSlot(prefix)?.url;
    if (file) return isFileImageLike(file) ? filePreviewUrl(prefix, file) : "";
    if (!photo?.is_image) return "";
    if (source !== "ftp") return photo.url;
    if (photo.ftp_url) return photo.ftp_url;
    if (!photo.ftp_filename) return "";
    const payload = await requestJson("/api/ftp-preview", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      signal: controller.signal,
      body: JSON.stringify({ean: photo.ean || formValue("ean") || "", filename: photo.ftp_filename}),
    });
    return payload.url;
  }

  function position({image, x, y}) {
    const {width, height} = image.getBoundingClientRect();
    const left = x + 16 + width <= innerWidth ? x + 16 : x - 16 - width;
    image.style.left = Math.max(0, left) + "px";
    image.style.top = Math.max(0, Math.min(y - height / 2, innerHeight - height)) + "px";
  }

  function schedule(job) {
    clearTimeout(job.timer);
    job.timer = setTimeout(() => show(job), Number(saved.delay));
  }

  async function show(job) {
    job.timer = null;
    try {
      const url = await sourceUrl(job);
      if (active !== job || !url) return;
      job.image.src = url;
      await job.image.decode();
      if (active !== job || !job.preview.isConnected) return;
      const rect = job.preview.getBoundingClientRect();
      job.image.width = Math.floor(Math.min(rect.width * saved.scale, innerWidth - 8));
      job.image.height = Math.floor(Math.min(rect.height * saved.scale, innerHeight - 8));
      document.body.append(job.image);
      position(job);
    } catch {
      if (active === job) cancel();
    }
  }

  function bind(preview, prefix) {
    preview.addEventListener("mouseenter", event => {
      cancel();
      if (!saved?.enabled || event.buttons || state.draggedSlotPrefix) return;
      const image = new Image();
      image.className = "slot-zoom-lens";
      image.alt = "";
      const job = {prefix, preview, image, controller: new AbortController(), x:event.clientX, y:event.clientY};
      active = job;
      schedule(job);
    });
    preview.addEventListener("mousemove", event => {
      if (active?.preview !== preview) return;
      if (active.timer !== null) schedule(active);
      active.x = event.clientX;
      active.y = event.clientY;
      if (active.image.isConnected) position(active);
    });
    preview.addEventListener("mouseleave", () => cancel(prefix));
  }

  for (const type of ["dragstart", "dragover", "scroll", "resize", "blur"]) {
    window.addEventListener(type, () => cancel(), true);
  }
  return {bind, cancel, configure, restore, save, syncDisabled};
})();
