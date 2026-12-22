window.PicSyncra = window.PicSyncra || {};
window.PicSyncra.paintBackground = (() => {
  const layer = document.querySelector("#personalBackground");
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  let animated = false;
  function updateMotion() {
    layer.dataset.running = String(animated && !document.hidden && !reduced.matches);
  }
  document.addEventListener("visibilitychange", updateMotion);
  reduced.addEventListener("change", updateMotion);
  return ({ background, motion, color, secondary, intensity, image }) => {
    layer.dataset.mode = background;
    layer.style.opacity = intensity / 100;
    layer.style.setProperty("--first", color);
    layer.style.setProperty("--second", secondary);
    const type = image?.startsWith("/9j/") ? "jpeg" : image?.startsWith("UklG") ? "webp" : "png";
    layer.style.backgroundImage = background === "image" && image
      ? 'url("data:image/' + type + ';base64,' + image + '")' : "";
    animated = motion && ["aurora", "waves", "particles"].includes(background);
    updateMotion();
  };
})();
