(function () {
  function rootOf(input) {
    if (!input || !input.closest) {
      return null;
    }
    return input.closest("[data-gestia-file]");
  }

  function reveal(node) {
    if (!node) {
      return;
    }
    node.hidden = false;
  }

  function frameOf(root) {
    var frame = root.querySelector("[data-gestia-file-frame]");
    if (frame) {
      return frame;
    }
    frame = document.createElement("div");
    frame.className = "gestia-file__preview";
    frame.setAttribute("data-gestia-file-frame", "");
    root.insertBefore(frame, root.firstChild);
    return frame;
  }

  function imageOf(root) {
    var img = root.querySelector("[data-gestia-file-img]");
    if (img) {
      return img;
    }
    img = document.createElement("img");
    img.setAttribute("data-gestia-file-img", "");
    img.className = "gestia-admin-thumb gestia-file__img";
    img.alt = "";
    frameOf(root).appendChild(img);
    return img;
  }

  function showFile(root, file) {
    var name = root.querySelector("[data-gestia-file-name]");
    var pending = root.querySelector("[data-gestia-file-pending]");
    var clear = root.querySelector("[data-gestia-file-clear]");
    if (name) {
      name.textContent = file.name;
      name.title = file.name;
      reveal(name);
    }
    if (pending) {
      reveal(pending);
    }
    if (clear) {
      clear.checked = false;
    }
    if (!window.FileReader) {
      return;
    }
    var reader = new FileReader();
    reader.onload = function () {
      if (typeof reader.result !== "string") {
        return;
      }
      var img = imageOf(root);
      img.src = reader.result;
      img.alt = "";
      reveal(img);
      reveal(frameOf(root));
    };
    reader.readAsDataURL(file);
  }

  document.addEventListener("change", function (event) {
    var input = event.target;
    if (!input || !input.matches || !input.matches("[data-gestia-file-input]")) {
      return;
    }
    var file = input.files && input.files[0];
    var root = rootOf(input);
    if (!file || !root) {
      return;
    }
    showFile(root, file);
  });
})();
