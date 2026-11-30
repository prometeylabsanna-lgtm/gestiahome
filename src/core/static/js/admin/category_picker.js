(function () {
  function flyout() {
    return window.matchMedia("(hover: hover) and (pointer: fine) and (min-width: 768px)").matches;
  }

  function clamp(el, left, top) {
    var pad = 8;
    el.style.left = left + "px";
    el.style.top = top + "px";
    var box = el.getBoundingClientRect();
    if (box.right > window.innerWidth - pad) {
      el.style.left = Math.max(pad, window.innerWidth - box.width - pad) + "px";
    }
    if (box.bottom > window.innerHeight - pad) {
      el.style.top = Math.max(pad, window.innerHeight - box.height - pad) + "px";
    }
  }

  function placeMenu(root) {
    var menu = root.querySelector("[data-gestia-catpick-menu]");
    var trigger = root.querySelector("[data-gestia-catpick-open]");
    if (!menu || !trigger) {
      return;
    }
    var rect = trigger.getBoundingClientRect();
    menu.style.position = "fixed";
    menu.style.right = "auto";
    menu.style.width = Math.max(rect.width, 16 * 14) + "px";
    menu.style.zIndex = "80";
    clamp(menu, rect.left, rect.bottom + 4);
  }

  function placeSub(item) {
    var sub = item.querySelector(":scope > .gestia-catpick__sub");
    var row = item.querySelector(".gestia-catpick__row");
    if (!sub || !row || !flyout()) {
      if (sub) {
        sub.style.position = "";
        sub.style.left = "";
        sub.style.top = "";
        sub.style.width = "";
      }
      return;
    }
    var rect = row.getBoundingClientRect();
    sub.style.position = "fixed";
    sub.style.minWidth = "14rem";
    sub.style.zIndex = "81";
    var left = rect.right - 1;
    if (left + 224 > window.innerWidth) {
      left = rect.left - 224;
    }
    clamp(sub, left, rect.top);
  }

  function closeSubs(root, except) {
    root.querySelectorAll(".gestia-catpick__item.is-open").forEach(function (item) {
      if (item !== except) {
        item.classList.remove("is-open");
        var more = item.querySelector("[data-gestia-catpick-more]");
        if (more) {
          more.setAttribute("aria-expanded", "false");
        }
      }
    });
  }

  function closeAll(except) {
    document.querySelectorAll("[data-gestia-catpick]").forEach(function (root) {
      if (root !== except) {
        setOpen(root, false);
      }
    });
  }

  function setOpen(root, open) {
    root.classList.toggle("is-open", open);
    var menu = root.querySelector("[data-gestia-catpick-menu]");
    var trigger = root.querySelector("[data-gestia-catpick-open]");
    if (menu) {
      menu.hidden = !open;
    }
    if (trigger) {
      trigger.setAttribute("aria-expanded", open ? "true" : "false");
    }
    if (open) {
      placeMenu(root);
    } else {
      closeSubs(root, null);
    }
  }

  function pick(root, button) {
    var input = root.querySelector("[data-gestia-catpick-input]");
    var label = root.querySelector("[data-gestia-catpick-label]");
    if (input) {
      input.value = button.getAttribute("data-id") || "";
      input.dispatchEvent(new Event("change", { bubbles: true }));
    }
    if (label) {
      label.textContent = button.getAttribute("data-label") || "";
    }
    setOpen(root, false);
  }

  function onRootClick(event) {
    var root = event.currentTarget;
    var more = event.target.closest("[data-gestia-catpick-more]");
    if (more && root.contains(more)) {
      event.preventDefault();
      var item = more.closest(".gestia-catpick__item");
      var open = !item.classList.contains("is-open");
      closeSubs(root, item);
      item.classList.toggle("is-open", open);
      more.setAttribute("aria-expanded", open ? "true" : "false");
      if (open) {
        placeSub(item);
      }
      return;
    }
    var choice = event.target.closest("[data-gestia-catpick-pick]");
    if (choice && root.contains(choice)) {
      event.preventDefault();
      pick(root, choice);
      return;
    }
    if (event.target.closest("[data-gestia-catpick-open]")) {
      event.preventDefault();
      var next = !root.classList.contains("is-open");
      closeAll(root);
      setOpen(root, next);
    }
  }

  function bind(root) {
    if (root.getAttribute("data-gestia-catpick-ready")) {
      return;
    }
    root.setAttribute("data-gestia-catpick-ready", "1");
    root.addEventListener("click", onRootClick);
    root.addEventListener("mouseover", function (event) {
      if (!flyout() || !root.classList.contains("is-open")) {
        return;
      }
      if (event.target.closest(".gestia-catpick__sub")) {
        return;
      }
      var item = event.target.closest(".gestia-catpick__item");
      if (!item || !root.contains(item)) {
        return;
      }
      if (!item.classList.contains("has-sub")) {
        closeSubs(root, null);
        return;
      }
      closeSubs(root, item);
      item.classList.add("is-open");
      var more = item.querySelector("[data-gestia-catpick-more]");
      if (more) {
        more.setAttribute("aria-expanded", "true");
      }
      placeSub(item);
    });
  }

  function init() {
    document.querySelectorAll("[data-gestia-catpick]").forEach(bind);
  }

  document.addEventListener("pointerdown", function (event) {
    if (!event.target.closest("[data-gestia-catpick]")) {
      closeAll(null);
    }
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      closeAll(null);
    }
  });

  window.addEventListener(
    "scroll",
    function (event) {
      if (!event.target.closest || !event.target.closest("[data-gestia-catpick-menu]")) {
        closeAll(null);
      }
    },
    true
  );

  window.addEventListener("resize", function () {
    closeAll(null);
  });

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
