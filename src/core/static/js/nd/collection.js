document.querySelectorAll("[data-scroll-box]").forEach((link) => {
  link.addEventListener("click", (event) => {
    const target = document.getElementById("box");
    if (!target) {
      return;
    }
    event.preventDefault();
    const top = target.getBoundingClientRect().top + window.scrollY - 80;
    window.scrollTo({ top, behavior: "smooth" });
  });
});

/* Права колонка бокса у висоту екрана (десктоп ≥1024). Підбираємо масштаб
   --colp-fit (шрифти, відступи, фото доповнень) так, щоб колонка влізла між
   верхом сторінки й низом вікна без внутрішнього скролу. Не влізла навіть на
   мінімумі, тоді звичайний потік без sticky (data-colp-fit="off"). */
(() => {
  const main = document.querySelector(".nd-colp__main");
  const side = main && main.querySelector(":scope > .nd-colp__side");
  if (!side) {
    return;
  }
  const desktop = window.matchMedia("(min-width: 1024px)");
  const FLOOR = 0.35;
  const BOTTOM_GAP = 16;
  const MIN_AVAIL = 360;
  let frame = 0;

  const fits = () => side.scrollHeight <= side.clientHeight + 1;
  const setFit = (value) => side.style.setProperty("--colp-fit", String(value));

  const reset = (mode) => {
    side.style.removeProperty("--colp-fit");
    side.style.removeProperty("--colp-avail");
    if (mode) {
      main.setAttribute("data-colp-fit", mode);
    } else {
      main.removeAttribute("data-colp-fit");
    }
  };

  const fit = () => {
    frame = 0;
    if (!desktop.matches) {
      reset(null);
      return;
    }
    const top = main.getBoundingClientRect().top + window.scrollY;
    const avail = Math.floor(window.innerHeight - top - BOTTOM_GAP);
    if (avail < MIN_AVAIL) {
      reset("off");
      return;
    }
    main.setAttribute("data-colp-fit", "on");
    side.style.setProperty("--colp-avail", `${avail}px`);
    setFit(1);
    if (fits()) {
      return;
    }
    setFit(FLOOR);
    if (!fits()) {
      reset("off");
      return;
    }
    let low = FLOOR;
    let high = 1;
    for (let i = 0; i < 7; i += 1) {
      const mid = (low + high) / 2;
      setFit(mid);
      if (fits()) {
        low = mid;
      } else {
        high = mid;
      }
    }
    setFit(Math.floor(low * 100) / 100);
  };

  const schedule = () => {
    if (!frame) {
      frame = window.requestAnimationFrame(fit);
    }
  };

  fit();
  window.addEventListener("resize", schedule);
  window.addEventListener("pageshow", schedule);
  window.addEventListener("load", schedule);
  if (desktop.addEventListener) {
    desktop.addEventListener("change", schedule);
  }
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(schedule);
  }
})();
