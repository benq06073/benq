(function () {
  "use strict";

  var root = document.querySelector("[data-chat]");
  if (!root) {
    return;
  }

  var log = root.querySelector("[data-chat-log]");
  var form = root.querySelector("[data-chat-form]");
  var input = form ? form.querySelector("textarea[name='body']") : null;
  var statusEl = document.querySelector("[data-chat-status]");
  var conversationId = root.getAttribute("data-conversation-id");
  var userId = Number(root.getAttribute("data-user-id"));
  var socket = null;
  var retries = 0;
  var closedByAuth = false;

  if (!form || !input || !log || !("WebSocket" in window)) {
    setStatus("ارسال پیام با بارگذاری مجدد صفحه انجام می‌شود.");
    scrollToBottom();
    return;
  }

  function setStatus(text) {
    if (statusEl) {
      statusEl.textContent = text;
    }
  }

  function scrollToBottom() {
    log.scrollTop = log.scrollHeight;
  }

  function appendMessage(data) {
    var empty = log.querySelector("[data-chat-empty]");
    if (empty) {
      empty.remove();
    }

    var wrapper = document.createElement("div");
    var isMine = Number(data.sender_id) === userId;
    wrapper.className = "chat-msg " + (isMine ? "is-mine" : "is-theirs");
    wrapper.setAttribute("data-sender-id", String(data.sender_id));

    var body = document.createElement("p");
    body.className = "chat-body";
    body.textContent = data.body;

    var time = document.createElement("time");
    time.className = "chat-time";
    time.textContent = data.sender + " · " + data.created_at;

    wrapper.appendChild(body);
    wrapper.appendChild(time);
    log.appendChild(wrapper);
    scrollToBottom();
  }

  function connect() {
    var scheme = window.location.protocol === "https:" ? "wss" : "ws";
    var url = scheme + "://" + window.location.host + "/ws/messages/" + conversationId + "/";
    socket = new WebSocket(url);

    socket.onopen = function () {
      retries = 0;
      setStatus("متصل");
    };

    socket.onmessage = function (event) {
      var data;
      try {
        data = JSON.parse(event.data);
      } catch (error) {
        return;
      }
      if (data.type === "message") {
        appendMessage(data);
      } else if (data.type === "error") {
        setStatus(data.message);
      }
    };

    socket.onclose = function (event) {
      if (event.code === 4401 || event.code === 4403) {
        closedByAuth = true;
        setStatus("دسترسی به این گفتگو ندارید.");
        return;
      }
      if (retries >= 6) {
        setStatus("اتصال برقرار نشد. صفحه را دوباره بارگذاری کنید.");
        return;
      }
      var delay = Math.min(1000 * Math.pow(2, retries), 15000);
      retries += 1;
      setStatus("قطع شد؛ در حال اتصال مجدد…");
      window.setTimeout(connect, delay);
    };
  }

  form.addEventListener("submit", function (event) {
    // Without an open socket the form falls back to a normal POST.
    if (!socket || socket.readyState !== WebSocket.OPEN || closedByAuth) {
      return;
    }
    event.preventDefault();
    var text = input.value.trim();
    if (!text) {
      return;
    }
    socket.send(JSON.stringify({ body: text }));
    input.value = "";
    input.focus();
  });

  input.addEventListener("keydown", function (event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      form.requestSubmit();
    }
  });

  scrollToBottom();
  connect();
})();
