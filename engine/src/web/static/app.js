// Atlas Hub demo website: the small bits of JavaScript that make pages feel smooth.
// Every part is optional: without JavaScript, forms still work as plain forms.
document.documentElement.classList.add("js");

// Chat boxes: the home page demo, the Try page and the demo phone.
// Messages are shown with textContent, never as HTML, so nothing a user or the AI writes can run as code.
document.querySelectorAll("[data-chat]").forEach((box) => {
  const log = box.querySelector(".chat-log");
  const form = box.querySelector(".chat-form");
  const input = form.querySelector("input");
  const button = form.querySelector("button");
  let busy = false;

  function add(text, kind, tag) {
    const bubble = document.createElement("div");
    bubble.className = "bubble " + kind;
    bubble.textContent = text;
    if (tag) {
      const small = document.createElement("span");
      small.className = "tag";
      small.textContent = tag;
      bubble.appendChild(small);
      bubble.classList.add("handover");
    }
    log.appendChild(bubble);
    log.scrollTop = log.scrollHeight;
  }

  async function send(text) {
    text = text.trim();
    if (!text || busy) return;
    busy = true;
    button.disabled = true;
    add(text, "user");
    input.value = "";
    const typing = document.createElement("div");
    typing.className = "typing";
    typing.innerHTML = "<span></span><span></span><span></span>";
    log.appendChild(typing);
    log.scrollTop = log.scrollHeight;
    try {
      const response = await fetch(box.dataset.endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text }),
      });
      const data = await response.json();
      typing.remove();
      if (data.reply) add(data.reply, "bot", data.handover ? "Passed to a person" : "");
      else add(data.error || "Something went wrong.", "error");
    } catch (error) {
      typing.remove();
      add("The site could not be reached. Is it still running?", "error");
    }
    busy = false;
    button.disabled = false;
    input.focus();
  }

  form.addEventListener("submit", (event) => { event.preventDefault(); send(input.value); });
  box.querySelectorAll("[data-suggest]").forEach((b) => b.addEventListener("click", () => send(b.textContent)));
});

// Setup wizard: one step at a time, with a check of the required boxes before moving on.
const wizard = document.querySelector("[data-wizard]");
if (wizard) {
  const steps = [...wizard.querySelectorAll("[data-step]")];
  const tabs = [...wizard.querySelectorAll("[data-step-tab]")];
  const back = wizard.querySelector("[data-back]");
  const next = wizard.querySelector("[data-next]");
  const count = wizard.querySelector("[data-step-count]");
  let current = 0;
  let furthest = 0;

  function show(n) {
    current = n;
    furthest = Math.max(furthest, n);
    steps.forEach((s, i) => s.classList.toggle("active", i === n));
    tabs.forEach((t, i) => {
      t.classList.toggle("active", i === n);
      t.classList.toggle("done", i < furthest && i !== n);
    });
    back.style.visibility = n === 0 ? "hidden" : "visible";
    next.style.display = n === steps.length - 1 ? "none" : "";
    count.textContent = `Step ${n + 1} of ${steps.length}`;
    if (n === steps.length - 1) summarise();
    const first = steps[n].querySelector("input:not([type=hidden]), textarea");
    if (first && n > 0) first.focus({ preventScroll: true });
    wizard.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function stepOk(n) {
    for (const field of steps[n].querySelectorAll("[required]")) {
      if (!field.value.trim()) {
        field.focus();
        field.setCustomValidity("Please fill this in.");
        field.reportValidity();
        field.addEventListener("input", () => field.setCustomValidity(""), { once: true });
        return false;
      }
    }
    return true;
  }

  function summarise() {
    const summary = wizard.querySelector("[data-summary]");
    const value = (name) => (wizard.elements[name] ? wizard.elements[name].value.trim() : "");
    const languages = [...wizard.querySelectorAll("[name=language]:checked")].map((c) => c.value);
    if (value("other_languages")) languages.push(value("other_languages"));
    const days = [...wizard.querySelectorAll(".hours-table tr")].map((row) => {
      const day = row.querySelector("th").textContent;
      const closed = row.querySelector("[data-closed]").checked;
      const [open, close] = row.querySelectorAll("input[type=time]");
      return closed ? `${day}: closed` : open.value && close.value ? `${day}: ${open.value} to ${close.value}` : null;
    }).filter(Boolean);
    const pairs = [...wizard.querySelectorAll(".pair")].filter((p) => p.querySelector("input").value.trim()).length;
    const rows = [
      ["Business", value("name")], ["What it does", value("description")], ["Type", value("business_type")],
      ["Languages", languages.join(", ") || "English"], ["Opening hours", [...days, value("hours_notes")].filter(Boolean).join("\n")],
      ["Address", value("location")], ["Prices", value("prices")], ["Payment", value("payment")], ["Delivery and returns", value("delivery")],
      ["Takes over", value("person")], ["How to reach them", value("contact")],
      ["Strict mode", wizard.querySelector("[name=strict]:checked")?.value === "yes" ? "Yes" : "No"],
      ["Extra questions", pairs ? String(pairs) : "none"],
    ];
    summary.replaceChildren();
    for (const [label, text] of rows) {
      const dt = document.createElement("dt");
      dt.textContent = label;
      const dd = document.createElement("dd");
      dd.textContent = text || "—";
      if (!text) dd.classList.add("muted");
      summary.append(dt, dd);
    }
  }

  next.addEventListener("click", () => { if (stepOk(current)) show(current + 1); });
  back.addEventListener("click", () => show(current - 1));
  tabs.forEach((t, i) => t.addEventListener("click", () => {
    if (i <= furthest || i === current + 1 && stepOk(current)) show(i);
  }));
  // Enter moves to the next step instead of creating the business too early
  wizard.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && event.target.tagName === "INPUT" && current < steps.length - 1) {
      event.preventDefault();
      next.click();
    }
  });
  wizard.addEventListener("submit", (event) => {
    for (let i = 0; i < steps.length; i++) {
      if (!stepOk(i)) { event.preventDefault(); show(i); stepOk(i); return; }
    }
  });

  const pairs = wizard.querySelector("[data-pairs]");
  wizard.querySelector("[data-add-pair]").addEventListener("click", () => {
    const copy = pairs.querySelector(".pair").cloneNode(true);
    copy.querySelectorAll("input, textarea").forEach((f) => { f.value = ""; });
    pairs.appendChild(copy);
    copy.querySelector("input").focus();
  });

  // Start on the first step that has a problem, if the server sent the form back
  const firstError = wizard.dataset.filled ? steps.findIndex((s) => [...s.querySelectorAll("[required]")].some((f) => !f.value.trim())) : -1;
  furthest = wizard.dataset.filled ? steps.length - 1 : 0;   // A form sent back by the server: every step can be opened
  show(firstError >= 0 ? firstError : 0);
}

// Opening hours tables: grey out the times of a closed day
document.querySelectorAll("[data-closed]").forEach((box) => {
  const row = box.closest("tr");
  const update = () => row.classList.toggle("closed", box.checked);
  box.addEventListener("change", update);
  row.querySelectorAll("input[type=time]").forEach((t) => t.addEventListener("input", () => { box.checked = false; update(); }));
  update();
});

// Long actions (reading documents with the AI) show a waiting screen
document.querySelectorAll("form[data-busy]").forEach((form) => {
  form.addEventListener("submit", () => {
    const overlay = document.createElement("div");
    overlay.className = "busy";
    const inner = document.createElement("div");
    const spinner = document.createElement("div");
    spinner.className = "spinner";
    const text = document.createElement("p");
    text.textContent = form.dataset.busy;
    inner.append(spinner, text);
    overlay.appendChild(inner);
    document.body.appendChild(overlay);
  });
});

// Drop zone: highlight when a file is dragged over, and show the chosen file names
document.querySelectorAll(".dropzone").forEach((zone) => {
  const input = zone.querySelector("input[type=file]");
  const text = zone.querySelector(".dz-text");
  ["dragenter", "dragover"].forEach((e) => zone.addEventListener(e, () => zone.classList.add("over")));
  ["dragleave", "drop"].forEach((e) => zone.addEventListener(e, () => zone.classList.remove("over")));
  input.addEventListener("change", () => {
    if (input.files.length) text.textContent = "📄 " + [...input.files].map((f) => f.name).join(", ");
  });
});

// Buttons that ask "are you sure?" first
document.querySelectorAll("[data-confirm]").forEach((button) => {
  button.addEventListener("click", (event) => { if (!confirm(button.dataset.confirm)) event.preventDefault(); });
});

// Search box on the Knowledge page
document.querySelectorAll("[data-filter]").forEach((input) => {
  input.addEventListener("input", () => {
    const words = input.value.toLowerCase();
    document.querySelectorAll(input.dataset.filter).forEach((item) => {
      item.style.display = item.textContent.toLowerCase().includes(words) ? "" : "none";
    });
  });
});

// Copy button next to code
document.querySelectorAll("[data-copy-btn]").forEach((button) => {
  button.addEventListener("click", async () => {
    const code = document.querySelector("[data-copy]").textContent;
    try { await navigator.clipboard.writeText(code); button.textContent = "Copied ✓"; } catch { button.textContent = "Select and copy it"; }
  });
});
