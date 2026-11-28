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
  }

  navBtns.forEach(btn => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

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
    }
  }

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

  // Sync initial state from Python backend
  if (window.pywebview && window.pywebview.api) {
    window.pywebview.api.get_status().then(status => {
      updateOnlineState(status.online);
    }).catch(console.error);
  }
});
