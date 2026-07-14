(() => {
  const stateScript = document.getElementById("dashboard-state");
  const state = stateScript ? JSON.parse(stateScript.textContent || "{}") : {};
  const selected = new Set();

  const selectAll = document.getElementById("selectAll");
  const matrixWrap = document.querySelector(".matrix-wrap");
  const matrixBody = document.querySelector(".leave-matrix tbody");
  const matrixFoot = document.getElementById("matrixFoot");
  const matrixLoading = document.getElementById("matrixLoading");
  const syncAllBtn = document.getElementById("syncAllBtn");
  const syncSelectedBtn = document.getElementById("syncSelectedBtn");
  const loadBtn = document.getElementById("loadBtn");
  const clearFiltersBtn = document.getElementById("clearFiltersBtn");
  const yearSelect = document.getElementById("yearSelect");
  const monthSelect = document.getElementById("monthSelect");
  const searchInput = document.getElementById("searchInput");
  const employeeSuggestions = document.getElementById("employeeSuggestions");
  const runTimeSelect = document.getElementById("runTimeSelect");
  const scheduleSaveBtn = document.getElementById("scheduleSaveBtn");
  const scheduleActiveBtn = document.getElementById("scheduleActiveBtn");
  const scheduleDisableBtn = document.getElementById("scheduleDisableBtn");
  const notifyEmployeeBtn = document.getElementById("notifyEmployeeBtn");
  const notifyManagerBtn = document.getElementById("notifyManagerBtn");
  const notificationsEnabledBtn = document.getElementById("notificationsEnabledBtn");
  const notificationsStatusLabel = document.getElementById("notificationsStatusLabel");
  const notificationRows = Array.from(document.querySelectorAll(".notification-row"));
  const recipientsBox = document.querySelector(".recipients-box");
  const testConnectionBtn = document.getElementById("testConnectionBtn");
  const emailSentModal = document.getElementById("emailSentModal");
  const emailModalTemplateBody = document.getElementById("emailModalTemplateBody");
  const emailTemplateBtn = document.getElementById("emailTemplateBtn");
  const weekNav = document.getElementById("weekNav");
  const weekPrev = document.getElementById("weekPrev");
  const weekNext = document.getElementById("weekNext");
  const weekLabel = document.getElementById("weekLabel");
  const modePills = Array.from(document.querySelectorAll(".mode-pill"));
  const dayHeaders = Array.from(document.querySelectorAll(".day-col"));
  const compactQuery = window.matchMedia("(max-width: 1040px)");
  const matrixPrevBtn = document.getElementById("matrixPrevBtn");
  const matrixNextBtn = document.getElementById("matrixNextBtn");
  const matrixPageInfo = document.getElementById("matrixPageInfo");

  let weekStart = 0;
  const weekSize = 7;
  const pageSize = state.employee_page_size || 20;
  let loadedEmployees = state.employee_loaded || matrixBody?.querySelectorAll("tr").length || 0;
  let totalVisibleEmployees = state.employee_visible || loadedEmployees;
  let isLoadingEmployees = false;
  let hasMoreEmployees = loadedEmployees < totalVisibleEmployees;
  let lastEmailNotification = null;
  let currentPage = 1;
  const employeesPerPage = pageSize;

  const sampleEmailData = {
    show_popup: true,
    notifications_enabled: true,
    delivery_status: "simulated",
    from_email: "Admin@ups.com",
    to_recipients: ["EMP-002"],
    cc_recipients: ["john.smith@ups.com"],
    message_body: "Hi EMP-002,\nYour leave record has been synchronized with ITAS.\n\nThanks,\nAdmin",
    discrepancies: [
      { employee_id: "EMP-002", date: "2026-08-18", issue: "leave_type_mismatch", solution: "Update leave type in E-Leave or ITAS to match the correct record." },
    ]
  };

  function rowChecks() {
    return Array.from(document.querySelectorAll(".row-check"));
  }

  function escapeHtml(value) {
    return String(value)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function getCurrentEnvironment() {
    return (
      document.querySelector(".mode-pill.is-active")?.dataset.environment ||
      state.active_environment
    );
  }

  function normalizeSearchValue(rawValue) {
    const value = (rawValue || "").trim();
    const match = value.match(/^(.+?)\s*\((EMP-\d+)\)$/i);
    if (!match) {
      return value;
    }
    return match[2].toUpperCase();
  }

  function currentFilterParams() {
    return {
      year: yearSelect?.value || state.year,
      month_value: monthSelect?.value || state.month_value,
      search: normalizeSearchValue(searchInput?.value || ""),
      environment: getCurrentEnvironment(),
    };
  }

  function setLocationFromFilters(params) {
    const query = new URLSearchParams();
    query.set("year", params.year);
    query.set("month_value", params.month_value);
    query.set("search", params.search || "");
    query.set("environment", params.environment);
    window.location.href = `/dashboard?${query.toString()}`;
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

  function pushToast(title, body) {
    const host = document.getElementById("toastArea");
    const box = document.createElement("article");
    box.className = "toast";
    box.innerHTML = `<p class="toast-title">${title}</p><p class="toast-body">${body}</p>`;
    host.appendChild(box);
    window.setTimeout(() => box.remove(), 5500);
  }

  function closeEmailModal() {
    if (!emailSentModal) {
      return;
    }
    emailSentModal.hidden = true;
  }

  function renderMailContent(notification) {
    const from = escapeHtml(notification.from_email || "Admin@ups.com");
    const toList = notification.to_recipients || [];
    const to = escapeHtml(toList.join(", ") || "Employee");
    const cc = escapeHtml((notification.cc_recipients || []).join(", ") || "Manager");
    
    // Get mismatch date from discrepancies for the employee
    const discrepancies = notification.discrepancies || [];
    const mismatchDate = discrepancies.length > 0 ? escapeHtml(discrepancies[0].date) : "N/A";
    
    // Build message with employee ID after Hi
    const employeeId = discrepancies.length > 0 ? discrepancies[0].employee_id : (toList.length > 0 ? toList[0] : "Employee");
    const body = escapeHtml(
      `Hi ${employeeId},\nYour leave record has been synchronized with ITAS.\n\nThanks,\nAdmin`
    );

    const mailStatus = notification.notifications_enabled === false
      ? '<span class="mail-status mail-status-disabled">Mail Not Sent (Notifications Disabled)</span>'
      : notification.delivery_status === "sent" || notification.delivery_status === "simulated"
        ? '<span class="mail-status mail-status-sent">Mail Sent</span>'
        : '<span class="mail-status mail-status-pending">Mail Pending</span>';

    let mismatchHtml = "";
    if (discrepancies.length > 0) {
      const rows = discrepancies.map((d) => {
        return `<tr><td>${escapeHtml(d.employee_id)}</td><td>${escapeHtml(d.date)}</td><td>${escapeHtml(d.issue)}</td><td>${escapeHtml(d.solution || "")}</td></tr>`;
      }).join("");
      
      mismatchHtml = `
        <div class="mail-template-line mail-mismatch-section">
          <span class="mail-template-label">Mismatch Details:</span>
          <table class="mismatch-table">
            <thead><tr><th>Employee</th><th>Date</th><th>Issue</th><th>Solution</th></tr></thead>
            <tbody>${rows}</tbody>
          </table>
        </div>
      `;
    }

    return `
      <div class="mail-template-line">${mailStatus}</div>
      <div class="mail-template-line"><span class="mail-template-label">From:</span> ${from}</div>
      <div class="mail-template-line"><span class="mail-template-label">To:</span> ${to}</div>
      <div class="mail-template-line"><span class="mail-template-label">CC:</span> ${cc}</div>
      <div class="mail-template-line"><span class="mail-template-label">Mismatch Date:</span> ${mismatchDate}</div>
      ${mismatchHtml}
      <div class="mail-template-line mail-template-message">${body}</div>
    `;
  }

  function openEmailModal(notification) {
    if (!emailSentModal || !notification?.show_popup) {
      return;
    }

    emailModalTemplateBody.innerHTML = renderMailContent(notification);
    emailSentModal.hidden = false;
  }

  function handleEmailNotification(notification) {
    if (!notification?.show_popup) {
      return;
    }
    lastEmailNotification = notification;
    const recipientWord = notification.recipient_count === 1 ? "recipient" : "recipients";
    if (notification.delivery_status === "sent" || notification.delivery_status === "simulated") {
      pushToast("Email sent", `Update sent to ${notification.recipient_count} ${recipientWord}.`);
    } else if (notification.delivery_status === "prepared") {
      pushToast("Email template ready", notification.delivery_message || "Complete SMTP configuration to send the update.");
    } else if (notification.delivery_status === "disabled") {
      pushToast("Notifications disabled", "Enable notifications to send email.");
    } else {
      pushToast("Email delivery failed", notification.delivery_message || "Unable to send the sync email.");
    }
  }

  function getEmployeeIdFromRowCheck(check) {
    return check.closest("tr")?.dataset.employeeId || "";
  }

  function syncSelectedButtonState() {
    syncSelectedBtn.textContent = selected.size ? `Sync Selected (${selected.size})` : "Sync Selected";
  }

  function updateSelectAllState() {
    const checks = rowChecks();
    selectAll.checked = checks.length > 0 && selected.size === checks.length;
  }

  function updateMatrixFoot() {
    const totalPages = Math.ceil(totalVisibleEmployees / employeesPerPage);
    
    if (matrixFoot) {
      const start = (currentPage - 1) * employeesPerPage + 1;
      const end = Math.min(currentPage * employeesPerPage, totalVisibleEmployees);
      matrixFoot.textContent = `Showing ${start}-${end} of ${totalVisibleEmployees} employees`;
    }
    
    // Update pagination buttons
    if (matrixPageInfo) {
      matrixPageInfo.textContent = `Page ${currentPage} of ${totalPages || 1}`;
    }
    if (matrixPrevBtn) {
      matrixPrevBtn.disabled = currentPage <= 1;
    }
    if (matrixNextBtn) {
      matrixNextBtn.disabled = currentPage >= totalPages;
    }
  }

  function setMatrixLoading(active) {
    if (!matrixLoading) {
      return;
    }
    matrixLoading.classList.toggle("is-active", active);
  }

  function toggleButtonState(button, on) {
    button?.classList.toggle("is-on", on);
  }

  function applyNotificationsState(enabled) {
    toggleButtonState(notificationsEnabledBtn, enabled);
    if (notificationsStatusLabel) {
      notificationsStatusLabel.textContent = enabled ? "Enabled" : "Disabled";
    }
    notificationRows.forEach((row) => row.classList.toggle("is-disabled", !enabled));
    recipientsBox?.classList.toggle("is-disabled", !enabled);
    [notifyEmployeeBtn, notifyManagerBtn].forEach((button) => {
      if (!button) {
        return;
      }
      button.disabled = !enabled;
      button.setAttribute("aria-disabled", String(!enabled));
    });
  }

  function renderSuggestions(suggestions) {
    if (!employeeSuggestions) {
      return;
    }
    employeeSuggestions.innerHTML = "";
    suggestions.forEach((employee) => {
      const option = document.createElement("option");
      option.value = `${employee.name} (${employee.employee_id})`;
      employeeSuggestions.appendChild(option);
    });
  }

  async function loadSuggestions(query) {
    if (!query.trim()) {
      renderSuggestions([]);
      return;
    }
    try {
      const response = await postJson("/api/search/suggestions", { query });
      renderSuggestions(response.suggestions || []);
    } catch (error) {
      renderSuggestions([]);
    }
  }

  function createEmployeeRow(employee) {
    const row = document.createElement("tr");
    row.dataset.employeeId = employee.employee_id;

    const employeeCell = document.createElement("td");
    employeeCell.className = "employee-cell sticky-col";
    employeeCell.innerHTML = `
      <input class="row-check" type="checkbox" aria-label="Select ${escapeHtml(employee.name)}">
      <div class="avatar" style="--avatar-color: ${escapeHtml(employee.avatar_color || "#6B7280")}">${escapeHtml((employee.name || "?").charAt(0))}</div>
      <div class="employee-meta">
        <p class="employee-name">${escapeHtml(employee.name)}</p>
        <p class="employee-code">${escapeHtml(employee.code)}</p>
      </div>
    `;
    row.appendChild(employeeCell);

    (state.days || []).forEach((day, index) => {
      const cell = document.createElement("td");
      cell.dataset.dayIndex = String(index);
      const marker = document.createElement("div");
      const hasLeave = (employee.leave_days || []).includes(day.day);
      marker.className = hasLeave ? "cell filled" : "cell";
      cell.appendChild(marker);
      row.appendChild(cell);
    });

    return row;
  }

  async function loadEmployeePage(page) {
    if (isLoadingEmployees || !matrixBody) {
      return;
    }
    isLoadingEmployees = true;
    setMatrixLoading(true);
    try {
      const offset = (page - 1) * employeesPerPage;
      const response = await postJson("/api/employees/page", {
        offset: offset,
        limit: employeesPerPage,
        search_term: state.search_term || "",
      });
      matrixBody.innerHTML = "";
      const rows = response.employees || [];
      rows.forEach((employee) => matrixBody.appendChild(createEmployeeRow(employee)));
      totalVisibleEmployees = response.total ?? totalVisibleEmployees;
      currentPage = page;
      selected.clear();
      updateSelectAllState();
      syncSelectedButtonState();
      updateMatrixFoot();
      applyWeekVisibility();
    } catch (error) {
      pushToast("Loading failed", "Unable to load employees.");
    } finally {
      isLoadingEmployees = false;
      setMatrixLoading(false);
    }
  }

  async function loadMoreEmployees() {
    if (isLoadingEmployees || !hasMoreEmployees || !matrixBody) {
      return;
    }
    isLoadingEmployees = true;
    setMatrixLoading(true);
    try {
      const response = await postJson("/api/employees/page", {
        offset: loadedEmployees,
        limit: pageSize,
        search_term: state.search_term || "",
      });
      const rows = response.employees || [];
      rows.forEach((employee) => matrixBody.appendChild(createEmployeeRow(employee)));
      loadedEmployees += rows.length;
      totalVisibleEmployees = response.total ?? totalVisibleEmployees;
      hasMoreEmployees = Boolean(response.has_more);
      updateMatrixFoot();
      applyWeekVisibility();
    } catch (error) {
      pushToast("Loading failed", "Unable to load additional employees.");
    } finally {
      isLoadingEmployees = false;
      setMatrixLoading(false);
    }
  }

  function handleMatrixScroll() {
    if (!matrixWrap || isLoadingEmployees || !hasMoreEmployees) {
      return;
    }
    const nearBottom =
      matrixWrap.scrollTop + matrixWrap.clientHeight >= matrixWrap.scrollHeight - 80;
    if (nearBottom) {
      loadMoreEmployees();
    }
  }

  function renderHistory(nextState) {
    const body = document.getElementById("syncHistoryBody");
    body.innerHTML = "";
    nextState.sync_history.forEach((row, index) => {
      const tr = document.createElement("tr");
      tr.dataset.historyIndex = String(index);
      tr.innerHTML = `
        <td>${row.date_time}</td>
        <td><span class="status-pill ${row.status.toLowerCase()}">${row.status}</span></td>
        <td>${row.records_synced}</td>
        <td>${row.duration}</td>
        <td>${
          row.action === "retry"
            ? `<button class="retry-btn" data-history-index="${index}"><i class="fa-solid fa-arrows-rotate"></i> Retry</button>`
            : `<span class="history-check"><i class="fa-solid fa-circle-check"></i></span>`
        }</td>
      `;
      body.appendChild(tr);
    });
  }

  function updateWeekLabel() {
    if (!weekLabel || dayHeaders.length === 0) {
      return;
    }
    const last = Math.min(weekStart + weekSize - 1, dayHeaders.length - 1);
    const startDay = dayHeaders[weekStart].querySelector(".day-num")?.textContent || "";
    const endDay = dayHeaders[last].querySelector(".day-num")?.textContent || "";
    const monthText = monthSelect?.options[monthSelect.selectedIndex]?.text || state.month_label;
    weekLabel.textContent = `${monthText} (${startDay}-${endDay})`;
  }

  function applyWeekVisibility() {
    const compact = compactQuery.matches;
    if (weekNav) {
      weekNav.style.display = compact ? "flex" : "none";
    }
    dayHeaders.forEach((th, index) => {
      const inWeek = index >= weekStart && index < weekStart + weekSize;
      th.classList.toggle("day-hidden", compact && !inWeek);
    });
    document.querySelectorAll("td[data-day-index]").forEach((td) => {
      const index = Number(td.dataset.dayIndex);
      const inWeek = index >= weekStart && index < weekStart + weekSize;
      td.classList.toggle("day-hidden", compact && !inWeek);
    });
    if (weekPrev) {
      weekPrev.disabled = weekStart === 0;
    }
    if (weekNext) {
      weekNext.disabled = weekStart + weekSize >= dayHeaders.length;
    }
    updateWeekLabel();
  }

  matrixBody?.addEventListener("change", (event) => {
    const target = event.target;
    if (!(target instanceof HTMLInputElement) || !target.classList.contains("row-check")) {
      return;
    }
    const employeeId = getEmployeeIdFromRowCheck(target);
    if (target.checked) {
      selected.add(employeeId);
    } else {
      selected.delete(employeeId);
    }
    updateSelectAllState();
    syncSelectedButtonState();
  });

  document.getElementById("syncHistoryBody")?.addEventListener("click", async (event) => {
    const button = event.target.closest(".retry-btn");
    if (!button) {
      return;
    }
    try {
      const index = Number(button.dataset.historyIndex);
      const response = await postJson("/api/history/retry", { index });
      renderHistory(response.state);
      pushToast("Retry completed", "The failed sync run was retried successfully.");
    } catch (error) {
      pushToast("Retry failed", "Unable to retry that sync run.");
    }
  });

  selectAll?.addEventListener("change", () => {
    rowChecks().forEach((check) => {
      check.checked = selectAll.checked;
      const employeeId = getEmployeeIdFromRowCheck(check);
      if (check.checked) {
        selected.add(employeeId);
      } else {
        selected.delete(employeeId);
      }
    });
    syncSelectedButtonState();
  });

  loadBtn?.addEventListener("click", () => {
    setLocationFromFilters(currentFilterParams());
  });

  searchInput?.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      setLocationFromFilters(currentFilterParams());
    }
  });

  searchInput?.addEventListener("input", () => {
    loadSuggestions(searchInput.value || "");
  });

  searchInput?.addEventListener("change", () => {
    const value = normalizeSearchValue(searchInput.value || "");
    searchInput.value = value;
    if (value) {
      setLocationFromFilters(currentFilterParams());
    }
  });

  clearFiltersBtn?.addEventListener("click", () => {
    searchInput.value = "";
    renderSuggestions([]);
    setLocationFromFilters({
      year: yearSelect?.value || state.year,
      month_value: monthSelect?.value || state.month_value,
      search: "",
      environment: getCurrentEnvironment(),
    });
  });

  modePills.forEach((pill) => {
    pill.addEventListener("click", async () => {
      const environment = pill.dataset.environment;
      try {
        await postJson("/api/environment/select", { environment });
        modePills.forEach((item) => item.classList.toggle("is-active", item === pill));
        setLocationFromFilters({ ...currentFilterParams(), environment });
      } catch (error) {
        pushToast("Environment switch failed", "Unable to switch environments.");
      }
    });
  });

  syncAllBtn?.addEventListener("click", async () => {
    try {
      const response = await postJson("/api/sync/all");
      renderHistory(response.state);
      pushToast("Sync completed", response.message);
      handleEmailNotification(response.email_notification);
    } catch (error) {
      pushToast("Sync failed", "Unable to complete sync-all request.");
    }
  });

  syncSelectedBtn?.addEventListener("click", async () => {
    if (!selected.size) {
      pushToast("No employees selected", "Select at least one employee before syncing.");
      return;
    }
    try {
      const response = await postJson("/api/sync/selected", { employee_ids: Array.from(selected) });
      renderHistory(response.state);
      pushToast("Sync selected completed", `${response.result.synced_records} records updated.`);
      handleEmailNotification(response.email_notification);
    } catch (error) {
      pushToast("Sync failed", "Unable to complete selected sync request.");
    }
  });

  emailTemplateBtn?.addEventListener("click", () => {
    const dataToShow = lastEmailNotification || sampleEmailData;
    openEmailModal(dataToShow);
  });

  scheduleSaveBtn?.addEventListener("click", async () => {
    try {
      const active = scheduleActiveBtn.classList.contains("active");
      await postJson("/api/schedule/update", { time: runTimeSelect.value, active });
      pushToast("Schedule updated", `Daily run set to ${runTimeSelect.value}.`);
    } catch (error) {
      pushToast("Schedule update failed", "Could not save scheduler changes.");
    }
  });

  scheduleActiveBtn?.addEventListener("click", async () => {
    try {
      await postJson("/api/schedule/update", { time: runTimeSelect.value, active: true });
      scheduleActiveBtn.classList.add("active");
      scheduleDisableBtn.classList.remove("inactive");
      pushToast("Scheduler enabled", "Auto-sync is active.");
    } catch (error) {
      pushToast("Schedule update failed", "Could not enable scheduler.");
    }
  });

  scheduleDisableBtn?.addEventListener("click", async () => {
    try {
      await postJson("/api/schedule/update", { time: runTimeSelect.value, active: false });
      scheduleActiveBtn.classList.remove("active");
      scheduleDisableBtn.classList.add("inactive");
      pushToast("Scheduler disabled", "Auto-sync is disabled.");
    } catch (error) {
      pushToast("Schedule update failed", "Could not disable scheduler.");
    }
  });

  notificationsEnabledBtn?.addEventListener("click", async () => {
    const next = !notificationsEnabledBtn.classList.contains("is-on");
    try {
      await postJson("/api/notifications/update", { enabled: next });
      applyNotificationsState(next);
    } catch (error) {
      pushToast("Notification update failed", "Could not update notification status.");
    }
  });

  notifyEmployeeBtn?.addEventListener("click", async () => {
    if (!notificationsEnabledBtn.classList.contains("is-on")) {
      pushToast("Notifications disabled", "Enable email notifications first.");
      return;
    }
    const next = !notifyEmployeeBtn.classList.contains("is-on");
    try {
      await postJson("/api/notifications/update", { notify_employee: next });
      toggleButtonState(notifyEmployeeBtn, next);
    } catch (error) {
      pushToast("Notification update failed", "Could not update employee notifications.");
    }
  });

  notifyManagerBtn?.addEventListener("click", async () => {
    if (!notificationsEnabledBtn.classList.contains("is-on")) {
      pushToast("Notifications disabled", "Enable email notifications first.");
      return;
    }
    const next = !notifyManagerBtn.classList.contains("is-on");
    try {
      await postJson("/api/notifications/update", { notify_manager: next });
      toggleButtonState(notifyManagerBtn, next);
    } catch (error) {
      pushToast("Notification update failed", "Could not update manager notifications.");
    }
  });

  testConnectionBtn?.addEventListener("click", async () => {
    try {
      const response = await postJson("/api/connection/test", {
        environment: getCurrentEnvironment(),
      });
      if (response.success) {
        pushToast("Connection successful", response.message);
      } else {
        pushToast("Connection failed", response.message);
      }
    } catch (error) {
      pushToast("Connection test failed", "Unable to run connection test.");
    }
  });

  weekPrev?.addEventListener("click", () => {
    if (weekStart > 0) {
      weekStart = Math.max(0, weekStart - weekSize);
      applyWeekVisibility();
    }
  });

  weekNext?.addEventListener("click", () => {
    if (weekStart + weekSize < dayHeaders.length) {
      weekStart = Math.min(weekStart + weekSize, Math.max(0, dayHeaders.length - weekSize));
      applyWeekVisibility();
    }
  });

  compactQuery.addEventListener("change", applyWeekVisibility);

  matrixPrevBtn?.addEventListener("click", () => {
    if (currentPage > 1) {
      loadEmployeePage(currentPage - 1);
    }
  });

  matrixNextBtn?.addEventListener("click", () => {
    const totalPages = Math.ceil(totalVisibleEmployees / employeesPerPage);
    if (currentPage < totalPages) {
      loadEmployeePage(currentPage + 1);
    }
  });

  document.querySelectorAll("[data-mail-close]").forEach((node) => {
    node.addEventListener("click", closeEmailModal);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closeEmailModal();
    }
  });

  applyNotificationsState(notificationsEnabledBtn?.classList.contains("is-on"));
  updateSelectAllState();
  updateMatrixFoot();
  setMatrixLoading(false);
  syncSelectedButtonState();
  applyWeekVisibility();
})();