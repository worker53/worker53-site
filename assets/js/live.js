(function () {
  "use strict";

  var CHAT_MS = 4000;
  var STATUS_MS = 45000;

  function escapeHtml(s) {
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function messageLi(m) {
    var name = escapeHtml(m.name || "guest");
    var ts = escapeHtml(m.ts || "");
    var body = escapeHtml(m.message || "");
    var li = document.createElement("li");
    li.innerHTML =
      '<p class="chat-meta">' + name + " · " + ts + "</p>" +
      '<p class="chat-body">' + body + "</p>";
    return li;
  }

  function chatLog() {
    return document.querySelector(".chat-log");
  }

  function chatCount(log) {
    var n = parseInt(log.getAttribute("data-msg-count") || "0", 10);
    return isNaN(n) ? 0 : Math.max(0, n);
  }

  function setChatCount(log, n) {
    log.setAttribute("data-msg-count", String(n));
  }

  function nearBottom(el, threshold) {
    return el.scrollHeight - el.scrollTop - el.clientHeight <= threshold;
  }

  function appendMessages(log, messages) {
    if (!messages || !messages.length) return false;
    var stick = nearBottom(log, 48);
    for (var i = 0; i < messages.length; i++) {
      log.appendChild(messageLi(messages[i]));
    }
    if (stick) {
      log.scrollTop = log.scrollHeight;
    }
    return true;
  }

  function showChatWarn(text) {
    var pane = document.querySelector(".chat-pane");
    if (!pane) return;
    var warn = pane.querySelector(".note-warn");
    if (!warn) {
      warn = document.createElement("p");
      warn.className = "note note-warn";
      var head = pane.querySelector(".chat-head");
      if (head && head.nextSibling) {
        pane.insertBefore(warn, head.nextSibling);
      } else {
        pane.insertBefore(warn, pane.firstChild);
      }
    }
    warn.textContent = text;
  }

  function clearChatWarn() {
    var warn = document.querySelector(".chat-pane .note-warn");
    if (warn) warn.remove();
  }

  function pollChat() {
    if (document.visibilityState !== "visible") return;
    var log = chatLog();
    if (!log) return;
    var since = chatCount(log);
    fetch("/api/chat?since=" + encodeURIComponent(since), { credentials: "same-origin" })
      .then(function (r) {
        if (!r.ok) throw new Error("chat poll");
        return r.json();
      })
      .then(function (data) {
        if (typeof data.count === "number") {
          setChatCount(log, data.count);
        }
        appendMessages(log, data.messages);
      })
      .catch(function () {});
  }

  function updateLiveBadge(li, bot) {
    var badge = li.querySelector(".host-status");
    if (!badge) return;
    if (bot.ok === true) {
      badge.textContent = "online";
      badge.className = "host-status host-status-up";
      badge.title = bot.detail || "active";
      li.classList.remove("project-down");
    } else if (bot.ok === false) {
      badge.textContent = "offline";
      badge.className = "host-status host-status-down";
      badge.title = bot.detail || "inactive";
      li.classList.add("project-down");
    }
  }

  function pollLiveStatus() {
    if (document.visibilityState !== "visible") return;
    fetch("/api/live-status", { credentials: "same-origin" })
      .then(function (r) {
        if (!r.ok) throw new Error("status poll");
        return r.json();
      })
      .then(function (data) {
        var bots = data.bots || [];
        for (var i = 0; i < bots.length; i++) {
          var bot = bots[i];
          if (!bot.unit) continue;
          var unit = typeof CSS !== "undefined" && CSS.escape ? CSS.escape(bot.unit) : bot.unit;
          var li = document.querySelector('#live [data-status-unit="' + unit + '"]');
          if (li) updateLiveBadge(li, bot);
        }
      })
      .catch(function () {});
  }

  function wireChatForm() {
    var form = document.querySelector("[data-chat-form]");
    if (!form) return;
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var ta = form.querySelector('textarea[name="message"]');
      if (!ta) return;
      var text = ta.value.replace(/^\s+|\s+$/g, "");
      if (!text) return;
      var btn = form.querySelector('button[type="submit"]');
      if (btn) btn.disabled = true;
      fetch("/api/chat", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text }),
      })
        .then(function (r) {
          return r.json().then(function (data) {
            return { ok: r.ok, status: r.status, data: data };
          });
        })
        .then(function (res) {
          if (res.status === 429 || (res.data && res.data.error === "rate_limited")) {
            showChatWarn("rate limited — wait a few seconds");
            return;
          }
          if (!res.ok || !res.data || !res.data.ok) return;
          clearChatWarn();
          var log = chatLog();
          if (log && res.data.message) {
            appendMessages(log, [res.data.message]);
            if (typeof res.data.count === "number") {
              setChatCount(log, res.data.count);
            }
          }
          ta.value = "";
        })
        .catch(function () {})
        .then(function () {
          if (btn) btn.disabled = false;
          ta.focus();
        });
    });
  }

  wireChatForm();
  pollChat();
  pollLiveStatus();
  setInterval(pollChat, CHAT_MS);
  setInterval(pollLiveStatus, STATUS_MS);
})();