/* Чат ассистента. Чат хранит сервер (AST-6): страница приходит с историей
   за неделю, а сюда уходит только текст нового вопроса — прошлые реплики
   сервер берёт сам. Разметку ответа присылает сервер уже безопасной, скрипт
   вставляет её как есть, а реплики человека — только текстом. */
(function () {
  "use strict";

  var root = document.querySelector("[data-chat]");
  if (!root || !window.fetch) return;

  var strings = {};
  try {
    strings = JSON.parse(document.getElementById("assistant-strings").textContent);
  } catch (e) { /* без строк — с запасными подписями */ }
  function t(key, fallback) { return strings[key] || fallback; }

  var log = root.querySelector("[data-chat-log]");
  var empty = root.querySelector("[data-chat-empty]");
  var form = root.querySelector("[data-chat-form]");
  var input = root.querySelector("[data-chat-input]");
  var send = root.querySelector("[data-chat-send]");
  var reset = root.querySelector("[data-chat-reset]");
  var budgetBar = document.querySelector("[data-budget-bar]");
  var budgetLeft = document.querySelector("[data-budget-left]");
  var endpoint = root.getAttribute("data-endpoint");
  var clearUrl = root.getAttribute("data-clear");
  var markIcon = (root.querySelector(".chat-mark") || {}).innerHTML || "";

  var waiting = false;

  function grow() {
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 220) + "px";
  }

  function scrollDown(smooth) {
    log.scrollTo({ top: log.scrollHeight, behavior: smooth ? "smooth" : "auto" });
  }

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  // Новая реплика сегодня: если последний разделитель дней — не «Сегодня»,
  // ставим его, чтобы вчерашний разговор не сливался с сегодняшним.
  function ensureToday() {
    var days = log.querySelectorAll(".chat-day span");
    var last = days.length ? days[days.length - 1].textContent : "";
    var today = t("today", "Сегодня");
    if (last !== today) {
      var day = el("div", "chat-day");
      day.appendChild(el("span", "", today));
      log.insertBefore(day, empty);
    }
  }

  function hideEmpty() {
    if (empty) empty.hidden = true;
    if (reset) reset.hidden = false;
  }

  function addUser(text) {
    ensureToday();
    var node = el("div", "msg msg-user");
    var body = el("div", "msg-body");
    body.appendChild(el("p", "", text));
    node.appendChild(body);
    // Время ставится, когда придёт ответ: сервер считает его в поясе
    // портала, как у реплик из истории.
    node.appendChild(el("time", "msg-time", ""));
    log.insertBefore(node, empty);
    return node;
  }

  function addBot() {
    var node = el("div", "msg msg-bot msg-pending");
    var mark = el("div", "msg-mark");
    mark.setAttribute("aria-hidden", "true");
    mark.innerHTML = markIcon;
    var main = el("div", "msg-main");
    var body = el("div", "msg-body");
    body.innerHTML = '<span class="dots" aria-hidden="true"><i></i><i></i><i></i></span>';
    body.setAttribute("aria-label", t("thinking", "Думаю…"));
    main.appendChild(body);
    node.appendChild(mark);
    node.appendChild(main);
    log.insertBefore(node, empty);
    return { node: node, main: main, body: body };
  }

  function steps(main, list) {
    if (!list || !list.length) return;
    var box = el("div", "msg-steps");
    list.forEach(function (step) {
      var chip = el("span", "trace" + (step.ok ? "" : " trace-failed"), step.title);
      chip.title = step.tool + (step.ok ? "" : " — " + t("failed", "Не получилось"));
      box.appendChild(chip);
    });
    main.insertBefore(box, main.firstChild);
  }

  function tools(main, time) {
    var bar = el("div", "msg-tools");
    bar.appendChild(el("time", "msg-time", time || ""));
    var copy = el("button", "msg-copy", t("copy", "Скопировать"));
    copy.type = "button";
    copy.setAttribute("data-copy-answer", "");
    bar.appendChild(copy);
    main.appendChild(bar);
  }

  function setBudget(budget) {
    if (!budget) return;
    if (budgetBar) budgetBar.style.width = budget.percent + "%";
    if (budgetLeft) budgetLeft.textContent = String(budget.left).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
  }

  function busy(on) {
    waiting = on;
    send.disabled = on;
    send.setAttribute("aria-busy", on ? "true" : "false");
    root.classList.toggle("is-waiting", on);
  }

  function fail(answer, user, text, message) {
    // Вопрос без ответа сервер не сохранил — убираем его и со страницы,
    // а текст возвращаем в поле: задать снова одним нажатием.
    answer.node.classList.remove("msg-pending");
    answer.node.classList.add("msg-error");
    answer.body.removeAttribute("aria-label");
    answer.body.textContent = message;
    user.remove();
    if (!input.value) { input.value = text; grow(); }
  }

  function ask(text) {
    if (waiting) return;
    text = text.trim();
    if (!text) return;
    hideEmpty();
    var user = addUser(text);
    input.value = "";
    grow();
    var answer = addBot();
    scrollDown(true);
    busy(true);

    fetch(endpoint, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ question: text }),
    })
      .then(function (response) {
        return response.json().then(function (data) { return { ok: response.ok, data: data }; },
          function () { return { ok: false, data: {} }; });
      })
      .then(function (result) {
        var data = result.data || {};
        setBudget(data.budget);
        if (!result.ok || data.error) {
          fail(answer, user, text, data.error || t("network", "Портал не ответил"));
          return;
        }
        answer.node.classList.remove("msg-pending");
        answer.body.removeAttribute("aria-label");
        answer.body.innerHTML = data.html || "";
        if (data.stopped) {
          var stop = el("p", "small muted msg-stopped", t("stopped", "Ответ прерван") + ": " + data.stopped);
          answer.body.appendChild(stop);
        }
        if (!data.text) {
          // Без текста сервер вопрос не сохранил — как и при отказе.
          user.remove();
          answer.node.classList.add("msg-error");
          return;
        }
        answer.node.setAttribute("data-text", data.text);
        steps(answer.main, data.steps);
        tools(answer.main, data.time);
        user.querySelector(".msg-time").textContent = data.time || "";
      })
      .catch(function () {
        fail(answer, user, text, t("network", "Портал не ответил"));
      })
      .then(function () {
        busy(false);
        scrollDown(true);
        input.focus();
      });
  }

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    ask(input.value);
  });

  input.addEventListener("input", grow);
  input.addEventListener("keydown", function (event) {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      ask(input.value);
    }
  });

  root.querySelectorAll("[data-example]").forEach(function (button) {
    button.addEventListener("click", function () { ask(button.textContent); });
  });

  log.addEventListener("click", function (event) {
    var button = event.target.closest("[data-copy-answer]");
    if (!button) return;
    var text = button.closest(".msg-bot").getAttribute("data-text") || "";
    var done = function () {
      button.textContent = t("copied", "Скопировано");
      button.classList.add("is-done");
      setTimeout(function () {
        button.textContent = t("copy", "Скопировать");
        button.classList.remove("is-done");
      }, 1600);
    };
    if (navigator.clipboard) navigator.clipboard.writeText(text).then(done, function () {});
  });

  if (reset) {
    reset.addEventListener("click", function () {
      if (waiting || !window.confirm(t("clear_confirm", "Очистить чат?"))) return;
      fetch(clearUrl, { method: "POST", credentials: "same-origin" }).then(function (response) {
        if (!response.ok) return;
        log.querySelectorAll(".msg, .chat-day").forEach(function (node) { node.remove(); });
        if (empty) empty.hidden = false;
        reset.hidden = true;
        input.focus();
      });
    });
  }

  grow();
  scrollDown(false);
})();
