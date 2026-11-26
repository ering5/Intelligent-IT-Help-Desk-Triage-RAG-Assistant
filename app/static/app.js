const DEMO_PRESETS = {
  vpn: {
    requester: "sarah.chen@corp.example.com",
    subject: "GlobalProtect VPN Error 691 authentication failed after password change",
    description:
      "I changed my Active Directory password 3 minutes ago and now GlobalProtect VPN fails with Error 691 authentication failed. I approved the Okta Verify prompt but cannot connect before my client demo.",
  },
  phishing: {
    requester: "david.patel@corp.example.com",
    subject: "Clicked fake payroll phishing link and entered Okta password and MFA code",
    description:
      "I received an urgent email saying my direct deposit failed, clicked the link, and entered my corporate email, password, and 6-digit Okta code before noticing the URL looked suspicious!",
  },
  bitlocker: {
    requester: "maya.lin@corp.example.com",
    subject: "Windows 11 laptop stuck on blue BitLocker recovery key screen",
    description:
      "After restarting my Dell Latitude for a BIOS firmware update, it is asking for a 48-digit BitLocker recovery key (Key ID: 7B3E91D4). Completely blocked from logging in.",
  },
  battery: {
    requester: "jordan.lee@corp.example.com",
    subject: "MacBook Pro battery is swollen and pushing trackpad up",
    description:
      "The bottom case of my corporate MacBook Pro is bulging noticeably and the trackpad no longer clicks. The chassis feels warm even when idle.",
  },
  license: {
    requester: "elena.rossi@corp.example.com",
    subject: "Request Adobe Creative Cloud All Apps license for Q4 campaign",
    description:
      "I need Adobe Illustrator and Premiere Pro to produce launch videos for our upcoming product release. My Marketing Manager has approved this request.",
  },
};

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderSimpleMarkdown(text) {
  let html = escapeHtml(text || "");
  html = html.replace(/`([^`]+)`/g, "<code>$1</code>");
  html = html.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  html = html.replace(/\*([^*]+)\*/g, "<em>$1</em>");
  return html;
}

function priorityClass(priority) {
  if (!priority) return "prio-p3";
  if (priority.startsWith("P1")) return "prio-p1";
  if (priority.startsWith("P2")) return "prio-p2";
  if (priority.startsWith("P4")) return "prio-p4";
  return "prio-p3";
}

function renderCitationsHtml(citations) {
  if (!citations || !citations.length) {
    return `<p class="muted-text">No matching KB citations above relevance threshold.</p>`;
  }
  return citations
    .map(
      (c, i) => `
      <div class="citation-card">
        <div class="citation-head">
          <span>[${i + 1}] ${escapeHtml(c.doc_title)}</span>
          <span class="badge badge-muted">Score ${(c.score * 100).toFixed(0)}%</span>
        </div>
        <div class="citation-section">${escapeHtml(c.section)} &middot; <code>${escapeHtml(c.file_name)}</code></div>
        <div class="citation-excerpt">${escapeHtml(c.excerpt)}</div>
      </div>`
    )
    .join("");
}

// Navigation
$$(".nav-item").forEach((btn) => {
  btn.addEventListener("click", () => {
    const view = btn.dataset.view;
    $$(".nav-item").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    $$(".view").forEach((v) => v.classList.remove("active"));
    $(`#view-${view}`).classList.add("active");

    if (view === "queue") loadQueue();
    if (view === "kb") {
      loadKBDocs();
      loadSystemStatus();
    }
  });
});

// Presets
$$("[data-preset]").forEach((btn) => {
  btn.addEventListener("click", () => {
    const p = DEMO_PRESETS[btn.dataset.preset];
    if (!p) return;
    $("#triage-requester").value = p.requester;
    $("#triage-subject").value = p.subject;
    $("#triage-description").value = p.description;
  });
});

$("#triage-clear-btn").addEventListener("click", () => {
  $("#triage-subject").value = "";
  $("#triage-description").value = "";
});

// Triage Submission
$("#triage-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = $("#triage-submit-btn");
  btn.disabled = true;
  btn.textContent = "Analyzing...";

  try {
    const payload = {
      requester: $("#triage-requester").value.trim(),
      subject: $("#triage-subject").value.trim(),
      description: $("#triage-description").value.trim(),
      include_rag_resolution: $("#triage-include-rag").checked,
      save_to_queue: $("#triage-save-queue").checked,
    };

    const res = await fetch("/api/triage", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || "Triage failed");
    }
    const data = await res.json();
    displayTriageResult(data);
    loadSystemStatus();
  } catch (err) {
    alert(`Error: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = "Analyze & Triage Ticket";
  }
});

function displayTriageResult(data) {
  const t = data.triage;
  $("#triage-empty").classList.add("hidden");
  $("#triage-result").classList.remove("hidden");

  $("#res-ticket-id").textContent = data.ticket_id ? `Saved: ${data.ticket_id}` : "Preview (Not Saved)";
  $("#res-latency").textContent = `${data.latency_ms} ms`;

  const prioEl = $("#res-priority");
  prioEl.textContent = t.priority;
  prioEl.className = `priority-badge ${priorityClass(t.priority)}`;

  const escBanner = $("#res-escalation-banner");
  if (t.auto_escalated) {
    escBanner.classList.remove("hidden");
    $("#res-escalation-reason").textContent = `${t.escalation_reason || "High-severity incident"} — Channel: ${t.escalation_channel}`;
  } else {
    escBanner.classList.add("hidden");
  }

  $("#res-category").textContent = t.category;
  $("#res-cat-conf").textContent = `${(t.category_confidence * 100).toFixed(1)}% confidence`;
  $("#res-team").textContent = t.team;
  $("#res-team-conf").textContent = `${(t.team_confidence * 100).toFixed(1)}% confidence`;
  $("#res-sla-resp").textContent = t.sla_first_response;
  $("#res-sla-res").textContent = `Resolve within ${t.sla_resolution}`;

  const signalsEl = $("#res-signals");
  signalsEl.innerHTML = (t.key_signals || []).length
    ? t.key_signals.map((s) => `<span class="signal-chip">${escapeHtml(s)}</span>`).join("")
    : `<span class="muted-text">General ticket vocabulary</span>`;

  const probEl = $("#res-prob-bars");
  probEl.innerHTML = (t.category_top_k || [])
    .map(
      (item) => `
      <div class="prob-row">
        <span>${escapeHtml(item.label)}</span>
        <div class="prob-track"><div class="prob-fill" style="width:${Math.max(3, item.confidence * 100)}%"></div></div>
        <span>${(item.confidence * 100).toFixed(1)}%</span>
      </div>`
    )
    .join("");

  if (data.suggested_resolution) {
    $("#res-rag-block").classList.remove("hidden");
    $("#res-llm-badge").textContent = data.llm_provider_used;
    $("#res-resolution").innerHTML = renderSimpleMarkdown(data.suggested_resolution);
    $("#res-citations-block").classList.remove("hidden");
    $("#res-citations").innerHTML = renderCitationsHtml(data.citations);
  } else {
    $("#res-rag-block").classList.add("hidden");
    $("#res-citations-block").classList.add("hidden");
  }
}

// RAG Knowledge Chat
$$("[data-rag-q]").forEach((chip) => {
  chip.addEventListener("click", () => {
    $("#rag-input").value = chip.dataset.ragQ;
    $("#rag-form").requestSubmit();
  });
});

$("#rag-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const input = $("#rag-input");
  const query = input.value.trim();
  if (!query) return;
  const topK = parseInt($("#rag-topk").value, 10) || 4;

  appendChatMessage("user", escapeHtml(query));
  input.value = "";

  const btn = $("#rag-submit-btn");
  btn.disabled = true;
  btn.textContent = "Searching...";

  try {
    const res = await fetch("/api/rag/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, top_k: topK }),
    });
    if (!res.ok) throw new Error("RAG query failed");
    const data = await res.json();

    const bodyHtml = `
      <div class="markdown-body" style="border:none;padding:0;background:transparent;">${renderSimpleMarkdown(data.answer)}</div>
      <div class="chat-meta">Provider: <strong>${escapeHtml(data.llm_provider_used)}</strong> &middot; Retrieval: ${data.retrieval_ms} ms &middot; Synthesis: ${data.generation_ms} ms</div>
      <div style="margin-top:10px;">${renderCitationsHtml(data.citations)}</div>
    `;
    appendChatMessage("assistant", bodyHtml);
  } catch (err) {
    appendChatMessage("assistant", `<p style="color:#fca5a5;">Error: ${escapeHtml(err.message)}</p>`);
  } finally {
    btn.disabled = false;
    btn.textContent = "Ask KB";
  }
});

function appendChatMessage(role, html) {
  const feed = $("#rag-chat-feed");
  const msg = document.createElement("div");
  msg.className = `chat-msg ${role}`;
  msg.innerHTML = `<div class="chat-bubble">${html}</div>`;
  feed.appendChild(msg);
  feed.scrollTop = feed.scrollHeight;
}

// Ticket Queue
async function loadQueue() {
  const params = new URLSearchParams();
  const st = $("#filter-status").value;
  const pr = $("#filter-priority").value;
  if (st) params.set("status", st);
  if (pr) params.set("priority", pr);

  const res = await fetch(`/api/tickets?${params.toString()}`);
  const tickets = await res.json();
  const tbody = $("#queue-tbody");

  if (!tickets.length) {
    tbody.innerHTML = `<tr><td colspan="6" class="empty-cell">No tickets match the current filter.</td></tr>`;
    return;
  }

  tbody.innerHTML = tickets
    .map(
      (t) => `
      <tr>
        <td>
          <strong>${escapeHtml(t.ticket_id)}</strong>
          ${t.auto_escalated ? `<div><span class="badge badge-warn">Escalated</span></div>` : ""}
        </td>
        <td>
          <div><strong>${escapeHtml(t.subject)}</strong></div>
          <div class="muted-text">${escapeHtml(t.requester)}</div>
        </td>
        <td>
          <div>${escapeHtml(t.category)}</div>
          <div class="muted-text">${escapeHtml(t.team)}</div>
        </td>
        <td>
          <span class="priority-badge ${priorityClass(t.priority)}">${escapeHtml(t.priority)}</span>
          <div class="muted-text" style="margin-top:4px;">Resp: ${escapeHtml(t.sla_first_response)}</div>
        </td>
        <td>
          <select class="status-select" data-ticket-status="${escapeHtml(t.ticket_id)}">
            ${["Open", "Escalated", "In Progress", "Resolved"]
              .map((opt) => `<option value="${opt}" ${t.status === opt ? "selected" : ""}>${opt}</option>`)
              .join("")}
          </select>
        </td>
        <td>
          <div style="display:flex;gap:6px;">
            <button class="btn btn-ghost btn-sm" data-view-ticket="${escapeHtml(t.ticket_id)}">Inspect</button>
            <button class="btn btn-danger-ghost btn-sm" data-del-ticket="${escapeHtml(t.ticket_id)}">Delete</button>
          </div>
        </td>
      </tr>`
    )
    .join("");

  $$("[data-ticket-status]").forEach((sel) => {
    sel.addEventListener("change", async () => {
      await fetch(`/api/tickets/${sel.dataset.ticketStatus}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: sel.value }),
      });
      loadSystemStatus();
    });
  });

  $$("[data-view-ticket]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const ticket = tickets.find((x) => x.ticket_id === btn.dataset.viewTicket);
      if (!ticket) return;
      $("#ticket-detail-card").classList.remove("hidden");
      $("#detail-title").textContent = `${ticket.ticket_id}: ${ticket.subject}`;
      $("#detail-meta").textContent = `${ticket.requester} | ${ticket.category} -> ${ticket.team} | ${ticket.priority} | SLA: ${ticket.sla_first_response} / ${ticket.sla_resolution}`;
      $("#detail-description").textContent = ticket.description;
      $("#detail-resolution").innerHTML = renderSimpleMarkdown(ticket.suggested_resolution || "No RAG resolution generated.");
      $("#ticket-detail-card").scrollIntoView({ behavior: "smooth" });
    });
  });

  $$("[data-del-ticket]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await fetch(`/api/tickets/${btn.dataset.delTicket}`, { method: "DELETE" });
      loadQueue();
      loadSystemStatus();
    });
  });
}

$("#filter-status").addEventListener("change", loadQueue);
$("#filter-priority").addEventListener("change", loadQueue);
$("#refresh-queue-btn").addEventListener("click", loadQueue);
$("#close-detail-btn").addEventListener("click", () => $("#ticket-detail-card").classList.add("hidden"));

// Knowledge Base Management & ML Retraining
async function loadKBDocs() {
  const res = await fetch("/api/kb/documents");
  const docs = await res.json();
  const tbody = $("#kb-docs-tbody");

  tbody.innerHTML = docs
    .map(
      (d) => `
      <tr>
        <td>
          <strong>${escapeHtml(d.title)}</strong>
          <div class="muted-text"><code>${escapeHtml(d.file_name)}</code> &middot; ${(d.size_bytes / 1024).toFixed(1)} KB</div>
        </td>
        <td>${d.chunk_count}</td>
        <td>${d.is_uploaded ? `<span class="badge badge-info">Uploaded</span>` : `<span class="badge badge-muted">Built-in SOP</span>`}</td>
        <td>
          ${
            d.is_uploaded
              ? `<button class="btn btn-danger-ghost btn-sm" data-del-kb="${escapeHtml(d.file_name)}">Remove</button>`
              : ""
          }
        </td>
      </tr>`
    )
    .join("");

  $$("[data-del-kb]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await fetch(`/api/kb/documents/${encodeURIComponent(btn.dataset.delKb)}`, { method: "DELETE" });
      loadKBDocs();
      loadSystemStatus();
    });
  });
}

$("#kb-upload-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const fileInput = $("#kb-file-input");
  if (!fileInput.files.length) return;

  const formData = new FormData();
  formData.append("file", fileInput.files[0]);

  const btn = $("#kb-upload-btn");
  btn.disabled = true;
  btn.textContent = "Indexing...";

  try {
    const res = await fetch("/api/kb/upload", { method: "POST", body: formData });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Upload failed");

    const msg = $("#kb-upload-msg");
    msg.textContent = `Indexed "${data.title}" (${data.chunk_count} chunks) into RAG store.`;
    msg.classList.remove("hidden");
    fileInput.value = "";
    loadKBDocs();
    loadSystemStatus();
  } catch (err) {
    alert(`Upload failed: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = "Upload & Index Document";
  }
});

$("#reindex-kb-btn").addEventListener("click", async () => {
  const res = await fetch("/api/kb/reindex", { method: "POST" });
  const data = await res.json();
  const msg = $("#kb-upload-msg");
  msg.textContent = `Re-indexed ${data.documents} documents (${data.chunks} chunks).`;
  msg.classList.remove("hidden");
  loadKBDocs();
  loadSystemStatus();
});

$("#retrain-btn").addEventListener("click", async () => {
  const btn = $("#retrain-btn");
  btn.disabled = true;
  btn.textContent = "Retraining...";
  try {
    const res = await fetch("/api/models/retrain", { method: "POST" });
    const data = await res.json();
    const msg = $("#retrain-msg");
    msg.textContent = `Retrained triage models on ${data.metrics.sample_count} tickets.`;
    msg.classList.remove("hidden");
    loadSystemStatus();
  } finally {
    btn.disabled = false;
    btn.textContent = "Retrain Models";
  }
});

async function loadSystemStatus() {
  try {
    const res = await fetch("/api/status");
    const s = await res.json();
    $("#llm-provider-label").textContent = s.active_llm_provider;
    $("#sidebar-kb-stats").textContent = `${s.kb_document_count} docs / ${s.kb_chunk_count} chunks`;
    $("#nav-open-count").textContent = s.open_ticket_count;

    const tasks = s.triage_metrics?.tasks || {};
    if (tasks.category) {
      $("#sidebar-model-acc").textContent = `${(tasks.category.accuracy * 100).toFixed(1)}%`;
    }

    $("#ml-meta-line").textContent = `Trained on ${s.triage_metrics.sample_count || 0} labeled tickets (${s.triage_metrics.cv_folds || 5}-fold stratified CV) | Updated: ${s.triage_metrics.trained_at || "N/A"}`;

    const grid = $("#ml-metrics-grid");
    grid.innerHTML = Object.entries(tasks)
      .map(
        ([task, stats]) => `
        <div class="ml-task-card">
          <div class="ml-task-head">
            <span>${task.toUpperCase()} CLASSIFIER</span>
            <span class="badge badge-ok">Acc ${(stats.accuracy * 100).toFixed(1)}% &middot; Macro-F1 ${(stats.macro_f1 * 100).toFixed(1)}%</span>
          </div>
          <div class="ml-class-tags">
            ${Object.entries(stats.per_class_f1 || {})
              .map(([cls, f1]) => `<span class="badge badge-muted">${escapeHtml(cls)}: ${(f1 * 100).toFixed(0)}% F1</span>`)
              .join("")}
          </div>
        </div>`
      )
      .join("");
  } catch (err) {
    $("#llm-provider-label").textContent = "Offline";
  }
}

// Initial bootstrap
loadSystemStatus();
loadKBDocs();
