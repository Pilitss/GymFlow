(function () {
  "use strict";
  var caja = document.getElementById("chat");
  if (!caja) { return; }
  var log = document.getElementById("chat-log");
  var form = document.getElementById("chat-form");
  var campo = document.getElementById("chat-input");
  var chips = document.getElementById("chat-chips");
  var url = caja.getAttribute("data-url");
  var csrf = caja.getAttribute("data-csrf");
  var enviando = false;

  function burbuja(texto, clase) {
    var d = document.createElement("div");
    d.className = "msg " + clase;
    d.textContent = texto; // textContent: nunca se interpreta HTML (evita XSS)
    log.appendChild(d);
    log.scrollTop = log.scrollHeight;
    return d;
  }

  function sugerencias(lista) {
    chips.textContent = "";
    (lista || []).forEach(function (s) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "chip";
      b.textContent = s;
      b.addEventListener("click", function () { enviar(s); });
      chips.appendChild(b);
    });
  }

  function enviar(texto) {
    texto = (texto || "").trim();
    if (!texto || enviando) { return; }
    enviando = true;
    burbuja(texto, "yo");
    campo.value = "";
    var esc = burbuja("Escribiendo…", "bot escribiendo");
    fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
      body: JSON.stringify({ mensaje: texto })
    }).then(function (r) {
      if (!r.ok) { throw new Error("http"); }
      return r.json();
    }).then(function (d) {
      esc.classList.remove("escribiendo");
      esc.textContent = d.respuesta;
      (d.enlaces || []).forEach(function (e) {
        if (typeof e.url === "string" && e.url.charAt(0) === "/") { // solo rutas internas
          var a = document.createElement("a");
          a.className = "enlace";
          a.href = e.url;
          a.textContent = "→ " + e.texto;
          esc.appendChild(a);
        }
      });
      sugerencias(d.sugerencias);
    }).catch(function () {
      esc.classList.remove("escribiendo");
      esc.textContent = "No pude responder ahora. Inténtalo nuevamente en unos segundos.";
    }).then(function () {
      enviando = false;
      log.scrollTop = log.scrollHeight;
      campo.focus();
    });
  }

  form.addEventListener("submit", function (e) { e.preventDefault(); enviar(campo.value); });
  Array.prototype.forEach.call(chips.querySelectorAll(".chip"), function (b) {
    b.addEventListener("click", function () { enviar(b.textContent); });
  });
})();
