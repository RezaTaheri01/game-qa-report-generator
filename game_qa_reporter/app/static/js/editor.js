/* Bug Report Generator: editor.
   The report is plain JSON: { schema_version, meta, report, settings, bugs[] }.
   Keys that start with "_" are UI-only and never saved. */
(() => {
  "use strict";

  const LOCAL_KEY = "bug_report_generator_draft_v3";
  const UI_KEY = "bug_report_generator_ui_v1";
  const PLATFORMS = ["PC (Steam)", "PC (Epic Games)", "PC (Xbox app)", "PlayStation 5", "PlayStation 4",
    "Xbox Series X|S", "Xbox One", "Nintendo Switch", "Nintendo Switch 2", "Steam Deck", "iOS", "Android",
    "macOS", "Linux", "Web browser", "Meta Quest"];
  const CONF_PRESETS = ["Confidential", "Internal use only", "Under NDA", "Do not distribute"];

  const ICONS = {
    doc: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h6"/></svg>',
    gear: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/></svg>',
    plus: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>',
    trash: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6"/></svg>',
    copy: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/></svg>',
    up: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m18 15-6-6-6 6"/></svg>',
    down: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg>',
    left: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m15 18-6-6 6-6"/></svg>',
    right: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m9 18 6-6-6-6"/></svg>',
    x: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M18 6 6 18M6 6l12 12"/></svg>',
    upload: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M17 8l-5-5-5 5M12 3v12"/></svg>',
    video: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="6" width="14" height="12" rx="2"/><path d="m22 8-6 4 6 4z"/></svg>',
    log: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 17l6-6-6-6M12 19h8"/></svg>',
    image: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-5-5L5 21"/></svg>',
    alert: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 8v4M12 16h.01"/></svg>',
    check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>',
    eye: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>',
    menu: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M4 6h16M4 12h16M4 18h16"/></svg>',
    link: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/></svg>',
  };

  let schema = null;
  let state = null;
  let ui = { view: "report", preview: true };
  let checks = [];
  let uid = 0;
  let saveTimer = null, previewTimer = null, sidebarQueued = false;
  let pendingAnchor = null;
  let dragKey = null;
  let lastDeleted = null;
  // The report file on disk (set by Open or Save as), and whether the editor has changes it doesn't.
  const files = { current: null, dialogs: true, dirty: false, busy: false };

  // ================================================================ DOM helpers
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

  function h(tag, props, ...kids) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (v == null || v === false) continue;
      if (k === "class") node.className = v;
      else if (k === "dataset") Object.assign(node.dataset, v);
      else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
      else if (v === true) node.setAttribute(k, "");
      else node.setAttribute(k, v);
    }
    for (const kid of kids.flat(Infinity)) {
      if (kid == null || kid === false) continue;
      node.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
    }
    return node;
  }

  function icon(name) {
    const s = document.createElement("span");
    s.className = "ico";
    s.innerHTML = ICONS[name] || "";
    return s;
  }

  function autosize(el) {
    if (!el || el.tagName !== "TEXTAREA") return;
    el.style.height = "auto";
    el.style.height = Math.max(el.scrollHeight + 2, 40) + "px";
  }

  // toast(message, { error, detail, action: {label, run}, actions: [...], sticky, spinner }) -> close()
  function toast(message, opts = {}) {
    const actions = [...(opts.actions || []), ...(opts.action ? [opts.action] : [])];
    const close = () => box.remove();
    const box = h("div", { class: "toast" + (opts.error ? " error" : "") + (opts.sticky ? " sticky" : ""), role: opts.error ? "alert" : "status" },
      opts.spinner && h("span", { class: "spinner" }),
      h("div", { class: "t-body" }, h("span", {}, message), opts.detail && h("span", { class: "t-detail" }, opts.detail)),
      actions.length > 0 && h("div", { class: "t-actions" },
        actions.map((a) => h("button", { type: "button", onclick: () => { a.run(); if (!a.keep) close(); } }, a.label))),
      !opts.sticky && (!!opts.error || actions.length > 0) && h("button", { type: "button", class: "t-close", title: "Dismiss", onclick: close }, icon("x")));
    $("#toasts").append(box);
    if (!opts.sticky) setTimeout(close, opts.error ? 9000 : actions.length ? 9000 : 2800);
    return close;
  }

  const today = () => {
    const d = new Date();
    return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  };
  const isMac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
  const isUrl = (s) => /^https?:\/\//i.test(s || "");
  const isData = (s) => /^data:/i.test(s || "");

  // ================================================================ schema helpers
  const items = (name) => schema.enums[name];
  const values = (name) => items(name).map((e) => e.value);
  const colorOf = (name, v) => {
    const it = items(name).find((e) => e.value.toLowerCase() === String(v || "").toLowerCase());
    return (it && it.color) || "#64748b";
  };
  function kindFor(path) {
    const p = (path || "").toLowerCase().split(/[?#]/)[0];
    if (p.startsWith("data:image")) return "image";
    if (p.startsWith("data:video")) return "video";
    if (/\.(png|jpe?g|jfif|gif|webp|bmp|tiff?|svg|ico)$/.test(p)) return "image";
    if (/\.(mp4|mov|webm|mkv|avi|m4v|wmv|flv)$/.test(p)) return "video";
    if (isUrl(p)) return /youtu|vimeo|streamable|twitch/.test(p) ? "video" : "image";
    return "log";
  }

  // ================================================================ state
  function blankBug(id) {
    return {
      _key: ++uid,
      id: id || nextBugId(), title: "",
      severity: schema.defaults.severity, priority: schema.defaults.priority,
      category: "", area: "", reproducibility: "", regression: "", last_good_build: "",
      description: "", preconditions: "", environment: "",
      steps: [""], expected: "", actual: "", workaround: "", evidence: [], notes: "",
    };
  }

  function nextBugId() {
    let prefix = "BUG-", max = 0, pad = 3;
    for (const b of (state ? state.bugs : [])) {
      const m = /^(.*?)(\d+)$/.exec(b.id || "");
      if (m) { prefix = m[1]; max = Math.max(max, parseInt(m[2], 10)); pad = Math.max(pad, m[2].length); }
    }
    return prefix + String(max + 1).padStart(pad, "0");
  }

  function hydrate(data) {
    data = data && typeof data === "object" ? data : {};
    const rep = data.report && typeof data.report === "object" ? data.report : {};
    const next = { report: {}, settings: { ...schema.settings_defaults }, bugs: [] };
    for (const key of schema.report_fields) next.report[key] = rep[key] != null ? String(rep[key]) : "";
    if (data.settings && typeof data.settings === "object") {
      for (const key of Object.keys(schema.settings_defaults)) {
        if (data.settings[key] != null) next.settings[key] = data.settings[key];
      }
    }
    state = next;
    const list = Array.isArray(data.bugs) ? data.bugs : [];
    for (const b of list) {
      if (!b || typeof b !== "object") continue;
      const bug = blankBug(b.id ? String(b.id) : "");
      for (const key of schema.bug_fields) {
        if (key === "steps" || key === "evidence") continue;
        if (b[key] != null) bug[key] = String(b[key]);
      }
      const steps = Array.isArray(b.steps) ? b.steps.map(String) : String(b.steps || "").split("\n");
      bug.steps = steps.filter((s) => s.trim()).length ? steps.filter((s) => s.trim()) : [""];
      bug.evidence = (Array.isArray(b.evidence) ? b.evidence : []).filter(Boolean).map((e) => ({
        type: e.type || kindFor(e.path), caption: e.caption || "", path: e.path || "", text: e.text || "",
      }));
      state.bugs.push(bug);
    }
  }

  function serialize() {
    const strip = (obj) => Object.fromEntries(Object.entries(obj).filter(([k]) => !k.startsWith("_")));
    return {
      schema_version: schema.schema_version,
      meta: { saved_at: new Date().toISOString(), generator: "Game Bug Report Generator" },
      report: { ...state.report },
      settings: { ...state.settings },
      bugs: state.bugs.map((b) => ({
        ...strip(b),
        steps: b.steps.map((s) => s.trim()).filter(Boolean),
        evidence: b.evidence.map(strip).filter((e) => e.path || e.text),
      })),
    };
  }

  function newReport() {
    hydrate({ report: { test_date: today() }, bugs: [] });
    state.bugs.push(blankBug("BUG-001"));
  }

  const bugByKey = (key) => state.bugs.find((b) => String(b._key) === String(key));
  const currentBug = () => (ui.view.startsWith("bug:") ? bugByKey(ui.view.slice(4)) : null);

  function completeness(bug) {
    let done = 0;
    for (const f of schema.required_bug_fields) {
      if (f === "steps" ? bug.steps.some((s) => s.trim()) : String(bug[f] || "").trim()) done++;
    }
    return [done, schema.required_bug_fields.length];
  }

  // ================================================================ persistence
  function setSaveState(kind, text) {
    const el = $("#save-state");
    el.className = "save-state " + kind;
    $(".txt", el).textContent = text;
  }

  function changed() {
    if (!files.dirty) { files.dirty = true; renderFileChip(); saveUi(); }
    setSaveState("saving", "Saving…");
    clearTimeout(saveTimer);
    saveTimer = setTimeout(saveDraft, 700);
    clearTimeout(previewTimer);
    previewTimer = setTimeout(refreshPreview, 350);
    queueSidebar();
  }

  async function saveDraft() {
    clearTimeout(saveTimer);
    const data = serialize();
    let local = false;
    try { localStorage.setItem(LOCAL_KEY, JSON.stringify(data)); local = true; } catch (_) { /* storage full or blocked */ }
    try {
      const res = await fetch("/api/draft", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
      if (!res.ok) throw new Error(res.statusText);
      const t = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
      setSaveState("saved", `Saved ${t}`);
    } catch (_) {
      setSaveState(local ? "saving" : "error", local ? "Saved in this browser only" : "Not saved: server unreachable");
    }
  }

  async function loadInitial() {
    let server = null, local = null;
    try { server = await (await fetch("/api/draft")).json(); } catch (_) { /* offline */ }
    try { local = JSON.parse(localStorage.getItem(LOCAL_KEY) || "null"); } catch (_) { /* ignore */ }
    const time = (d) => (d && d.meta && Date.parse(d.meta.saved_at)) || 0;
    const pick = [server, local].filter((d) => d && Array.isArray(d.bugs)).sort((a, b) => time(b) - time(a))[0];
    if (pick) { hydrate(pick); setSaveState("saved", "Restored your last draft"); }
    else { newReport(); setSaveState("", "New report"); }
  }

  // ================================================================ form controls
  function labelEl(text, o = {}) {
    return h("label", { for: o.id },
      text,
      o.required && h("span", { class: "req", title: "Needed for a complete report" }, "*"),
      o.optional && h("span", { class: "opt" }, "optional"));
  }

  function field(o) {
    // o: { label, obj, key, type, rows, ph, hint, required, optional, list, wide, cls, onInput, auto }
    const id = "f_" + (++uid);
    const isArea = !!o.rows;
    const control = h(isArea ? "textarea" : "input", {
      id, type: isArea ? null : o.type || "text", rows: o.rows, placeholder: o.ph || "", list: o.list,
      class: (isArea && o.auto !== false ? "auto " : "") + (o.cls || ""), spellcheck: o.type === "date" ? null : "true",
      dir: o.type === "date" ? null : "auto",
      oninput: (e) => {
        o.obj[o.key] = e.target.value;
        if (isArea && o.auto !== false) autosize(e.target);
        o.onInput && o.onInput(e.target.value);
        changed();
      },
    });
    control.value = o.obj[o.key] || "";
    return h("div", { class: "field" + (o.wide ? " wide" : ""), dataset: { field: o.key } },
      labelEl(o.label, { id, required: o.required, optional: o.optional }),
      control,
      o.hint && h("span", { class: "hint" }, o.hint));
  }

  function selectField(o) {
    const id = "f_" + (++uid);
    const opts = o.options.map((v) => (typeof v === "string" ? { value: v, label: v } : v));
    const sel = h("select", {
      id,
      onchange: (e) => { o.obj[o.key] = e.target.value; o.onInput && o.onInput(e.target.value); changed(); },
    },
    o.blank != null && h("option", { value: "" }, o.blank),
    opts.map((x) => h("option", { value: x.value }, x.label)));
    if (o.obj[o.key] && !opts.some((x) => x.value === o.obj[o.key])) sel.append(h("option", { value: o.obj[o.key] }, o.obj[o.key]));
    sel.value = o.obj[o.key] || "";
    return h("div", { class: "field" + (o.wide ? " wide" : ""), dataset: { field: o.key } },
      labelEl(o.label, { id, optional: o.optional }), sel, o.hint && h("span", { class: "hint" }, o.hint));
  }

  function segmented(o) {
    // o: { label, obj, key, enumName, onChange, options? }
    const list = o.options || items(o.enumName);
    const help = h("span", { class: "hint" });
    const setHelp = () => {
      const it = list.find((e) => e.value === o.obj[o.key]);
      help.textContent = (it && it.help) || "";
    };
    const group = h("div", { class: "seg", role: "radiogroup", "aria-label": o.label });
    for (const it of list) {
      group.append(h("button", {
        type: "button", role: "radio", "aria-checked": String(o.obj[o.key] === it.value),
        class: "seg-btn" + (o.obj[o.key] === it.value ? " on" : ""), style: `--c:${it.color || "#2563eb"}`,
        dataset: { v: it.value }, title: it.help || "",
        onclick: () => {
          o.obj[o.key] = it.value;
          for (const b of group.children) {
            const on = b.dataset.v === it.value;
            b.classList.toggle("on", on);
            b.setAttribute("aria-checked", String(on));
          }
          setHelp();
          o.onChange && o.onChange(it.value);
          changed();
        },
      }, it.color ? h("span", { class: "swatch" }) : null, it.label || it.value));
    }
    setHelp();
    return h("div", { class: "field seg-field", dataset: { field: o.key } },
      h("span", { class: "field-label" }, o.label), group, help);
  }

  function toggleField(o) {
    const input = h("input", { type: "checkbox", onchange: (e) => { o.obj[o.key] = e.target.checked; changed(); } });
    input.checked = !!o.obj[o.key];
    return h("label", { class: "toggle" }, input, h("span", { class: "track" }),
      h("span", {}, h("div", { class: "t-title" }, o.label), o.desc && h("div", { class: "t-desc" }, o.desc)));
  }

  function panel(title, sub, ...body) {
    return h("section", { class: "panel" },
      h("div", { class: "panel-head" }, h("h2", {}, title), sub && h("span", { class: "sub" }, sub)),
      h("div", { class: "panel-body" }, ...body));
  }

  // ================================================================ navigation
  function go(view, focusField) {
    ui.view = view;
    document.body.classList.remove("sidebar-open");
    renderMain();
    renderSidebar();
    $("#main").scrollTop = 0;
    const bug = currentBug();
    pendingAnchor = bug ? bug.id : view === "report" ? "top" : null;
    scrollPreview();
    if (focusField) {
      requestAnimationFrame(() => {
        const wrap = $(`#main [data-field="${focusField}"]`);
        if (!wrap) return;
        wrap.scrollIntoView({ block: "center", behavior: "smooth" });
        const ctl = wrap.querySelector("input, textarea, select, button");
        if (ctl) setTimeout(() => ctl.focus({ preventScroll: true }), 250);
        wrap.classList.remove("flash");
        void wrap.offsetWidth;
        wrap.classList.add("flash");
      });
    }
  }

  function bugIndex(bug) { return state.bugs.indexOf(bug); }

  function addBug() {
    const bug = blankBug();
    const cur = currentBug();
    const at = cur ? bugIndex(cur) + 1 : state.bugs.length;
    state.bugs.splice(at, 0, bug);
    changed();
    go("bug:" + bug._key);
    requestAnimationFrame(() => { const t = $(".title-input"); t && t.focus(); });
  }

  function duplicateBug(bug) {
    const copy = JSON.parse(JSON.stringify(bug));
    copy._key = ++uid;
    copy.id = nextBugId();
    copy.title = copy.title ? `${copy.title} (copy)` : "";
    state.bugs.splice(bugIndex(bug) + 1, 0, copy);
    changed();
    go("bug:" + copy._key);
    toast(`Duplicated as ${copy.id}`);
  }

  function deleteBug(bug) {
    const index = bugIndex(bug);
    state.bugs.splice(index, 1);
    lastDeleted = { bug, index };
    changed();
    const neighbor = state.bugs[Math.min(index, state.bugs.length - 1)];
    go(neighbor ? "bug:" + neighbor._key : "report");
    toast(`Deleted ${bug.id}`, {
      action: {
        label: "Undo",
        run: () => {
          if (!lastDeleted) return;
          state.bugs.splice(Math.min(lastDeleted.index, state.bugs.length), 0, lastDeleted.bug);
          const key = lastDeleted.bug._key;
          lastDeleted = null;
          changed();
          go("bug:" + key);
        },
      },
    });
  }

  function moveBug(bug, delta) {
    const i = bugIndex(bug), to = i + delta;
    if (to < 0 || to >= state.bugs.length) return;
    state.bugs.splice(i, 1);
    state.bugs.splice(to, 0, bug);
    changed();
    renderMain();
    renderSidebar();
  }

  // ================================================================ sidebar
  function queueSidebar() {
    if (sidebarQueued) return;
    sidebarQueued = true;
    requestAnimationFrame(() => { sidebarQueued = false; renderSidebar(); });
  }

  function renderSidebar() {
    const sb = $("#sidebar");
    const reportChecks = checks.filter((c) => c.bug == null && c.field).length;
    const r = state.report;
    $("#doc-title").textContent = (r.game_title || "Untitled report") + (r.build_version ? ` · ${r.build_version}` : "");
    updateTabTitle();

    const nav = (view, label, ico, badge) => h("button", {
      class: "nav-item" + (ui.view === view ? " active" : ""), onclick: () => go(view),
    }, icon(ico), h("span", { class: "label" }, label), badge);

    const list = h("ol", { class: "bug-list" }, state.bugs.map((bug, i) => {
      const [done, total] = completeness(bug);
      const li = h("li", {
        draggable: "true", dataset: { key: bug._key },
        ondragstart: (e) => { dragKey = bug._key; li.classList.add("dragging"); e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", bug.id); },
        ondragend: () => { dragKey = null; $$(".bug-list li").forEach((x) => x.classList.remove("dragging", "drop-before", "drop-after")); },
        ondragover: (e) => {
          if (dragKey == null || dragKey === bug._key) return;
          e.preventDefault();
          const rc = li.getBoundingClientRect(), after = e.clientY > rc.top + rc.height / 2;
          li.classList.toggle("drop-after", after); li.classList.toggle("drop-before", !after);
        },
        ondragleave: () => li.classList.remove("drop-before", "drop-after"),
        ondrop: (e) => {
          if (dragKey == null || dragKey === bug._key) return;
          e.preventDefault();
          const rc = li.getBoundingClientRect(), after = e.clientY > rc.top + rc.height / 2;
          const moving = bugByKey(dragKey);
          state.bugs.splice(bugIndex(moving), 1);
          state.bugs.splice(bugIndex(bug) + (after ? 1 : 0), 0, moving);
          dragKey = null;
          changed(); renderSidebar(); renderMain();
        },
      }, h("button", {
        class: "bug-item" + (ui.view === "bug:" + bug._key ? " active" : ""), style: `--sev:${colorOf("severity", bug.severity)}`,
        title: `${bug.id} · ${bug.severity}`, onclick: () => go("bug:" + bug._key),
      },
      h("span", { class: "sev-dot" }),
      h("span", { class: "bi-text" },
        h("div", { class: "bi-id" }, `${bug.id || "BUG"} · ${bug.severity}`),
        h("div", { class: "bi-title" + (bug.title ? "" : " empty"), dir: "auto" }, bug.title || "Untitled bug")),
      h("span", { class: "progress" + (done === total ? " done" : ""), title: `${done} of ${total} key fields filled` },
        done === total ? icon("check") : `${done}/${total}`)));
      return li;
    }));

    const top = checks.slice(0, 6);
    const checksBox = h("div", { class: "checks" },
      h("div", { class: "sb-head" }, "Checks", checks.length ? h("span", { class: "count" }, checks.length) : null),
      checks.length
        ? h("ul", {}, top.map((c) => h("li", {}, h("button", {
          onclick: () => {
            if (c.bug != null && state.bugs[c.bug]) go("bug:" + state.bugs[c.bug]._key, c.field);
            else if (c.field) go("report", c.field);
            else addBug();
          },
        }, icon("alert"), h("span", {}, c.message)))),
        checks.length > top.length && h("div", { class: "more" }, `+ ${checks.length - top.length} more`))
        : h("div", { class: "all-good" }, icon("check"), "Report is complete"));

    sb.replaceChildren(
      nav("report", "Report details", "doc", reportChecks ? h("span", { class: "badge" }, reportChecks) : null),
      nav("settings", "Look & export", "gear"),
      h("div", { class: "sb-head" }, "Bugs", h("span", { class: "count" }, state.bugs.length),
        h("button", { class: "icon-btn", title: "Add bug (Alt+N)", onclick: addBug }, icon("plus"))),
      list,
      h("button", { class: "add-bug", onclick: addBug }, icon("plus"), state.bugs.length ? "Add another bug" : "Add a bug"),
      checksBox);
  }

  // ================================================================ main views
  function renderMain() {
    const main = $("#main");
    const keepScroll = main.scrollTop;
    let view;
    if (ui.view === "settings") view = settingsView();
    else if (ui.view.startsWith("bug:") && currentBug()) view = bugView(currentBug());
    else { ui.view = "report"; view = reportView(); }
    main.replaceChildren(view);
    main.scrollTop = keepScroll;
    requestAnimationFrame(() => $$("#main textarea.auto").forEach(autosize));
  }

  function reportView() {
    const r = state.report;
    return h("div", { class: "view" },
      h("div", { class: "view-head" }, h("h1", {}, "Report details"),
        h("p", {}, "Shown at the top of the report. Fields marked * are needed for a complete report.")),
      h("datalist", { id: "platforms" }, PLATFORMS.map((p) => h("option", { value: p }))),
      panel("Game & build", null, h("div", { class: "grid" },
        field({ label: "Game title", obj: r, key: "game_title", ph: "e.g. Starfall Odyssey", required: true, wide: true }),
        field({ label: "Studio / project", obj: r, key: "studio", ph: "e.g. Nebula Forge Studios", optional: true }),
        field({ label: "Report ID", obj: r, key: "report_id", ph: "e.g. QA-2026-041", optional: true }),
        field({ label: "Build version", obj: r, key: "build_version", ph: "e.g. 0.9.4-rc2", required: true }),
        field({ label: "Branch / changelist", obj: r, key: "branch", ph: "e.g. release/0.9 (CL 48213)", optional: true }))),
      panel("Test environment", null, h("div", { class: "grid" },
        field({ label: "Platform", obj: r, key: "platform", ph: "Pick or type a platform", list: "platforms", required: true }),
        field({ label: "Operating system", obj: r, key: "os", ph: "e.g. Windows 11 23H2", optional: true }),
        field({ label: "Hardware / device", obj: r, key: "hardware", ph: "e.g. RTX 3060, 16 GB RAM, NVMe SSD", optional: true, wide: true }))),
      panel("Test session", null, h("div", { class: "grid" },
        field({ label: "Tester", obj: r, key: "tester", ph: "Your name", required: true }),
        field({ label: "Test date", obj: r, key: "test_date", type: "date" }),
        selectField({ label: "Test type", obj: r, key: "test_type", options: values("test_type"), blank: "Not specified", optional: true }),
        h("div"),
        field({ label: "Summary", obj: r, key: "summary", rows: 3, wide: true, optional: true,
          ph: "What you tested, for how long, and the overall picture in two or three sentences." }))),
      h("div", { class: "bug-foot" }, h("span"),
        state.bugs.length
          ? h("button", { class: "btn primary", onclick: () => go("bug:" + state.bugs[0]._key) }, "Go to bugs", icon("right"))
          : h("button", { class: "btn primary", onclick: addBug }, icon("plus"), "Add the first bug")));
  }

  function settingsView() {
    const s = state.settings;
    const logoBox = h("div", { class: "logo-box" }, s.logo ? h("img", { src: assetSrc(s.logo), alt: "Logo" }) : "No logo");
    const logoInput = h("input", { type: "file", accept: "image/*", hidden: true, onchange: async (e) => {
      const f = e.target.files[0]; e.target.value = "";
      if (!f) return;
      const saved = await uploadFiles([f], "branding");
      if (saved[0]) { s.logo = saved[0].path; changed(); renderMain(); }
    } });
    const conf = field({ label: "Confidentiality label", obj: s, key: "confidential", ph: "e.g. Confidential", optional: true,
      hint: "Printed in the header band and on every page footer." });
    const swatches = h("div", { class: "swatches" }, Object.entries(schema.themes).map(([key, t]) =>
      h("button", {
        type: "button", class: "swatch-btn" + (s.theme === key ? " on" : ""), title: t.label,
        onclick: () => { s.theme = key; changed(); renderMain(); },
      }, h("span", { class: "chip", style: `background:${t.dark};--a:${t.accent}` }), h("span", { class: "name" }, t.label))));

    return h("div", { class: "view" },
      h("div", { class: "view-head" }, h("h1", {}, "Look & export"),
        h("p", {}, "Applies to the preview, the PDF and the Word document.")),
      panel("Page", null,
        segmented({ label: "Paper size", obj: s, key: "paper",
          options: Object.entries(schema.papers).map(([k, p]) => ({ value: k, label: p.label })) }),
        h("div", { style: "height:16px" }),
        toggleField({ label: "Start each bug on a new page", obj: s, key: "page_break_per_bug",
          desc: "Useful when bugs are handed to different people. Off keeps the report compact." })),
      panel("Branding", null,
        h("div", { class: "field" }, h("span", { class: "field-label" }, "Color theme"), swatches),
        h("div", { style: "height:16px" }),
        h("div", { class: "field" }, h("span", { class: "field-label" }, "Studio logo ", h("span", { class: "opt" }, "optional")),
          h("div", { class: "logo-row" }, logoBox,
            h("button", { class: "btn secondary small", onclick: () => logoInput.click() }, icon("upload"), s.logo ? "Replace" : "Upload logo"),
            s.logo && h("button", { class: "btn ghost small danger", onclick: () => { s.logo = ""; changed(); renderMain(); } }, "Remove"),
            logoInput),
          h("span", { class: "hint" }, "PNG with a transparent background works best.")),
        h("div", { style: "height:16px" }),
        conf,
        h("div", { class: "chips" }, CONF_PRESETS.map((p) => h("button", {
          class: "chip-btn", onclick: () => { s.confidential = p; $("input", conf).value = p; changed(); },
        }, p)))));
  }

  function bugView(bug) {
    const i = bugIndex(bug);
    const sevColor = colorOf("severity", bug.severity);
    const refreshTitleCard = () => {
      const card = $(".title-card");
      if (!card) return;
      card.style.setProperty("--sev", colorOf("severity", bug.severity));
      $(".sev-tag", card).textContent = bug.severity;
    };

    const titleInput = h("textarea", {
      class: "title-input auto", rows: 1, dir: "auto", placeholder: "Bug title: what is broken, where",
      oninput: (e) => { bug.title = e.target.value.replace(/\n/g, " "); autosize(e.target); changed(); },
      onkeydown: (e) => { if (e.key === "Enter") { e.preventDefault(); const d = $('[data-field="description"] textarea'); d && d.focus(); } },
    });
    titleInput.value = bug.title;
    const idInput = h("input", { type: "text", class: "id-input", title: "Bug ID", oninput: (e) => { bug.id = e.target.value; changed(); } });
    idInput.value = bug.id;

    const regression = h("div", { class: "grid" });
    const drawRegression = () => {
      regression.replaceChildren(
        selectField({ label: "Regression?", obj: bug, key: "regression", optional: true, blank: "Not specified",
          options: items("regression").map((x) => ({ value: x.value, label: x.help ? `${x.value} – ${x.help}` : x.value })),
          onInput: drawRegression }),
        bug.regression === "Yes"
          ? field({ label: "Last good build", obj: bug, key: "last_good_build", ph: "e.g. 0.9.3", optional: true })
          : h("div"));
    };
    drawRegression();

    return h("div", { class: "view", onpaste: (e) => onPaste(e, bug), ondragover: (e) => onDragOver(e), ondrop: (e) => onDrop(e, bug) },
      h("div", { class: "bug-top" },
        h("button", { class: "icon-btn bordered", title: "Previous bug (Alt+↑)", disabled: i === 0, onclick: () => go("bug:" + state.bugs[i - 1]._key) }, icon("left")),
        h("button", { class: "icon-btn bordered", title: "Next bug (Alt+↓)", disabled: i === state.bugs.length - 1, onclick: () => go("bug:" + state.bugs[i + 1]._key) }, icon("right")),
        h("span", { class: "crumb" }, `Bug ${i + 1} of ${state.bugs.length}`),
        h("span", { class: "spacer" }),
        state.bugs.length > 1 && h("button", { class: "icon-btn", title: "Move up in the report", disabled: i === 0, onclick: () => moveBug(bug, -1) }, icon("up")),
        state.bugs.length > 1 && h("button", { class: "icon-btn", title: "Move down in the report", disabled: i === state.bugs.length - 1, onclick: () => moveBug(bug, 1) }, icon("down")),
        h("button", { class: "btn ghost small", onclick: () => duplicateBug(bug) }, icon("copy"), "Duplicate"),
        h("button", { class: "btn ghost small danger", onclick: () => deleteBug(bug) }, icon("trash"), "Delete")),

      h("div", { class: "title-card", style: `--sev:${sevColor}` },
        h("div", { class: "id-row" }, idInput, h("span", { class: "sev-tag" }, bug.severity)),
        h("div", { class: "field", dataset: { field: "title" } }, titleInput),
        h("div", { class: "title-hint" }, "Good titles say what and where: “Crash when fast travelling to Harbor Dock”.")),

      panel("Classification", null,
        segmented({ label: "Severity", obj: bug, key: "severity", enumName: "severity", onChange: () => { refreshTitleCard(); } }),
        segmented({ label: "Priority", obj: bug, key: "priority", enumName: "priority" }),
        h("div", { style: "height:14px" }),
        h("div", { class: "grid" },
          selectField({ label: "Category", obj: bug, key: "category", options: values("category"), blank: "Not specified", optional: true }),
          field({ label: "Reproducibility", obj: bug, key: "reproducibility", list: "repro-options", ph: "e.g. Always (10/10)", optional: true }),
          field({ label: "Affected area", obj: bug, key: "area", ph: "Level, menu, system or feature", optional: true, wide: true })),
        h("datalist", { id: "repro-options" }, values("reproducibility").map((v) => h("option", { value: v }))),
        h("div", { style: "height:14px" }),
        regression),

      panel("What happens", null, h("div", { class: "grid" },
        field({ label: "Description", obj: bug, key: "description", rows: 3, wide: true, required: true, ph: "One or two sentences about the problem and its impact." }),
        field({ label: "Preconditions", obj: bug, key: "preconditions", rows: 2, wide: true, optional: true, ph: "Save file, settings or setup needed before step 1." }),
        field({ label: "Environment", obj: bug, key: "environment", rows: 2, wide: true, optional: true, ph: "Only what differs from the report: driver, controller, network, language…" }))),

      panel("Steps to reproduce", null, stepsEditor(bug)),

      panel("Element (optional)", "UI element identified through Accessibility (AX) or OCR",
        field({ label: "Element", obj: bug, key: "element", rows: 2, wide: true, optional: true,
          ph: 'AXButton "Sign In" at {512, 340, 120×44} — or OCR: "Sign In" if AX is unavailable.',
          hint: "Include the accessibility role, visible label and screen frame when available. If AX cannot identify it, enter the OCR-detected text." })),

      panel("Result", null, h("div", { class: "results" },
        h("div", { class: "result-box expected" }, field({ label: "Expected result", obj: bug, key: "expected", rows: 3, required: true, ph: "What should happen." })),
        h("div", { class: "result-box actual" }, field({ label: "Actual result", obj: bug, key: "actual", rows: 3, required: true, ph: "What happens instead." })))),

      panel("Evidence & attachments", "Screenshots, videos, logs", evidenceEditor(bug)),

      panel("Workaround & notes", null, h("div", { class: "grid" },
        field({ label: "Workaround", obj: bug, key: "workaround", rows: 2, wide: true, optional: true, ph: "How a player can avoid or recover from it." }),
        field({ label: "Additional notes", obj: bug, key: "notes", rows: 2, wide: true, optional: true }))),

      h("div", { class: "bug-foot" },
        i > 0 ? h("button", { class: "btn secondary", onclick: () => go("bug:" + state.bugs[i - 1]._key) }, icon("left"), "Previous bug") : h("span"),
        i < state.bugs.length - 1
          ? h("button", { class: "btn secondary", onclick: () => go("bug:" + state.bugs[i + 1]._key) }, "Next bug", icon("right"))
          : h("button", { class: "btn primary", onclick: addBug }, icon("plus"), "Add another bug")));
  }

  // ---------------------------------------------------------------- steps editor
  function stepsEditor(bug) {
    const box = h("div", { class: "steps-ed", dataset: { field: "steps" } });
    const draw = (focusIdx) => {
      if (!bug.steps.length) bug.steps.push("");
      const rows = bug.steps.map((text, i) => {
        const input = h("textarea", {
          rows: 1, class: "step-input auto", dir: "auto",
          placeholder: i === 0 ? "e.g. Load the save “Chapter3_Harbor_Start”" : "Next step",
          oninput: (e) => { bug.steps[i] = e.target.value; autosize(e.target); changed(); },
          onkeydown: (e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
              e.preventDefault();
              const pos = e.target.selectionStart, val = e.target.value;
              bug.steps[i] = val.slice(0, pos).trimEnd();
              bug.steps.splice(i + 1, 0, val.slice(pos).trimStart());
              draw(i + 1); changed();
            } else if (e.key === "Backspace" && e.target.value === "" && bug.steps.length > 1) {
              e.preventDefault(); bug.steps.splice(i, 1); draw(Math.max(0, i - 1)); changed();
            } else if (e.altKey && (e.key === "ArrowUp" || e.key === "ArrowDown")) {
              e.preventDefault(); e.stopPropagation();
              const to = i + (e.key === "ArrowUp" ? -1 : 1);
              if (to >= 0 && to < bug.steps.length) { [bug.steps[i], bug.steps[to]] = [bug.steps[to], bug.steps[i]]; draw(to); changed(); }
            }
          },
          onpaste: (e) => {
            const pasted = (e.clipboardData && e.clipboardData.getData("text")) || "";
            if (!/\r?\n/.test(pasted.trim())) return;
            e.preventDefault();
            const lines = pasted.split(/\r?\n/).map((l) => l.replace(/^\s*(?:step\s*)?(\d+[.):-]|[-*\u2022])\s*/i, "").trim()).filter(Boolean);
            if (!lines.length) return;
            const replace = !bug.steps[i].trim();
            if (replace) bug.steps.splice(i, 1, ...lines); else bug.steps.splice(i + 1, 0, ...lines);
            draw(replace ? i + lines.length - 1 : i + lines.length); changed();
          },
        });
        input.value = text;
        const swap = (to) => { [bug.steps[i], bug.steps[to]] = [bug.steps[to], bug.steps[i]]; draw(to); changed(); };
        return h("div", { class: "step-row" },
          h("span", { class: "step-n" }, String(i + 1)), input,
          h("div", { class: "step-tools" },
            h("button", { type: "button", class: "icon-btn", title: "Move up (Alt+↑)", disabled: i === 0, onclick: () => swap(i - 1) }, icon("up")),
            h("button", { type: "button", class: "icon-btn", title: "Move down (Alt+↓)", disabled: i === bug.steps.length - 1, onclick: () => swap(i + 1) }, icon("down")),
            h("button", { type: "button", class: "icon-btn danger", title: "Remove step", disabled: bug.steps.length === 1 && !text,
              onclick: () => { bug.steps.splice(i, 1); draw(Math.max(0, i - 1)); changed(); } }, icon("x"))));
      });
      box.replaceChildren(...rows,
        h("div", { class: "steps-foot" },
          h("button", { type: "button", class: "btn secondary small", onclick: () => { bug.steps.push(""); draw(bug.steps.length - 1); } }, icon("plus"), "Add step"),
          h("span", { class: "hint" }, "Enter adds a step · paste a numbered list to split it into steps")));
      if (focusIdx != null) {
        const t = $$("textarea", box)[focusIdx];
        if (t && box.isConnected) { t.focus(); t.setSelectionRange(0, 0); }
      }
      requestAnimationFrame(() => $$("textarea", box).forEach(autosize));
    };
    draw();
    return box;
  }

  // ---------------------------------------------------------------- evidence editor
  function assetSrc(path) {
    if (!path) return "";
    if (isUrl(path) || isData(path)) return path;
    const clean = path.replace(/\\/g, "/").replace(/^\/+/, "");
    if (/^assets\//.test(clean)) return "/" + clean.split("/").map(encodeURIComponent).join("/");
    return "/local-file?path=" + encodeURIComponent(path);
  }

  function evidenceEditor(bug) {
    const wrap = h("div", { dataset: { field: "evidence" } });
    const picker = h("input", { type: "file", multiple: true, hidden: true,
      accept: "image/*,video/*,.log,.txt,.json,.csv,.xml,.dmp,.zip,.har",
      onchange: async (e) => { const files = [...e.target.files]; e.target.value = ""; await attach(bug, files); } });

    const linkInput = h("input", { type: "text", placeholder: "Paste a link (YouTube, Drive, image URL) or a file path on this computer" });
    const addLink = async () => {
      const value = linkInput.value.trim().replace(/^"(.*)"$/, "$1");
      if (!value) return;
      if (isUrl(value) || isData(value)) {
        bug.evidence.push({ type: kindFor(value), caption: "", path: value, text: "" });
      } else {
        try {
          const res = await fetch("/api/import-path", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ path: value }) });
          const body = await res.json();
          if (!res.ok) throw new Error(body.error || res.statusText);
          bug.evidence.push({ type: body.type, caption: "", path: body.path, text: body.text || "" });
          toast("File copied into the project");
        } catch (err) { toast("Couldn't add that file: " + err.message, { error: true }); return; }
      }
      linkInput.value = "";
      changed(); renderMain();
    };
    linkInput.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); addLink(); } });

    const cards = bug.evidence.map((ev, i) => {
      const typeSel = h("select", { title: "Attachment type", onchange: (e) => { ev.type = e.target.value; changed(); renderMain(); } },
        items("evidence_type").map((t) => h("option", { value: t.value }, t.label)));
      typeSel.value = ev.type;
      const caption = h("input", { type: "text", class: "grow", dir: "auto", placeholder: ev.type === "image" ? "Caption, e.g. Crates at the east pier" : "Caption",
        oninput: (e) => { ev.caption = e.target.value; changed(); } });
      caption.value = ev.caption || "";

      let thumb;
      if (ev.type === "image" && ev.path) {
        const img = h("img", { src: assetSrc(ev.path), alt: ev.caption || "", loading: "lazy" });
        thumb = h("div", { class: "ev-thumb", title: "Click to enlarge", onclick: () => openLightbox(assetSrc(ev.path)) },
          img, h("span", { class: "ev-type" }, "Screenshot"), h("div", { class: "broken" }, "Image not found or not supported by the browser"));
        img.addEventListener("error", () => thumb.classList.add("is-broken"));
      } else {
        const name = isData(ev.path) ? "Pasted data" : (ev.path || "").split(/[\\/]/).pop() || (ev.type === "log" ? "Log excerpt" : "No file");
        thumb = h("div", { class: "ev-thumb nofile", onclick: () => { if (isUrl(ev.path)) window.open(ev.path, "_blank", "noopener"); } },
          h("div", { class: "ph" }, icon(ev.type === "video" ? "video" : ev.type === "log" ? "log" : "image"), name),
          h("span", { class: "ev-type" }, ev.type === "video" ? "Video" : ev.type === "log" ? "Log" : "Image"));
      }

      const logText = ev.type === "log" && h("textarea", { class: "ev-log", rows: 4, dir: "ltr", placeholder: "Paste the relevant log lines (shown as a code block)",
        oninput: (e) => { ev.text = e.target.value; changed(); } });
      if (logText) logText.value = ev.text || "";

      return h("div", { class: "ev-card" + (ev.type === "log" ? " wide" : "") }, thumb,
        h("div", { class: "ev-body" },
          h("div", { class: "ev-row" }, typeSel, caption,
            h("button", { class: "icon-btn", title: "Move earlier", disabled: i === 0, onclick: () => { bug.evidence.splice(i - 1, 0, bug.evidence.splice(i, 1)[0]); changed(); renderMain(); } }, icon("left")),
            h("button", { class: "icon-btn", title: "Move later", disabled: i === bug.evidence.length - 1, onclick: () => { bug.evidence.splice(i + 1, 0, bug.evidence.splice(i, 1)[0]); changed(); renderMain(); } }, icon("right")),
            h("button", { class: "icon-btn danger", title: "Remove attachment", onclick: () => { bug.evidence.splice(i, 1); changed(); renderMain(); } }, icon("trash"))),
          logText,
          ev.path && !isData(ev.path) && h("div", { class: "ev-path", title: ev.path }, ev.path)));
    });

    const zone = h("div", { class: "dropzone", tabindex: "0", role: "button",
      onclick: () => picker.click(),
      onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); picker.click(); } },
      ondragenter: () => zone.classList.add("over"),
      ondragleave: () => zone.classList.remove("over"),
      ondrop: () => zone.classList.remove("over"),
    }, icon("upload"),
    h("div", {}, h("strong", {}, "Drop files here"), " or click to browse"),
    h("div", { class: "dz-sub" }, `Screenshots, videos and logs · paste a screenshot with ${isMac ? "Cmd" : "Ctrl"}+V anywhere on this bug`));

    wrap.append(zone, picker,
      cards.length ? h("div", { class: "ev-grid" }, cards) : null,
      h("div", { class: "link-row" }, linkInput, h("button", { class: "btn secondary", onclick: addLink }, icon("link"), "Add")),
      h("div", { class: "uploading", id: "upload-status", hidden: true }));
    return wrap;
  }

  async function uploadFiles(files, folder) {
    const fd = new FormData();
    files.forEach((f, i) => {
      const name = f.name && f.name !== "image.png" ? f.name : `pasted_${Date.now()}_${i}.${(f.type.split("/")[1] || "png").replace("jpeg", "jpg")}`;
      fd.append("files", f, name);
    });
    if (folder) fd.append("folder", folder);
    try {
      const res = await fetch("/api/upload", { method: "POST", body: fd });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(body.error || res.statusText);
      return body.files || [];
    } catch (err) {
      toast("Upload failed: " + err.message, { error: true });
      return [];
    }
  }

  async function attach(bug, files) {
    if (!files.length) return;
    const status = $("#upload-status");
    if (status) { status.hidden = false; status.replaceChildren(h("span", { class: "spinner" }), `Uploading ${files.length} file${files.length > 1 ? "s" : ""}…`); }
    const saved = await uploadFiles(files);
    for (const s of saved) bug.evidence.push({ type: s.type, caption: "", path: s.path, text: s.text || "" });
    if (saved.length) {
      changed();
      if (currentBug() === bug) renderMain();
      toast(`Attached ${saved.length} file${saved.length > 1 ? "s" : ""}`);
    } else if (status) status.hidden = true;
  }

  function onPaste(e, bug) {
    const cd = e.clipboardData;
    const files = [...((cd && cd.files) || [])];
    if (!files.length) return;
    // Office apps put a picture of the copied text on the clipboard too: keep text pastes as text.
    if (e.target.closest("input, textarea") && cd.getData("text/plain")) return;
    e.preventDefault();
    attach(bug, files);
  }
  function onDragOver(e) {
    if (e.dataTransfer && [...e.dataTransfer.types].includes("Files")) e.preventDefault();
  }
  function onDrop(e, bug) {
    if (!e.dataTransfer || !e.dataTransfer.files.length) return;
    e.preventDefault();
    attach(bug, [...e.dataTransfer.files]);
  }

  function openLightbox(src) {
    $("#lightbox-img").src = src;
    $("#dlg-image").showModal();
  }

  // ================================================================ preview
  let previewSeq = 0;
  async function refreshPreview() {
    const seq = ++previewSeq;
    const frame = $("#preview");
    try {
      const res = await fetch("/api/preview", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(serialize()) });
      if (!res.ok) throw new Error(res.statusText);
      const { html, checks: list } = await res.json();
      if (seq !== previewSeq) return;
      checks = list || [];
      queueSidebar();
      const y = frame.contentWindow ? frame.contentWindow.scrollY : 0;
      frame.onload = () => {
        if (pendingAnchor) scrollPreview();
        else frame.contentWindow.scrollTo(0, y);
      };
      frame.srcdoc = html;
      $("#pv-hint").textContent = "Updates as you type";
    } catch (err) {
      $("#pv-hint").textContent = "Preview unavailable: is the app still running?";
    }
  }

  function scrollPreview() {
    const frame = $("#preview");
    const doc = frame.contentDocument;
    if (!doc || !pendingAnchor) return;
    if (pendingAnchor === "top") frame.contentWindow.scrollTo(0, 0);
    else {
      const el = doc.getElementById(pendingAnchor);
      if (el) el.scrollIntoView({ block: "start" });
    }
    pendingAnchor = null;
  }

  function setPreview(on) {
    ui.preview = on;
    document.body.classList.toggle("with-preview", on);
    $("#btn-preview").replaceChildren(icon("eye"), on ? "Hide preview" : "Show preview");
    saveUi();
  }

  function saveUi() {
    try { localStorage.setItem(UI_KEY, JSON.stringify({ preview: ui.preview, dirty: files.dirty })); } catch (_) { /* ignore */ }
  }

  // ================================================================ export / file actions
  function download(blob, filename) {
    const a = h("a", { href: URL.createObjectURL(blob), download: filename });
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  }

  function baseName() {
    const r = state.report;
    return [r.game_title || "Bug_Report", r.build_version, r.test_date].filter(Boolean).join("_")
      .replace(/[\\/:*?"<>|]+/g, "_").replace(/\s+/g, "_").replace(/_+/g, "_").replace(/^[_.]+|[_.]+$/g, "") || "Bug_Report";
  }

  /* Save / Save as / Open.
     The server shows the operating system's own Save and Open dialogs, so the user picks the folder and
     the name, and the file is written straight there. When no dialog can be shown (another computer,
     no desktop session), the browser's own save picker or a normal download takes over. */
  const KIND = {
    pdf: { label: "PDF", ext: ".pdf", mime: "application/pdf" },
    docx: { label: "Word document", ext: ".docx", mime: "application/vnd.openxmlformats-officedocument.wordprocessingml.document" },
    json: { label: "Report file", ext: ".json", mime: "application/json" },
  };

  async function postJson(url, body) {
    const res = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
    let data = null;
    try { data = await res.json(); } catch (_) { /* not JSON */ }
    if (!res.ok) throw new Error((data && data.error) || res.statusText || "Request failed");
    return data;
  }

  function suggestedName(kind) {
    const stem = files.current ? files.current.name.replace(/\.json$/i, "") : baseName();
    return stem + KIND[kind].ext;
  }

  function busyButton(kind) {
    const btn = kind === "pdf" ? $("#btn-pdf") : kind === "docx" ? $("#btn-docx") : null;
    const original = btn ? [...btn.childNodes] : [];
    if (btn) btn.disabled = true;
    return {
      text(t) { if (btn) btn.replaceChildren(h("span", { class: "spinner" }), t); },
      done() { if (btn) { btn.disabled = false; btn.replaceChildren(...original); } },
    };
  }

  async function askPath(mode, kind) {
    if (!files.dialogs) return { status: "unavailable" };
    let closeHint = null;
    const timer = setTimeout(() => {
      closeHint = toast(mode === "save" ? "Choose where to save…" : "Choose a report to open…",
        { sticky: true, spinner: true, detail: "Can't see the window? It may be behind the browser or on the taskbar." });
    }, 1200);
    try {
      return await postJson("/api/files/pick", { mode, kind, name: suggestedName(kind) });
    } catch (err) {
      return { status: "unavailable", reason: err.message };
    } finally {
      clearTimeout(timer);
      if (closeHint) closeHint();
    }
  }

  function dialogsUnavailable(reason) {
    if (!files.dialogs) return;
    files.dialogs = false;
    toast("This system can't show a Save dialog, so the browser saves files instead.", { detail: reason || "" });
  }

  async function exportBlob(kind) {
    if (kind === "json") return new Blob([JSON.stringify(serialize(), null, 2) + "\n"], { type: KIND.json.mime });
    const res = await fetch(`/export/${kind}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(serialize()) });
    if (!res.ok) {
      let msg = res.statusText;
      try { msg = (await res.json()).error || msg; } catch (_) { /* not JSON */ }
      throw new Error(msg);
    }
    return res.blob();
  }

  async function browserSave(kind) {
    const name = suggestedName(kind);
    let handle = null;
    if (window.showSaveFilePicker && window.isSecureContext) {
      try {
        handle = await window.showSaveFilePicker({
          suggestedName: name, id: "bug-report-" + kind,
          types: [{ description: KIND[kind].label, accept: { [KIND[kind].mime]: [KIND[kind].ext] } }],
        });
      } catch (err) {
        if (err && err.name === "AbortError") return false;
        handle = null; // picker blocked: use a normal download
      }
    }
    const blob = await exportBlob(kind);
    if (handle) {
      const w = await handle.createWritable();
      await w.write(blob);
      await w.close();
      toast(`Saved ${handle.name}`);
    } else {
      download(blob, name);
      toast(`${KIND[kind].label} downloaded`, { detail: `${name} is in your browser's download folder.` });
    }
    return true;
  }

  async function saveFile(kind, opts = {}) {
    if (files.busy) return false;
    files.busy = true;
    const btn = busyButton(kind);
    try {
      await saveDraft();
      let path = null;
      if (kind === "json" && files.current && !opts.saveAs) {
        path = files.current.path;
      } else {
        btn.text("Choose where to save…");
        const pick = await askPath("save", kind);
        if (pick.status === "cancelled") return false;
        if (pick.status === "busy") { toast(pick.reason, { error: true }); return false; }
        if (pick.status === "ok") path = pick.path;
        else dialogsUnavailable(pick.reason);
      }
      btn.text(kind === "pdf" ? "Exporting PDF…" : "Exporting…");
      if (!path) return await browserSave(kind);
      const res = await postJson("/api/files/save", { kind, path, data: serialize() });
      afterSave(kind, res.file, opts.quiet);
      return true;
    } catch (err) {
      toast(err.message, { error: true });
      return false;
    } finally {
      files.busy = false;
      btn.done();
    }
  }

  function afterSave(kind, file, quiet) {
    if (kind === "json") { files.current = file; files.dirty = false; renderFileChip(); saveUi(); }
    if (quiet) { toast(`Saved to ${file.name}`); return; }
    const actions = [{ label: "Show in folder", run: () => reveal(file.path) }];
    if (kind !== "json") actions.unshift({ label: "Open", run: () => reveal(file.path, true) });
    toast(`Saved ${file.name}`, { detail: file.folder, actions });
  }

  async function reveal(path, open) {
    try { await postJson("/api/files/reveal", { path, open: !!open }); }
    catch (err) { toast(err.message, { error: true }); }
  }

  function confirmReplace(what) {
    if (!files.dirty) return true;
    const where = files.current ? `Changes to ${files.current.name} aren't saved to the file yet.` : "This report isn't saved to a file yet.";
    return confirm(`${where}\n\n${what} anyway? Press Cancel, then Ctrl+S to save first.`);
  }

  function detachFile() {
    files.current = null;
    renderFileChip();
    fetch("/api/files/close", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }).catch(() => {});
  }

  function loadReport(data, file) {
    hydrate(data);
    changed();
    go("report");
    if (file) { files.current = file; files.dirty = false; renderFileChip(); saveUi(); }
    else detachFile();
  }

  async function openFile() {
    if (files.busy) return;
    if (!confirmReplace("Open another report")) return;
    if (!files.dialogs) { $("#file-import").click(); return; }
    files.busy = true;
    try {
      const pick = await askPath("open", "json");
      if (pick.status === "cancelled") return;
      if (pick.status === "busy") { toast(pick.reason, { error: true }); return; }
      if (pick.status !== "ok") { dialogsUnavailable(pick.reason); $("#file-import").click(); return; }
      const res = await postJson("/api/files/open", { path: pick.path });
      loadReport(res.data, res.file);
      toast(`Opened ${res.file.name}`, { detail: res.file.folder });
    } catch (err) {
      toast("Couldn't open the file: " + err.message, { error: true });
    } finally {
      files.busy = false;
    }
  }

  function renderFileChip() {
    const chip = $("#file-chip");
    const f = files.current;
    if (chip) {
      chip.className = "file-chip hide-mobile" + (f ? "" : " none") + (f && files.dirty ? " dirty" : "");
      chip.replaceChildren(icon("doc"), h("span", { class: "fname" }, f ? f.name : "Not saved to a file"));
      chip.title = f
        ? `${f.path}\n${files.dirty ? "Unsaved changes: press Ctrl+S to save them." : "All changes are saved in this file."}\nClick to show it in its folder.`
        : "Only the automatic draft exists. Click to save the report to a file (Ctrl+S).";
    }
    const revealItem = $('#file-menu [data-act="reveal"]');
    if (revealItem) revealItem.hidden = !f;
    updateTabTitle();
  }

  function updateTabTitle() {
    const f = files.current;
    const name = f ? f.name : (state && state.report.game_title) || "Untitled report";
    document.title = (f && files.dirty ? "• " : "") + name + " · Bug Report Generator";
  }

  async function fileAction(act) {
    closeMenu();
    if (act === "new") {
      if (!confirmReplace("Start a new report")) return;
      if (!files.dirty && !confirm("Start a new, empty report?")) return;
      newReport(); loadReport(serialize());
    } else if (act === "open") {
      openFile();
    } else if (act === "save") {
      saveFile("json", { quiet: !!files.current });
    } else if (act === "save-as") {
      saveFile("json", { saveAs: true });
    } else if (act === "export-pdf" || act === "export-docx") {
      saveFile(act.slice(7));
    } else if (act === "reveal") {
      if (files.current) reveal(files.current.path);
    } else if (act === "example") {
      if (!confirmReplace("Load the example")) return;
      try { loadReport(await (await fetch("/api/example")).json()); }
      catch (err) { toast("Couldn't load the example: " + err.message, { error: true }); }
    } else if (act === "shortcuts") {
      $("#dlg-shortcuts").showModal();
    }
  }

  function closeMenu() {
    $("#file-menu").classList.remove("open");
    $("#btn-file").setAttribute("aria-expanded", "false");
  }

  // ================================================================ wiring
  function bindChrome() {
    $("#btn-pdf").onclick = () => saveFile("pdf");
    $("#btn-docx").onclick = () => saveFile("docx");
    $("#file-chip").onclick = () => (files.current ? reveal(files.current.path) : saveFile("json"));
    const mod = isMac ? "⌘" : "Ctrl+";
    $(".k-save").textContent = mod + "S";
    $(".k-saveas").textContent = isMac ? "⇧⌘S" : "Ctrl+Shift+S";
    $(".k-open").textContent = mod + "O";
    $(".k-pdf").textContent = mod + "P";
    $("#btn-preview").onclick = () => setPreview(!ui.preview);
    $("#btn-print").onclick = () => { const w = $("#preview").contentWindow; w && w.print(); };
    $("#btn-file").onclick = (e) => {
      e.stopPropagation();
      const open = !$("#file-menu").classList.contains("open");
      $("#file-menu").classList.toggle("open", open);
      $("#btn-file").setAttribute("aria-expanded", String(open));
    };
    $$("#file-menu [data-act]").forEach((b) => (b.onclick = () => fileAction(b.dataset.act)));
    document.addEventListener("click", (e) => { if (!e.target.closest("#file-menu")) closeMenu(); });

    $("#file-import").onchange = async (e) => {
      const file = e.target.files[0]; e.target.value = "";
      if (!file) return;
      try {
        const data = JSON.parse(await file.text());
        if (!data || typeof data !== "object" || (!data.report && !data.bugs)) throw new Error("this file isn't a bug report");
        loadReport(data);
        toast(`Opened ${file.name}`, { detail: "Opened through the browser, so Save will ask where to put it." });
      } catch (err) { toast("Couldn't open the file: " + err.message, { error: true }); }
    };

    $("#btn-sidebar").replaceChildren(icon("menu"));
    $("#btn-sidebar").onclick = () => document.body.classList.toggle("sidebar-open");
    $("#scrim").onclick = () => document.body.classList.remove("sidebar-open");
    $$(".mobile-tabs button").forEach((b) => (b.onclick = () => {
      document.body.classList.toggle("tab-preview", b.dataset.tab === "preview");
      $$(".mobile-tabs button").forEach((x) => x.classList.toggle("active", x === b));
    }));

    document.addEventListener("keydown", (e) => {
      const mod = e.ctrlKey || e.metaKey;
      if (mod && e.key.toLowerCase() === "s") { e.preventDefault(); saveFile("json", e.shiftKey ? { saveAs: true } : { quiet: !!files.current }); }
      else if (mod && !e.shiftKey && e.key.toLowerCase() === "o") { e.preventDefault(); openFile(); }
      else if (mod && e.key.toLowerCase() === "p") { e.preventDefault(); saveFile("pdf"); }
      else if (mod && e.key === ".") { e.preventDefault(); setPreview(!ui.preview); }
      else if (e.altKey && !mod && e.key.toLowerCase() === "n") { e.preventDefault(); addBug(); }
      else if (e.altKey && !mod && (e.key === "ArrowUp" || e.key === "ArrowDown")) {
        const cur = currentBug();
        const i = cur ? bugIndex(cur) : -1;
        const next = state.bugs[e.key === "ArrowUp" ? i - 1 : i + 1];
        if (next) { e.preventDefault(); go("bug:" + next._key); }
      } else if (e.key === "Escape") { closeMenu(); document.body.classList.remove("sidebar-open"); }
    });

    // Files dropped outside a bug must not navigate the browser away from the editor.
    window.addEventListener("dragover", (e) => e.preventDefault());
    window.addEventListener("drop", (e) => { if (!e.target.closest(".view")) e.preventDefault(); });
    window.addEventListener("beforeunload", () => { try { localStorage.setItem(LOCAL_KEY, JSON.stringify(serialize())); } catch (_) { /* ignore */ } });
  }

  async function boot() {
    schema = await (await fetch("/api/schema")).json();
    bindChrome();
    let pref = null;
    try { pref = JSON.parse(localStorage.getItem(UI_KEY) || "null"); } catch (_) { /* ignore */ }
    setPreview(pref ? !!pref.preview : true);
    try {
      const fs = await (await fetch("/api/files/state")).json();
      files.current = fs.current;
      files.dialogs = !!fs.dialogs;
    } catch (_) { /* older server: downloads only */ files.dialogs = false; }
    await loadInitial();
    files.dirty = !!(files.current && pref && pref.dirty);
    renderFileChip();
    renderSidebar();
    renderMain();
    refreshPreview();
  }

  boot().catch((err) => {
    document.body.innerHTML = "";
    document.body.append(h("div", { class: "empty-state" }, h("h2", {}, "The editor couldn't start"),
      h("p", {}, String(err && err.message || err)), h("p", {}, "Make sure main.py is running, then reload this page.")));
  });
})();
