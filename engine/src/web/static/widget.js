// Atlas Hub website chat bubble. A business pastes one <script> line on its own website and this file does the rest.
// It lives in a "shadow root", so the business's own styles can't break it and its styles can't break their page.
(function () {
  const script = document.currentScript;
  const business = script && script.dataset.business;
  if (!business) return;
  const origin = new URL(script.src).origin;
  const endpoint = `${origin}/api/widget/${encodeURIComponent(business)}`;

  const host = document.createElement("div");
  document.body.appendChild(host);
  const root = host.attachShadow({ mode: "open" });
  root.innerHTML = `
    <style>
      * { box-sizing: border-box; font-family: system-ui, -apple-system, "Segoe UI", sans-serif; }
      .open { position: fixed; right: 20px; bottom: 20px; width: 60px; height: 60px; border-radius: 50%; border: 0; background: #0f8a5f; color: #fff; font-size: 26px; cursor: pointer; box-shadow: 0 6px 20px rgba(0,0,0,.25); z-index: 2147483000; }
      .panel { position: fixed; right: 20px; bottom: 92px; width: min(360px, calc(100vw - 40px)); height: min(520px, calc(100vh - 120px)); background: #fff; border-radius: 16px; box-shadow: 0 12px 40px rgba(0,0,0,.25); display: none; flex-direction: column; overflow: hidden; z-index: 2147483000; }
      .panel.show { display: flex; }
      .head { background: #0f8a5f; color: #fff; padding: 14px 16px; }
      .head strong { display: block; } .head small { opacity: .85; }
      .log { flex: 1; overflow-y: auto; padding: 12px; background: #f4f6f5; display: flex; flex-direction: column; gap: 8px; }
      .b { max-width: 85%; padding: 8px 12px; border-radius: 12px; background: #fff; white-space: pre-wrap; word-wrap: break-word; font-size: 14px; line-height: 1.45; box-shadow: 0 1px 1px rgba(0,0,0,.06); }
      .me { align-self: flex-end; background: #d9fdd3; } .err { align-self: center; background: #fde8e7; color: #a12a22; font-size: 13px; }
      form { display: flex; gap: 6px; padding: 10px; border-top: 1px solid #e3e8ea; }
      input { flex: 1; padding: 10px 12px; border: 1px solid #d5dcdf; border-radius: 20px; font-size: 14px; }
      button.send { border: 0; background: #0f8a5f; color: #fff; border-radius: 50%; width: 40px; height: 40px; cursor: pointer; }
      .by { text-align: center; font-size: 11px; color: #8a9599; padding-bottom: 6px; }
    </style>
    <div class="panel" role="dialog" aria-label="Chat">
      <div class="head"><strong class="title">Chat with us</strong><small class="caption"></small></div>
      <div class="log" aria-live="polite"></div>
      <form><input placeholder="Type your question..." maxlength="1000" aria-label="Your message"><button class="send" aria-label="Send">➤</button></form>
      <div class="by">Answers by an AI assistant · Atlas Hub</div>
    </div>
    <button class="open" aria-label="Open chat">💬</button>`;

  const panel = root.querySelector(".panel");
  const log = root.querySelector(".log");
  const form = root.querySelector("form");
  const input = root.querySelector("input");
  let greeted = false;

  function add(text, cls) {
    const b = document.createElement("div");
    b.className = "b " + (cls || "");
    b.textContent = text;   // Text only, never HTML
    log.appendChild(b);
    log.scrollTop = log.scrollHeight;
  }

  root.querySelector(".open").addEventListener("click", async () => {
    panel.classList.toggle("show");
    if (!panel.classList.contains("show") || greeted) return;
    greeted = true;
    try {
      const info = await (await fetch(endpoint)).json();
      if (info.error) { add(info.error, "err"); return; }
      root.querySelector(".title").textContent = info.title;
      root.querySelector(".caption").textContent = info.caption;
      input.placeholder = info.hint;
      add("Hi! How can we help you today?");
    } catch (e) { add("The chat is not available right now.", "err"); }
    input.focus();
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const text = input.value.trim();
    if (!text) return;
    add(text, "me");
    input.value = "";
    const wait = document.createElement("div");
    wait.className = "b";
    wait.textContent = "…";
    log.appendChild(wait);
    try {
      const data = await (await fetch(endpoint, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message: text }) })).json();
      wait.remove();
      add(data.reply || data.error || "Something went wrong.", data.reply ? "" : "err");
    } catch (e) { wait.remove(); add("The chat is not available right now.", "err"); }
  });
})();
