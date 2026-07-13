(() => {
  const state = window.__DASHBOARD_STATE__ || {};
  const selected = new Set();

  const selectAll = document.getElementById("selectAll");
  const rowChecks = Array.from(document.querySelectorAll(".row-check"));
  const syncAllBtn = document.getElementById("syncAllBtn");
  const syncSelectedBtn = document.getElementById("syncSelectedBtn");
  const monthSelect = document.getElementById("monthSelect");
  const runTimeSelect = document.getElementById("runTimeSelect");
  const scheduleToggle = document.getElementById("scheduleToggle");

  function getEmployeeIdFromRowCheck(check) {
    return check.closest("tr")?.dataset.employeeId || "";
  }

  function syncSelectedButtonState() {
    syncSelectedBtn.textContent = selected.size ? `Sync Selected (${selected.size})` : "Sync Selected";
  }

  function pushToast(title, body) {
    const host = document.getElementById("toastArea");
    const box = document.createElement("article");
    box.className = "toast";
    box.innerHTML = `<p class="toast-title">${title}</p><p class="toast-body">${body}</p>`;
    host.appendChild(box);
    window.setTimeout(() => box.remove(), 5500);
  }

  function renderKpis(nextState) {
    document.getElementById("kpiTotal").textContent = nextState.summary.total_leaves;
    document.getElementById("kpiPending").textContent = `${nextState.summary.pending_sync} records`;
    document.getElementById("kpiSuccess").textContent = `${nextState.summary.success_rate}%`;
  }

  function renderHistory(nextState) {
    const body = document.getElementById("syncHistoryBody");
    body.innerHTML = "";
    for (const row of nextState.sync_history) {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${row.date_time}</td>
        <td><span class="status-pill ${row.status.toLowerCase()}">${row.status}</span></td>
        <td>${row.records_synced}</td>
        <td>${row.duration}</td>
      `;
      body.appendChild(tr);
    }
  }

  async function postJson(url, payload) {
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload || {}),
    });
    if (!res.ok) {
      throw new Error("Request failed");
    }
    return res.json();
  }

  rowChecks.forEach((check) => {
    check.addEventListener("change", () => {
      const employeeId = getEmployeeIdFromRowCheck(check);
      if (check.checked) {
        selected.add(employeeId);
      } else {
        selected.delete(employeeId);
      }
      selectAll.checked = selected.size === rowChecks.length;
      syncSelectedButtonState();
    });
  });

  selectAll.addEventListener("change", () => {
    rowChecks.forEach((check) => {
      check.checked = selectAll.checked;
      const employeeId = getEmployeeIdFromRowCheck(check);
      if (selectAll.checked) {
        selected.add(employeeId);
      } else {
        selected.delete(employeeId);
      }
    });
    syncSelectedButtonState();
  });

  syncAllBtn.addEventListener("click", async () => {
    try {
      const response = await postJson("/api/sync/all");
      renderKpis(response.state);
      renderHistory(response.state);
      pushToast("Sync completed", response.message);
      response.discrepancies.forEach((item) => {
        pushToast("Discrepancy detected", `${item.employee_id} ${item.date}: ${item.details}`);
      });
    } catch (error) {
      pushToast("Sync failed", "Unable to complete sync-all request.");
    }
  });

  syncSelectedBtn.addEventListener("click", async () => {
    try {
      const ids = Array.from(selected);
      const response = await postJson("/api/sync/selected", { employee_ids: ids });
      renderKpis(response.state);
      renderHistory(response.state);
      pushToast("Sync selected completed", `${response.result.synced_records} records updated.`);
      response.discrepancies.forEach((item) => {
        pushToast("Discrepancy detected", `${item.employee_id} ${item.date}: ${item.details}`);
      });
    } catch (error) {
      pushToast("Sync failed", "Unable to complete selected sync request.");
    }
  });

  monthSelect.addEventListener("change", async () => {
    const value = monthSelect.value;
    window.location.href = `/dashboard?month=${encodeURIComponent(value)}`;
  });

  runTimeSelect.addEventListener("change", async () => {
    try {
      await postJson("/api/schedule/update", {
        time: runTimeSelect.value,
        active: scheduleToggle.classList.contains("active"),
      });
      pushToast("Schedule updated", `Daily run set to ${runTimeSelect.value}.`);
    } catch (error) {
      pushToast("Schedule update failed", "Could not update sync schedule.");
    }
  });

  scheduleToggle.addEventListener("click", async () => {
    const active = !scheduleToggle.classList.contains("active");
    try {
      await postJson("/api/schedule/update", { time: runTimeSelect.value, active });
      scheduleToggle.classList.toggle("active", active);
      scheduleToggle.textContent = active ? "Active" : "Paused";
      pushToast("Schedule status changed", active ? "Auto-sync enabled." : "Auto-sync paused.");
    } catch (error) {
      pushToast("Schedule update failed", "Could not change scheduler state.");
    }
  });

  async function pollState() {
    try {
      const response = await fetch("/api/dashboard-state");
      if (!response.ok) {
        return;
      }
      const nextState = await response.json();
      renderKpis(nextState);
      renderHistory(nextState);
    } catch (error) {
      // ignore transient polling errors
    }
  }

  window.setInterval(pollState, 30000);
  syncSelectedButtonState();
})();
