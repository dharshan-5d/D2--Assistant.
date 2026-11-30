// D2 Desktop Assistant - UI Controller & Bridge Client

document.addEventListener("DOMContentLoaded", () => {
  // Navigation
  const navBtns = document.querySelectorAll(".nav-btn");
  const viewPanels = document.querySelectorAll(".view-panel");

  function switchView(targetViewId) {
    navBtns.forEach(btn => {
      btn.classList.toggle("active", btn.dataset.view === targetViewId);
    });
    viewPanels.forEach(panel => {
      const match = panel.id.toLowerCase() === `view${targetViewId}`;
      panel.classList.toggle("active", match);
    });

    if (targetViewId === "tools") loadTools();
    if (targetViewId === "logs") loadLogs();
    if (targetViewId === "settings") loadSettings();
  }

  navBtns.forEach(btn => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

  // Keyboard command palette (Ctrl+K)
  const paletteModal = document.getElementById("paletteModal");
  const paletteInput = document.getElementById("paletteInput");
  const paletteResults = document.getElementById("paletteResults");
  const paletteItems = [
    ["Home", "home"], ["Tools", "tools"], ["Routines", "routines"], ["Audit Log", "logs"], ["Settings", "settings"]
  ];
  function renderPalette(query = "") {
    const q = query.toLowerCase();
    const items = paletteItems.filter(item => item[0].toLowerCase().includes(q));
    paletteResults.innerHTML = items.map((item, i) => `<button class="palette-item" data-view="${item[1]}">${item[0]} <kbd>Enter</kbd></button>`).join("");
    paletteResults.querySelectorAll(".palette-item").forEach(btn => btn.addEventListener("click", () => { switchView(btn.dataset.view); paletteModal.classList.remove("active"); }));
  }
  function openPalette() { paletteModal.classList.add("active"); paletteInput.value = ""; renderPalette(); paletteInput.focus(); }
  document.getElementById("paletteTrigger")?.addEventListener("click", openPalette);
  paletteInput?.addEventListener("input", e => renderPalette(e.target.value));
  paletteInput?.addEventListener("keydown", e => { if (e.key === "Enter") paletteResults.querySelector(".palette-item")?.click(); });
  document.addEventListener("keydown", e => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openPalette(); }
    if (e.key === "Escape" && paletteModal?.classList.contains("active")) paletteModal.classList.remove("active");
  });

  async function initializeSetup() {
    if (!window.pywebview?.api) return;
    const state = await window.pywebview.api.get_setup_state();
    if (state.complete) return;
    const modal = document.getElementById("setupModal");
    modal.classList.add("active");
    document.getElementById("finishSetupBtn").addEventListener("click", async () => {
      const result = await window.pywebview.api.complete_setup(
        document.getElementById("setupTitle").value,
        document.getElementById("setupOnline").checked,
        document.getElementById("setupPassphrase").value
      );
      if (!result.ok) { alert(result.message); return; }
      modal.classList.remove("active");
      updateOnlineState(result.state.online);
    });
  }
  window.addEventListener("pywebviewready", initializeSetup);

  // Online / Offline Switch
  const onlineToggle = document.getElementById("onlineToggle");
  const settingsOnlineToggle = document.getElementById("settingsOnlineToggle");
  const chipBrain = document.getElementById("chipBrain");

  function updateOnlineState(isOnline) {
    if (onlineToggle) onlineToggle.checked = isOnline;
    if (settingsOnlineToggle) settingsOnlineToggle.checked = isOnline;
    if (chipBrain) {
      if (isOnline) {
        chipBrain.classList.add("online");
        chipBrain.querySelector(".chip-text").textContent = "Brain: Online (API Ready)";
      } else {
        chipBrain.classList.remove("online");
        chipBrain.querySelector(".chip-text").textContent = "Brain: Offline (Rules)";
      }
    }
  }

  function handleOnlineChange(e) {
    const newState = e.target.checked;
    updateOnlineState(newState);
    if (window.pywebview && window.pywebview.api) {
      window.pywebview.api.toggle_online(newState).catch(console.error);
    }
  }

  if (onlineToggle) onlineToggle.addEventListener("change", handleOnlineChange);
  if (settingsOnlineToggle) settingsOnlineToggle.addEventListener("change", handleOnlineChange);

  // Command submission & Action Feed
  const commandInput = document.getElementById("commandInput");
  const sendBtn = document.getElementById("sendBtn");
  const actionFeed = document.getElementById("actionFeed");
  const orbStage = document.getElementById("orbStage");

  function appendChatBubble(role, text) {
    const row = document.createElement("div");
    row.className = `chat-row ${role}`;
    const bubble = document.createElement("div");
    bubble.className = "chat-bubble";
    bubble.textContent = text;
    row.appendChild(bubble);
    actionFeed.appendChild(row);
    row.scrollIntoView({ behavior: "smooth" });
  }

  function appendStepCard(toolName, status, detail, args) {
    const card = document.createElement("div");
    card.className = `step-card ${status}`;
    
    let badgeClass = "badge-running";
    if (status === "done") badgeClass = "badge-done";
    if (status === "blocked") badgeClass = "badge-blocked";
    if (status === "denied") badgeClass = "badge-denied";

    card.innerHTML = `
      <div class="step-header">
        <div class="step-title-wrap">
          <strong style="color: var(--text-primary);">${toolName}</strong>
          <span class="step-status-badge ${badgeClass}">${status}</span>
        </div>
      </div>
      <div class="step-body">${detail || ""}</div>
      ${args && Object.keys(args).length > 0 ? `<div class="step-meta">Args: ${JSON.stringify(args)}</div>` : ""}
    `;
    actionFeed.appendChild(card);
    card.scrollIntoView({ behavior: "smooth" });
    return card;
  }

  // Level 2 Confirm Modal
  const confirmModal = document.getElementById("confirmModal");
  const confirmToolName = document.getElementById("confirmToolName");
  const confirmArgsJson = document.getElementById("confirmArgsJson");
  const countdownBar = document.getElementById("countdownBar");
  const countdownSeconds = document.getElementById("countdownSeconds");
  const approveBtn = document.getElementById("approveBtn");
  const denyBtn = document.getElementById("denyBtn");

  let activeConfirmActionId = null;
  let confirmTimerInterval = null;
  let remainingSeconds = 15;

  function showConfirmModal(actionId, toolName, args) {
    activeConfirmActionId = actionId;
    confirmToolName.textContent = toolName;
    confirmArgsJson.textContent = JSON.stringify(args, null, 2);
    confirmModal.classList.add("active");

    remainingSeconds = 15;
    countdownSeconds.textContent = "15s";
    countdownBar.style.width = "100%";

    if (confirmTimerInterval) clearInterval(confirmTimerInterval);

    const stepInterval = 1000;
    confirmTimerInterval = setInterval(() => {
      remainingSeconds -= 1;
      countdownSeconds.textContent = `${remainingSeconds}s`;
      const pct = Math.max(0, (remainingSeconds / 15) * 100);
      countdownBar.style.width = `${pct}%`;

      if (remainingSeconds <= 0) {
        clearInterval(confirmTimerInterval);
        resolveConfirm(false, "Auto-denied on 15s timeout");
      }
    }, stepInterval);
  }

  function hideConfirmModal() {
    confirmModal.classList.remove("active");
    if (confirmTimerInterval) {
      clearInterval(confirmTimerInterval);
      confirmTimerInterval = null;
    }
    activeConfirmActionId = null;
  }

  function resolveConfirm(approved, reason) {
    if (!activeConfirmActionId) return;
    const actionId = activeConfirmActionId;
    hideConfirmModal();

    if (window.pywebview && window.pywebview.api) {
      window.pywebview.api.confirm_action(actionId, approved).then(res => {
        if (approved && res.status === "success") {
          appendStepCard(res.tool, "done", res.message || "Executed successfully", res.args);
        } else {
          appendStepCard(res.tool, "denied", reason || res.message || "Action denied", res.args);
        }
      }).catch(err => {
        appendStepCard("Error", "blocked", String(err));
      });
    }
  }

  if (approveBtn) approveBtn.addEventListener("click", () => resolveConfirm(true));
  if (denyBtn) denyBtn.addEventListener("click", () => resolveConfirm(false, "Denied by user"));

  // Command Execution
  async function submitCommand(cmdText) {
    const text = (cmdText || commandInput.value).trim();
    if (!text) return;
    commandInput.value = "";

    // Collapse prompt chips on first interaction to give space to feed
    const promptChips = document.querySelector(".prompt-chips");
    if (promptChips) promptChips.style.display = "none";

    appendChatBubble("user", text);

    if (window.pywebview && window.pywebview.api) {
      try {
        const res = await window.pywebview.api.submit_command(text);
        
        if (res.is_unmatched) {
          appendChatBubble("assistant", res.message);
          return;
        }

        if (res.needs_confirmation) {
          showConfirmModal(res.action_id, res.tool, res.args);
          return;
        }

        if (res.allowed) {
          appendStepCard(res.tool, "done", res.message || "Action completed", res.args);
        } else {
          appendStepCard(res.tool || "Security Gate", "blocked", res.reason, res.args);
        }
      } catch (err) {
        appendStepCard("Engine Error", "blocked", String(err));
      }
    } else {
      // Mock preview mode if opened outside pywebview
      appendChatBubble("assistant", `[Preview Mode] Processed: "${text}"`);
    }
  }

  if (sendBtn) sendBtn.addEventListener("click", () => submitCommand());
  if (commandInput) {
    commandInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        submitCommand();
      }
    });
  }

  // Quick Prompt Pills
  document.querySelectorAll(".prompt-pill").forEach(pill => {
    pill.addEventListener("click", () => {
      submitCommand(pill.dataset.cmd);
    });
  });

  // Emergency STOP Hotkey & Button
  const stopBtn = document.getElementById("stopBtn");

  function triggerEmergencyStop() {
    hideConfirmModal();
    appendStepCard("EMERGENCY STOP", "denied", "All actions and speech cancelled immediately by user.");
    
    if (window.pywebview && window.pywebview.api) {
      window.pywebview.api.emergency_stop().catch(console.error);
    }
  }

  if (stopBtn) stopBtn.addEventListener("click", triggerEmergencyStop);

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      triggerEmergencyStop();
    }
  });

  // Mic push to talk simulation
  const micBtn = document.getElementById("micBtn");
  const chipMic = document.getElementById("chipMic");
  if (micBtn) {
    micBtn.addEventListener("click", () => {
      const isListening = micBtn.classList.toggle("listening");
      if (chipMic) {
        chipMic.classList.toggle("active", isListening);
        chipMic.querySelector(".chip-text").textContent = isListening ? "Mic: Listening..." : "Mic: Idle";
      }
    });
  }

  // Theme selection
  document.querySelectorAll(".segment-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".segment-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      const theme = btn.dataset.theme;
      document.body.classList.toggle("theme-light", theme === "light");
      document.body.classList.toggle("theme-dark", theme === "dark");
    });
  });

  // Load Tools View
  async function loadTools() {
    const grid = document.getElementById("toolsGrid");
    if (!grid) return;
    grid.innerHTML = '<p style="color: var(--text-muted)">Loading tools...</p>';

    if (window.pywebview && window.pywebview.api) {
      try {
        const tools = await window.pywebview.api.get_tools();
        grid.innerHTML = "";
        tools.forEach(t => {
          const card = document.createElement("div");
          card.className = "tool-card";
          
          let levelClass = "badge-l0";
          if (t.level === "L1") levelClass = "badge-l1";
          if (t.level === "L2") levelClass = "badge-l2";

          card.innerHTML = `
            <div class="tool-badge-row">
              <span class="badge ${levelClass}">${t.level}</span>
              <span class="badge ${t.offline_ok ? "badge-l0" : "badge-l1"}">${t.offline_ok ? "Offline OK" : "Needs Net"}</span>
            </div>
            <strong style="font-size: 15px; color: var(--text-primary);">${t.name}</strong>
            <p style="font-size: 13px; color: var(--text-secondary);">${t.description}</p>
          `;
          grid.appendChild(card);
        });
      } catch (err) {
        grid.innerHTML = `<p style="color: var(--danger)">Failed to load tools: ${err}</p>`;
      }
      loadCapabilityReport();
    }
  }

  async function loadCapabilityReport() {
    const body = document.getElementById("capabilityTableBody");
    if (!body || !window.pywebview || !window.pywebview.api) return;
    const report = await window.pywebview.api.get_capability_report();
    body.innerHTML = report.map(r => `<tr><td>${r.name}</td><td>${r.level}</td><td>${r.offline_ok ? "yes" : "no"}</td><td>${r.status}</td></tr>`).join("");
  }
  const refreshCapabilityBtn = document.getElementById("refreshCapabilityBtn");
  if (refreshCapabilityBtn) refreshCapabilityBtn.addEventListener("click", loadCapabilityReport);

  // Load Logs View
  async function loadLogs() {
    const tbody = document.getElementById("logsTableBody");
    if (!tbody) return;
    tbody.innerHTML = '<tr><td colspan="5" style="text-align: center; color: var(--text-muted);">Loading logs...</td></tr>';

    if (window.pywebview && window.pywebview.api) {
      try {
        const logs = await window.pywebview.api.get_audit_logs();
        tbody.innerHTML = "";
        if (logs.length === 0) {
          tbody.innerHTML = '<tr><td colspan="5" style="text-align: center; color: var(--text-muted);">No logs recorded yet.</td></tr>';
          return;
        }
        logs.forEach(l => {
          const tr = document.createElement("tr");
          tr.innerHTML = `
            <td>${l.timestamp.split("T")[1].substring(0, 8)}</td>
            <td>Layer ${l.layer_matched || "-"}</td>
            <td><strong>${l.tool}</strong></td>
            <td><span class="badge ${l.status === "success" ? "badge-l0" : "badge-l2"}">${l.status}</span></td>
            <td><code>${JSON.stringify(l.arguments)}</code></td>
          `;
          tbody.appendChild(tr);
        });
      } catch (err) {
        tbody.innerHTML = `<tr><td colspan="5" style="color: var(--danger)">Failed to load logs: ${err}</td></tr>`;
      }
    }
  }

  const refreshLogsBtn = document.getElementById("refreshLogsBtn");
  if (refreshLogsBtn) refreshLogsBtn.addEventListener("click", loadLogs);

  // --------------------------------------------------------------------------
  // Settings Management (AI, Blocklist, Tool Toggles, Aliases)
  // --------------------------------------------------------------------------
  let currentBlocklist = {};
  let activeBlocklistCategory = "processes";

  async function loadSettings() {
    loadBrainSettings();
    loadVoiceSettings();
    loadBlocklist();
    loadToolToggles();
    loadAliases();
  }

  async function loadBrainSettings() {
    if (!window.pywebview || !window.pywebview.api) return;
    try {
      const s = await window.pywebview.api.get_brain_settings();
      const sel = document.getElementById("brainProviderSelect");
      if (sel) sel.value = s.provider || "groq";

      const urlInput = document.getElementById("brainBaseUrlInput");
      if (urlInput) urlInput.value = s.base_url || "";

      const modelInput = document.getElementById("brainModelInput");
      if (modelInput) modelInput.value = s.model || "";

      const keyInput = document.getElementById("brainApiKeyInput");
      if (keyInput) {
        keyInput.value = s.masked_key || "";
        keyInput.placeholder = s.has_key ? "Saved, leave empty to keep" : "Enter API key";
      }

      const reqBadge = document.getElementById("requestsCountBadge");
      if (reqBadge) reqBadge.textContent = `${s.requests_count || 0} requests`;
    } catch (e) {
      console.error("Failed to load brain settings:", e);
    }
  }

  // Provider preset selection
  const brainProviderSelect = document.getElementById("brainProviderSelect");
  if (brainProviderSelect) {
    brainProviderSelect.addEventListener("change", (e) => {
      const p = e.target.value;
      const urlInput = document.getElementById("brainBaseUrlInput");
      const modelInput = document.getElementById("brainModelInput");
      if (p === "groq") {
        if (urlInput) urlInput.value = "https://api.groq.com/openai/v1";
        if (modelInput) modelInput.value = "llama-3.3-70b-versatile";
      } else if (p === "openai") {
        if (urlInput) urlInput.value = "https://api.openai.com/v1";
        if (modelInput) modelInput.value = "gpt-4o-mini";
      }
    });
  }

  // Save AI Settings
  const saveBrainSettingsBtn = document.getElementById("saveBrainSettingsBtn");
  if (saveBrainSettingsBtn) {
    saveBrainSettingsBtn.addEventListener("click", async () => {
      if (!window.pywebview || !window.pywebview.api) return;
      const p = document.getElementById("brainProviderSelect").value;
      const u = document.getElementById("brainBaseUrlInput").value;
      const m = document.getElementById("brainModelInput").value;
      const k = document.getElementById("brainApiKeyInput").value;

      try {
        await window.pywebview.api.save_brain_settings(p, u, m, k);
        showFeedback("Settings saved successfully.", "success");
        loadBrainSettings();
      } catch (err) {
        showFeedback(`Failed to save: ${err}`, "error");
      }
    });
  }

  // Test Connection
  const testBrainConnectionBtn = document.getElementById("testBrainConnectionBtn");
  if (testBrainConnectionBtn) {
    testBrainConnectionBtn.addEventListener("click", async () => {
      if (!window.pywebview || !window.pywebview.api) return;
      showFeedback("Testing connection...", "success");
      try {
        const res = await window.pywebview.api.test_brain_connection();
        if (res.ok) {
          showFeedback(`Connected to ${res.model || "provider"} (${res.latency_ms}ms)!`, "success");
        } else {
          showFeedback(`Connection failed: ${res.error}`, "error");
        }
      } catch (err) {
        showFeedback(`Test failed: ${err}`, "error");
      }
    });
  }

  // Delete API Key
  const deleteApiKeyBtn = document.getElementById("deleteApiKeyBtn");
  if (deleteApiKeyBtn) {
    deleteApiKeyBtn.addEventListener("click", async () => {
      if (!window.pywebview || !window.pywebview.api) return;
      try {
        await window.pywebview.api.remove_api_key();
        showFeedback("API key removed from Windows Credential Manager.", "success");
        loadBrainSettings();
      } catch (err) {
        showFeedback(`Delete failed: ${err}`, "error");
      }
    });
  }

  // Toggle API Key visibility
  const toggleApiKeyVisibilityBtn = document.getElementById("toggleApiKeyVisibilityBtn");
  const brainApiKeyInput = document.getElementById("brainApiKeyInput");
  if (toggleApiKeyVisibilityBtn && brainApiKeyInput) {
    toggleApiKeyVisibilityBtn.addEventListener("click", () => {
      const isPwd = brainApiKeyInput.type === "password";
      brainApiKeyInput.type = isPwd ? "text" : "password";
      toggleApiKeyVisibilityBtn.textContent = isPwd ? "Hide" : "Show";
    });
  }

  function showFeedback(msg, type) {
    const el = document.getElementById("testConnectionFeedback");
    if (!el) return;
    el.className = `feedback-banner ${type}`;
    el.textContent = msg;
    el.style.display = "block";
    setTimeout(() => { el.style.display = "none"; }, 5000);
  }

  // Blocklist Editor
  async function loadBlocklist() {
    if (!window.pywebview || !window.pywebview.api) return;
    try {
      currentBlocklist = await window.pywebview.api.get_blocklist();
      renderBlocklistChips();
    } catch (e) {
      console.error("Failed to load blocklist:", e);
    }
  }

  function renderBlocklistChips() {
    const container = document.getElementById("blocklistChips");
    if (!container) return;
    container.innerHTML = "";

    const items = currentBlocklist[activeBlocklistCategory] || [];
    if (items.length === 0) {
      container.innerHTML = '<span style="color: var(--text-muted); font-size: 12px;">No items in this category.</span>';
      return;
    }

    items.forEach(item => {
      const chip = document.createElement("span");
      chip.className = "blocklist-chip";
      chip.innerHTML = `
        <span>${item}</span>
        <button class="chip-remove-btn" title="Remove">&times;</button>
      `;
      chip.querySelector(".chip-remove-btn").addEventListener("click", async () => {
        if (window.pywebview && window.pywebview.api) {
          const res = await window.pywebview.api.update_blocklist(activeBlocklistCategory, item, "remove");
          if (res.ok) {
            currentBlocklist = res.blocklist;
            renderBlocklistChips();
          }
        }
      });
      container.appendChild(chip);
    });
  }

  // Category switch
  const blocklistCategoryControl = document.getElementById("blocklistCategoryControl");
  if (blocklistCategoryControl) {
    blocklistCategoryControl.querySelectorAll(".segment-btn").forEach(btn => {
      btn.addEventListener("click", () => {
        blocklistCategoryControl.querySelectorAll(".segment-btn").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        activeBlocklistCategory = btn.dataset.cat;
        renderBlocklistChips();
      });
    });
  }

  // Add blocklist item
  const addBlocklistItemBtn = document.getElementById("addBlocklistItemBtn");
  const newBlocklistItemInput = document.getElementById("newBlocklistItemInput");
  if (addBlocklistItemBtn && newBlocklistItemInput) {
    addBlocklistItemBtn.addEventListener("click", async () => {
      const val = newBlocklistItemInput.value.trim();
      if (!val) return;
      newBlocklistItemInput.value = "";
      if (window.pywebview && window.pywebview.api) {
        const res = await window.pywebview.api.update_blocklist(activeBlocklistCategory, val, "add");
        if (res.ok) {
          currentBlocklist = res.blocklist;
          renderBlocklistChips();
        }
      }
    });
  }

  // Tool Toggles
  async function loadToolToggles() {
    const list = document.getElementById("toolTogglesList");
    if (!list || !window.pywebview || !window.pywebview.api) return;
    try {
      const tools = await window.pywebview.api.get_tools();
      list.innerHTML = "";
      tools.forEach(t => {
        const item = document.createElement("div");
        item.className = "tool-toggle-item";
        item.innerHTML = `
          <div>
            <strong style="color: var(--text-primary); font-size: 13px;">${t.name}</strong>
            <span class="badge ${t.level === 'L2' ? 'badge-l2' : (t.level === 'L1' ? 'badge-l1' : 'badge-l0')}" style="margin-left: 6px;">${t.level}</span>
            <div style="font-size: 11px; color: var(--text-muted);">${t.description}</div>
          </div>
          <label class="toggle-switch">
            <input type="checkbox" class="tool-toggle-input" data-tool="${t.name}" ${t.enabled ? 'checked' : ''}>
            <span class="toggle-slider"></span>
          </label>
        `;
        item.querySelector(".tool-toggle-input").addEventListener("change", async (e) => {
          await window.pywebview.api.toggle_tool(t.name, e.target.checked);
        });
        list.appendChild(item);
      });
    } catch (e) {
      console.error("Failed to load tool toggles:", e);
    }
  }

  // Shorthand Aliases Table
  async function loadAliases() {
    const tbody = document.getElementById("aliasesTableBody");
    if (!tbody || !window.pywebview || !window.pywebview.api) return;
    try {
      const aliases = await window.pywebview.api.get_aliases();
      tbody.innerHTML = "";
      Object.entries(aliases).forEach(([kw, val]) => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
          <td><code>${kw}</code></td>
          <td><strong>${val.tool}</strong></td>
          <td><code>${JSON.stringify(val.args || {})}</code></td>
          <td><button class="btn btn-danger btn-sm delete-alias-btn" data-kw="${kw}">Delete</button></td>
        `;
        tr.querySelector(".delete-alias-btn").addEventListener("click", async () => {
          await window.pywebview.api.update_alias(kw, "", {}, "remove");
          loadAliases();
        });
        tbody.appendChild(tr);
      });
    } catch (e) {
      console.error("Failed to load aliases:", e);
    }
  }

  const addAliasBtn = document.getElementById("addAliasBtn");
  if (addAliasBtn) {
    addAliasBtn.addEventListener("click", async () => {
      const kw = document.getElementById("newAliasKeyword").value.trim();
      const tool = document.getElementById("newAliasTool").value.trim();
      const argsRaw = document.getElementById("newAliasArgs").value.trim();

      if (!kw || !tool) return;
      let args = {};
      if (argsRaw) {
        try { args = JSON.parse(argsRaw); } catch { args = {}; }
      }

      if (window.pywebview && window.pywebview.api) {
        await window.pywebview.api.update_alias(kw, tool, args, "add");
        document.getElementById("newAliasKeyword").value = "";
        document.getElementById("newAliasTool").value = "";
        document.getElementById("newAliasArgs").value = "";
        loadAliases();
      }
    });
  }

  // Save Assistant Preferences
  const saveAssistantPreferencesBtn = document.getElementById("saveAssistantPreferencesBtn");
  if (saveAssistantPreferencesBtn) {
    saveAssistantPreferencesBtn.addEventListener("click", async () => {
      if (!window.pywebview || !window.pywebview.api) return;
      const title = document.getElementById("settingsUserTitle").value;
      const butler = document.getElementById("settingsButlerToggle").checked;
      await window.pywebview.api.save_assistant_settings(title, butler);
      const greeting = document.getElementById("greetingText");
      if (greeting) greeting.textContent = `Good evening, ${title || 'sir'}.`;
    });
  }

  // --------------------------------------------------------------------------
  // Voice Output & Synthesis Management (Phase 5)
  // --------------------------------------------------------------------------
  async function loadVoiceSettings() {
    if (!window.pywebview || !window.pywebview.api) return;
    try {
      const v = await window.pywebview.api.get_voice_settings();
      const sel = document.getElementById("voiceSelect");
      if (sel) {
        sel.innerHTML = "";
        (v.installed_voices || []).forEach(iv => {
          const opt = document.createElement("option");
          opt.value = iv.name;
          opt.textContent = `${iv.name} (${iv.culture})`;
          if (iv.name === v.selected_voice) opt.selected = true;
          sel.appendChild(opt);
        });
        (v.custom_voices || []).forEach(cv => {
          const opt = document.createElement("option");
          opt.value = cv.name;
          opt.textContent = `[Piper Custom] ${cv.name}`;
          if (cv.name === v.selected_voice) opt.selected = true;
          sel.appendChild(opt);
        });
      }

      const speedR = document.getElementById("voiceSpeedRange");
      if (speedR) {
        speedR.value = v.speed || 1.0;
        const spdLbl = document.getElementById("voiceSpeedLabel");
        if (spdLbl) spdLbl.textContent = `${v.speed}x`;
      }
      const pitchR = document.getElementById("voicePitchRange");
      if (pitchR) {
        pitchR.value = v.pitch || 1.0;
        const ptcLbl = document.getElementById("voicePitchLabel");
        if (ptcLbl) ptcLbl.textContent = `${v.pitch}`;
      }
      const volR = document.getElementById("voiceVolumeRange");
      if (volR) {
        volR.value = v.volume || 90;
        const volLbl = document.getElementById("voiceVolumeLabel");
        if (volLbl) volLbl.textContent = `${v.volume}%`;
      }

      renderCustomVoicesList(v.custom_voices || []);
    } catch (e) {
      console.error("Failed to load voice settings:", e);
    }
  }

  // Slider change events
  const speedRange = document.getElementById("voiceSpeedRange");
  if (speedRange) speedRange.addEventListener("input", (e) => {
    const spdLbl = document.getElementById("voiceSpeedLabel");
    if (spdLbl) spdLbl.textContent = `${e.target.value}x`;
  });
  const pitchRange = document.getElementById("voicePitchRange");
  if (pitchRange) pitchRange.addEventListener("input", (e) => {
    const ptcLbl = document.getElementById("voicePitchLabel");
    if (ptcLbl) ptcLbl.textContent = `${e.target.value}`;
  });
  const volRange = document.getElementById("voiceVolumeRange");
  if (volRange) volRange.addEventListener("input", (e) => {
    const volLbl = document.getElementById("voiceVolumeLabel");
    if (volLbl) volLbl.textContent = `${e.target.value}%`;
  });

  // Save Voice Settings
  const saveVoiceSettingsBtn = document.getElementById("saveVoiceSettingsBtn");
  if (saveVoiceSettingsBtn) {
    saveVoiceSettingsBtn.addEventListener("click", async () => {
      if (!window.pywebview || !window.pywebview.api) return;
      const vName = document.getElementById("voiceSelect").value;
      const spd = parseFloat(document.getElementById("voiceSpeedRange").value);
      const ptc = parseFloat(document.getElementById("voicePitchRange").value);
      const vol = parseInt(document.getElementById("voiceVolumeRange").value, 10);
      await window.pywebview.api.save_voice_settings(vName, spd, ptc, vol);
      showFeedback("Voice preferences saved.", "success");
    });
  }

  // Preview Voice
  const previewVoiceBtn = document.getElementById("previewVoiceBtn");
  if (previewVoiceBtn) {
    previewVoiceBtn.addEventListener("click", async () => {
      if (!window.pywebview || !window.pywebview.api) return;
      setMicState("speaking");
      await window.pywebview.api.test_voice("Good evening, sir. D2 is at your service.");
      setTimeout(() => setMicState("idle"), 2500);
    });
  }

  function setMicState(state) {
    const mic = document.getElementById("micBtn");
    const chip = document.getElementById("chipMic");
    if (!mic) return;

    mic.classList.remove("listening", "thinking", "speaking");
    if (chip) chip.classList.remove("active");

    if (state === "listening") {
      mic.classList.add("listening");
      if (chip) {
        chip.classList.add("active");
        chip.querySelector(".chip-text").textContent = "Mic: Listening...";
      }
    } else if (state === "thinking") {
      mic.classList.add("thinking");
      if (chip) chip.querySelector(".chip-text").textContent = "Brain: Thinking...";
    } else if (state === "speaking") {
      mic.classList.add("speaking");
      if (chip) chip.querySelector(".chip-text").textContent = "Voice: Speaking...";
    } else {
      if (chip) chip.querySelector(".chip-text").textContent = "Mic: Idle";
    }
  }

  function renderCustomVoicesList(voices) {
    const container = document.getElementById("customVoicesList");
    if (!container) return;
    if (voices.length === 0) {
      container.innerHTML = '<span style="color: var(--text-muted); font-size: 11px;">No custom Piper models imported.</span>';
      return;
    }
    container.innerHTML = "";
    voices.forEach(v => {
      const item = document.createElement("div");
      item.className = "tool-toggle-item";
      item.innerHTML = `
        <span style="font-size: 12px; color: var(--text-primary);">${v.name}</span>
        <button class="btn btn-danger btn-sm delete-voice-btn">Delete</button>
      `;
      item.querySelector(".delete-voice-btn").addEventListener("click", async () => {
        if (window.pywebview && window.pywebview.api) {
          await window.pywebview.api.delete_voice_file(v.name);
          loadVoiceSettings();
        }
      });
      container.appendChild(item);
    });
  }

  // Import Custom Voice
  const importVoiceBtn = document.getElementById("importVoiceBtn");
  if (importVoiceBtn) {
    importVoiceBtn.addEventListener("click", async () => {
      const onnx = document.getElementById("piperOnnxInput").value.trim();
      const json = document.getElementById("piperJsonInput").value.trim();
      if (!onnx) return;
      if (window.pywebview && window.pywebview.api) {
        await window.pywebview.api.import_voice_file(onnx, json || null);
        document.getElementById("piperOnnxInput").value = "";
        document.getElementById("piperJsonInput").value = "";
        loadVoiceSettings();
      }
    });
  }

  // Sync initial state from Python backend
  if (window.pywebview && window.pywebview.api) {
    window.pywebview.api.get_status().then(status => {
      updateOnlineState(status.online);
    }).catch(console.error);
  }
});
