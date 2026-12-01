const API_BASE = "/api/v1";
const PAGE_LIMIT = 15;

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => document.querySelectorAll(selector);

const currency = new Intl.NumberFormat("vi-VN", {
  style: "currency",
  currency: "VND",
  maximumFractionDigits: 0
});
const numberFormat = new Intl.NumberFormat("vi-VN");
const shortDateFormat = new Intl.DateTimeFormat("vi-VN", {
  day: "2-digit",
  month: "2-digit",
  year: "numeric"
});

const state = {
  categories: [],
  transactions: [],
  pagination: { total: 0, limit: PAGE_LIMIT, offset: 0, has_more: false },
  summary: null,
  breakdownTab: "expense",
  chartMode: "expense",
  chartGroupBy: "day",
  prevPeriodRange: null,
  editingTxId: null,
  editingCatId: null,
  returnToTransaction: false,
  confirmAction: null,
  searchTimer: null,
  toastTimer: null
};

function localDate(value = new Date()) {
  const year = value.getFullYear();
  const month = String(value.getMonth() + 1).padStart(2, "0");
  const day = String(value.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  })[char]);
}

function parseDigits(raw) {
  const digits = String(raw ?? "").replace(/\D+/g, "");
  return digits ? Number(digits) : 0;
}

function formatAmountInput(input) {
  const numeric = parseDigits(input.value);
  input.value = numeric > 0 ? numberFormat.format(numeric) : "";
}

async function api(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...options.headers }
  });
  if (!response.ok) {
    let message = `Yêu cầu thất bại (${response.status}).`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string" && body.detail) {
        message = body.detail;
      } else if (Array.isArray(body.errors) && body.errors.length) {
        message = body.errors.map((e) => e.message).join("; ");
      }
    } catch {
      // Keep fallback message when error body is not JSON.
    }
    throw new Error(message);
  }
  return response.status === 204 ? null : response.json();
}

function showToast(message, isError = false) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.toggle("error", isError);
  toast.hidden = false;
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => {
    toast.hidden = true;
  }, 3200);
}

function currentFilters() {
  const [sortBy, order] = ($("#sort-filter").value || "date:desc").split(":");
  return {
    q: $("#search-input").value.trim(),
    start_date: $("#start-date").value,
    end_date: $("#end-date").value,
    category_id: $("#category-filter").value,
    type: $("#type-filter").value,
    sort_by: sortBy || "date",
    order: order || "desc",
    offset: state.pagination.offset
  };
}

function syncUrlFromFilters() {
  const params = new URLSearchParams();
  const f = currentFilters();
  if (f.q) params.set("q", f.q);
  if (f.start_date) params.set("start_date", f.start_date);
  if (f.end_date) params.set("end_date", f.end_date);
  if (f.category_id) params.set("category_id", f.category_id);
  if (f.type) params.set("type", f.type);
  if (f.sort_by !== "date" || f.order !== "desc") {
    params.set("sort_by", f.sort_by);
    params.set("order", f.order);
  }
  if (f.offset > 0) params.set("offset", String(f.offset));
  const query = params.toString();
  const nextUrl = query ? `${window.location.pathname}?${query}` : window.location.pathname;
  window.history.replaceState(null, "", nextUrl);
}

function setPeriodPreset(period, updateInputs = true) {
  const now = new Date();
  let start = "";
  let end = "";
  if (period === "this_month") {
    start = localDate(new Date(now.getFullYear(), now.getMonth(), 1));
    end = localDate(now);
  } else if (period === "last_month") {
    const first = new Date(now.getFullYear(), now.getMonth() - 1, 1);
    const last = new Date(now.getFullYear(), now.getMonth(), 0);
    start = localDate(first);
    end = localDate(last);
  } else if (period === "last_7_days") {
    const past = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 6);
    start = localDate(past);
    end = localDate(now);
  } else if (period === "this_year") {
    start = `${now.getFullYear()}-01-01`;
    end = localDate(now);
  }
  if (updateInputs) {
    $("#start-date").value = start;
    $("#end-date").value = end;
  }
  const autoGroup = period === "this_year" || period === "all" ? "month" : "day";
  setChartGroup(autoGroup, false);
  highlightActivePeriod();
}

function detectPeriodPreset() {
  const start = $("#start-date").value;
  const end = $("#end-date").value;
  const now = new Date();
  const todayStr = localDate(now);
  const thisMonthStart = localDate(new Date(now.getFullYear(), now.getMonth(), 1));
  const lastMonthStart = localDate(new Date(now.getFullYear(), now.getMonth() - 1, 1));
  const lastMonthEnd = localDate(new Date(now.getFullYear(), now.getMonth(), 0));
  const sevenDaysStart = localDate(new Date(now.getFullYear(), now.getMonth(), now.getDate() - 6));
  const yearStart = `${now.getFullYear()}-01-01`;

  if (!start && !end) return "all";
  if (start === thisMonthStart && end === todayStr) return "this_month";
  if (start === lastMonthStart && end === lastMonthEnd) return "last_month";
  if (start === sevenDaysStart && end === todayStr) return "last_7_days";
  if (start === yearStart && end === todayStr) return "this_year";
  return null;
}

function highlightActivePeriod() {
  const active = detectPeriodPreset();
  $$(".period-tabs .tab-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.period === active);
  });
  const labels = {
    all: "từ trước đến nay",
    this_month: "tháng này",
    last_month: "tháng trước",
    last_7_days: "7 ngày qua",
    this_year: "năm nay"
  };
  $("#period-title").textContent = labels[active] || "kỳ đã chọn";
}

function initFiltersFromUrl() {
  const params = new URLSearchParams(window.location.search);
  const hasExplicitDates = params.has("start_date") || params.has("end_date");
  if (hasExplicitDates) {
    $("#start-date").value = params.get("start_date") || "";
    $("#end-date").value = params.get("end_date") || "";
  } else {
    setPeriodPreset("this_month");
  }
  $("#search-input").value = params.get("q") || "";
  $("#type-filter").value = params.get("type") || "";
  const sortBy = params.get("sort_by") || "date";
  const order = params.get("order") || "desc";
  const sortVal = `${sortBy}:${order}`;
  if ([...$("#sort-filter").options].some((opt) => opt.value === sortVal)) {
    $("#sort-filter").value = sortVal;
  }
  const offset = Number(params.get("offset") || "0");
  state.pagination.offset = Number.isFinite(offset) && offset >= 0 ? offset : 0;
  highlightActivePeriod();
}

function renderCategorySelects() {
  const filterSelect = $("#category-filter");
  const urlCategory = new URLSearchParams(window.location.search).get("category_id") || "";
  const currentFilter = filterSelect.value || urlCategory;

  filterSelect.innerHTML =
    '<option value="">Tất cả danh mục</option>' +
    state.categories
      .map((cat) => `<option value="${cat.id}">${escapeHTML(cat.name)}</option>`)
      .join("");
  if ([...filterSelect.options].some((o) => o.value === currentFilter)) {
    filterSelect.value = currentFilter;
  }

  const txCatSelect = $("#transaction-category");
  const prevTxCat = txCatSelect.value;
  txCatSelect.innerHTML = state.categories.length
    ? state.categories
        .map((cat) => `<option value="${cat.id}">${escapeHTML(cat.name)}</option>`)
        .join("")
    : '<option value="">Tạo danh mục trước</option>';
  if (prevTxCat && [...txCatSelect.options].some((o) => o.value === prevTxCat)) {
    txCatSelect.value = prevTxCat;
  }
  $("#transaction-submit").disabled = state.categories.length === 0;
}

function renderCategoryManagerList() {
  const container = $("#category-list");
  if (!state.categories.length) {
    container.innerHTML = '<div class="empty">Chưa có danh mục nào.</div>';
    return;
  }
  container.innerHTML = state.categories
    .map((cat) => {
      const desc = cat.description ? ` · ${escapeHTML(cat.description)}` : "";
      return `
        <div class="cat-item">
          <div>
            <div class="cat-item-name">${escapeHTML(cat.name)}</div>
            <div class="cat-item-meta">${cat.transaction_count} giao dịch${desc}</div>
          </div>
          <div class="tx-actions">
            <button class="btn-icon" type="button" data-edit-cat="${cat.id}" aria-label="Sửa ${escapeHTML(cat.name)}">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                <path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>
              </svg>
            </button>
            <button class="btn-icon" type="button" data-delete-cat="${cat.id}" aria-label="Xóa ${escapeHTML(cat.name)}">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                <path d="M4 7h16M10 11v6m4-6v6M6 7l1 14h10l1-14M9 7V4h6v3"/>
              </svg>
            </button>
          </div>
        </div>`;
    })
    .join("");
}

async function loadCategories() {
  state.categories = await api("/categories");
  renderCategorySelects();
  renderCategoryManagerList();
}

function renderSummary(summary) {
  state.summary = summary;
  const balanceEl = $("#balance-value");
  balanceEl.textContent = currency.format(summary.balance);
  balanceEl.classList.toggle("negative", summary.balance < 0);

  $("#income-value").textContent = currency.format(summary.income_total);
  $("#expense-value").textContent = currency.format(summary.expense_total);

  const fill = $("#income-ratio-fill");
  const meta = $("#summary-meta");
  fill.classList.remove("warn", "danger");

  if (summary.income_total > 0) {
    const ratio = summary.expense_ratio ?? 0;
    meta.textContent = `${summary.transaction_count} giao dịch · Đã chi ${ratio}% thu nhập`;
    fill.style.width = `${Math.min(ratio, 100)}%`;
    if (ratio > 100) fill.classList.add("danger");
    else if (ratio >= 80) fill.classList.add("warn");
  } else if (summary.expense_total > 0) {
    meta.textContent = `${summary.transaction_count} giao dịch · Chưa có khoản thu`;
    fill.style.width = "100%";
    fill.classList.add("danger");
  } else {
    meta.textContent = "0 giao dịch";
    fill.style.width = "0%";
  }

  const activeFilterType = $("#type-filter").value;
  if (activeFilterType === "income") setBreakdownTab("income", false);
  else if (activeFilterType === "expense") setBreakdownTab("expense", false);
  renderBreakdown();
  renderChart();
}

function setChartMode(mode, rerender = true) {
  state.chartMode = mode;
  $$("[data-chart-mode]").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.chartMode === mode);
  });
  $("#chart-title").textContent = mode === "both" ? "Biểu đồ thu & chi" : "Biểu đồ chi tiêu";
  $("#chart-legend").hidden = mode !== "both";
  if (rerender && state.summary) renderChart();
}

function setChartGroup(group, refetch = true) {
  state.chartGroupBy = group;
  $$("[data-chart-group]").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.chartGroup === group);
  });
  if (refetch) refresh();
}

function compactVnd(value) {
  if (value === 0) return "0";
  if (value >= 1_000_000) {
    const m = value / 1_000_000;
    return `${Number.isInteger(m) ? m : m.toFixed(1).replace(".", ",")} tr`;
  }
  if (value >= 1_000) {
    return `${Math.round(value / 1_000)}k`;
  }
  return String(value);
}

function formatPeriodLabel(period) {
  if (period.length === 7) {
    const [y, m] = period.split("-");
    return `${m}/${y}`;
  }
  const [, m, d] = period.split("-");
  return `${d}/${m}`;
}

function formatReadout(point) {
  const label = formatPeriodLabel(point.period);
  if (state.chartMode === "both") {
    return `${label}: Thu ${currency.format(point.income)} · Chi ${currency.format(point.expense)} (${point.count} gd)`;
  }
  return `${label}: Chi ${currency.format(point.expense)} (${point.count} gd)`;
}

function renderChart() {
  const container = $("#chart-container");
  const readout = $("#chart-readout");
  if (!state.summary) return;

  const timeline = state.summary.timeline || [];
  const isBoth = state.chartMode === "both";
  const points = isBoth ? timeline : timeline.filter((pt) => pt.expense > 0);

  if (!points.length) {
    readout.textContent = "";
    container.innerHTML = `<div class="empty">Chưa có dữ liệu ${isBoth ? "thu chi" : "chi tiêu"} để vẽ biểu đồ.</div>`;
    return;
  }

  const peak = points.reduce((best, cur) => {
    const bestVal = isBoth ? Math.max(best.income, best.expense) : best.expense;
    const curVal = isBoth ? Math.max(cur.income, cur.expense) : cur.expense;
    return curVal > bestVal ? cur : best;
  }, points[0]);
  const defaultReadout = `Cao nhất ${formatReadout(peak)}`;
  readout.textContent = defaultReadout;

  const maxVal = Math.max(
    1,
    ...points.map((pt) => (isBoth ? Math.max(pt.income, pt.expense) : pt.expense))
  );

  const height = 185;
  const padTop = 12;
  const padBottom = 26;
  const padLeft = 48;
  const padRight = 10;
  const plotHeight = height - padTop - padBottom;
  const minSlotWidth = isBoth ? 44 : 34;
  const width = Math.max(container.clientWidth || 720, padLeft + padRight + points.length * minSlotWidth);
  const slotWidth = (width - padLeft - padRight) / points.length;

  const gridValues = [0, Math.round(maxVal / 2), maxVal];
  const gridLines = gridValues
    .map((val) => {
      const y = padTop + plotHeight - (val / maxVal) * plotHeight;
      return `
        <line class="chart-grid-line" x1="${padLeft}" y1="${y.toFixed(1)}" x2="${width - padRight}" y2="${y.toFixed(1)}" />
        <text class="chart-axis-label" x="${padLeft - 8}" y="${(y + 4).toFixed(1)}" text-anchor="end">${compactVnd(val)}</text>
      `;
    })
    .join("");

  const labelStep = points.length > 14 ? Math.ceil(points.length / 10) : 1;
  const bars = points
    .map((pt, idx) => {
      const centerX = padLeft + idx * slotWidth + slotWidth / 2;
      const hitW = Math.max(20, slotWidth - 4);
      const hitX = centerX - hitW / 2;
      const showLabel = idx % labelStep === 0 || idx === points.length - 1;
      const xLabel = showLabel
        ? `<text class="chart-axis-label" x="${centerX.toFixed(1)}" y="${height - 6}" text-anchor="middle">${escapeHTML(formatPeriodLabel(pt.period))}</text>`
        : "";

      let rects = "";
      if (isBoth) {
        const bw = Math.min(12, Math.max(6, Math.floor((slotWidth - 10) / 2)));
        const incH = pt.income > 0 ? Math.max(2, (pt.income / maxVal) * plotHeight) : 0;
        const expH = pt.expense > 0 ? Math.max(2, (pt.expense / maxVal) * plotHeight) : 0;
        const incY = padTop + plotHeight - incH;
        const expY = padTop + plotHeight - expH;
        if (incH > 0) {
          rects += `<rect class="chart-bar chart-bar-income" x="${(centerX - bw - 1).toFixed(1)}" y="${incY.toFixed(1)}" width="${bw}" height="${incH.toFixed(1)}" rx="2" />`;
        }
        if (expH > 0) {
          rects += `<rect class="chart-bar chart-bar-expense-pair" x="${(centerX + 1).toFixed(1)}" y="${expY.toFixed(1)}" width="${bw}" height="${expH.toFixed(1)}" rx="2" />`;
        }
      } else {
        const bw = Math.min(22, Math.max(8, Math.floor(slotWidth * 0.52)));
        const expH = Math.max(2, (pt.expense / maxVal) * plotHeight);
        const expY = padTop + plotHeight - expH;
        rects = `<rect class="chart-bar chart-bar-expense" x="${(centerX - bw / 2).toFixed(1)}" y="${expY.toFixed(1)}" width="${bw}" height="${expH.toFixed(1)}" rx="2" />`;
      }

      const info = formatReadout(pt);
      return `
        <g class="chart-bar-group" tabindex="0" role="graphics-symbol" aria-label="${escapeHTML(info)}" data-idx="${idx}">
          <rect x="${hitX.toFixed(1)}" y="${padTop}" width="${hitW.toFixed(1)}" height="${plotHeight}" fill="transparent" />
          ${rects}
          ${xLabel}
        </g>`;
    })
    .join("");

  container.innerHTML = `
    <svg class="chart-svg" style="min-width:${Math.round(width)}px" viewBox="0 0 ${Math.round(width)} ${height}" role="img" aria-label="Biểu đồ cột ${isBoth ? "thu và chi" : "chi tiêu"}">
      ${gridLines}
      ${bars}
    </svg>`;

  const svg = container.querySelector(".chart-svg");
  const updateFromTarget = (el) => {
    const grp = el.closest(".chart-bar-group");
    if (!grp) return;
    const pt = points[Number(grp.dataset.idx)];
    if (pt) readout.textContent = formatReadout(pt);
  };
  svg.addEventListener("mouseover", (e) => updateFromTarget(e.target));
  svg.addEventListener("focusin", (e) => updateFromTarget(e.target));
  svg.addEventListener("mouseleave", () => {
    readout.textContent = defaultReadout;
  });
  svg.addEventListener("focusout", () => {
    readout.textContent = defaultReadout;
  });

  const drilldownPeriod = (el) => {
    const grp = el.closest(".chart-bar-group");
    if (!grp) return;
    const pt = points[Number(grp.dataset.idx)];
    if (!pt) return;

    let targetStart = pt.period;
    let targetEnd = pt.period;
    if (pt.period.length === 7) {
      const [y, m] = pt.period.split("-").map(Number);
      targetStart = `${pt.period}-01`;
      targetEnd = localDate(new Date(y, m, 0));
    }

    const curStart = $("#start-date").value;
    const curEnd = $("#end-date").value;
    if (curStart === targetStart && curEnd === targetEnd && state.prevPeriodRange) {
      $("#start-date").value = state.prevPeriodRange.start;
      $("#end-date").value = state.prevPeriodRange.end;
      state.prevPeriodRange = null;
    } else {
      if (!state.prevPeriodRange) {
        state.prevPeriodRange = { start: curStart, end: curEnd };
      }
      $("#start-date").value = targetStart;
      $("#end-date").value = targetEnd;
    }
    state.pagination.offset = 0;
    refresh();
  };

  svg.addEventListener("click", (e) => drilldownPeriod(e.target));
  svg.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      drilldownPeriod(e.target);
    }
  });
}

function setBreakdownTab(tab, rerender = true) {
  state.breakdownTab = tab;
  $$(".inline-tabs .tab-btn").forEach((btn) => {
    const isActive = btn.dataset.breakdown === tab;
    btn.classList.toggle("active", isActive);
    btn.setAttribute("aria-selected", String(isActive));
  });
  if (rerender && state.summary) renderBreakdown();
}

function renderBreakdown() {
  if (!state.summary) return;
  const isIncome = state.breakdownTab === "income";
  const items = isIncome ? state.summary.income_by_category : state.summary.expense_by_category;
  const total = isIncome ? state.summary.income_total : state.summary.expense_total;

  $("#breakdown-total-label").textContent = isIncome ? "Tổng thu" : "Tổng chi";
  $("#breakdown-total-value").textContent = currency.format(total);

  const target = $("#breakdown-list");
  if (!items.length || total <= 0) {
    target.innerHTML = `<div class="empty">Chưa có ${isIncome ? "khoản thu" : "khoản chi"}.</div>`;
    return;
  }

  const activeCatId = $("#category-filter").value;
  const maxAmount = Math.max(...items.map((item) => item.amount));
  target.innerHTML = items
    .map((item) => {
      const width = Math.max(3, Math.round((item.amount / maxAmount) * 100));
      const isSelected = activeCatId === String(item.category_id);
      return `
        <button class="bd-row${isSelected ? " active" : ""}" type="button" data-filter-cat="${item.category_id}" aria-pressed="${isSelected}">
          <div class="bd-head">
            <span class="bd-name">${escapeHTML(item.category_name)} <span class="muted">(${item.count})</span></span>
            <span class="bd-val tabular">${currency.format(item.amount)} <span class="muted">· ${item.percentage}%</span></span>
          </div>
          <div class="bd-track" aria-hidden="true">
            <div class="bd-fill" style="width:${width}%"></div>
          </div>
        </button>`;
    })
    .join("");
}

function transactionMarkup(item, repeatDate = false) {
  const isExpense = item.type === "expense";
  const formattedDate = shortDateFormat.format(new Date(`${item.date}T00:00:00`));
  const title = item.note || item.category_name;
  const dateCell = repeatDate
    ? `<span class="tx-date"><span class="sr-only">${escapeHTML(formattedDate)}</span></span>`
    : `<span class="tx-date tabular">${escapeHTML(formattedDate)}</span>`;
  return `
    <article class="tx-row">
      ${dateCell}
      <div class="tx-body">
        <div class="tx-title">${escapeHTML(title)}</div>
        <div class="tx-cat">${escapeHTML(item.category_name)}</div>
      </div>
      <span class="tx-amount ${isExpense ? "expense" : "income"} tabular">
        ${isExpense ? "−" : "+"}${currency.format(item.amount)}
      </span>
      <div class="tx-actions">
        <button class="btn-icon" type="button" data-edit-tx="${item.id}" aria-label="Sửa ${escapeHTML(title)}">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>
          </svg>
        </button>
        <button class="btn-icon" type="button" data-delete-tx="${item.id}" aria-label="Xóa ${escapeHTML(title)}">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path d="M4 7h16M10 11v6m4-6v6M6 7l1 14h10l1-14M9 7V4h6v3"/>
          </svg>
        </button>
      </div>
    </article>`;
}

function renderTransactions(txPage) {
  state.transactions = txPage.items;
  state.pagination = txPage.pagination;
  const list = $("#transaction-list");
  const { total, limit, offset, has_more } = txPage.pagination;

  if (!txPage.items.length) {
    $("#transaction-caption").textContent = "0";
    list.innerHTML = `
      <div class="empty">
        <strong>Không có giao dịch nào</strong>
        Đổi bộ lọc hoặc <button class="btn-text-sm" type="button" data-add-first>ghi khoản đầu tiên</button>.
      </div>`;
    $("#pagination-bar").hidden = true;
    return;
  }

  const from = offset + 1;
  const to = offset + txPage.items.length;
  $("#transaction-caption").textContent = `${from}–${to} / ${total}`;
  const groupDates = ($("#sort-filter").value || "date:desc").startsWith("date:");
  list.innerHTML = txPage.items
    .map((item, idx) => {
      const repeatDate = groupDates && idx > 0 && txPage.items[idx - 1].date === item.date;
      return transactionMarkup(item, repeatDate);
    })
    .join("");

  const totalPages = Math.max(1, Math.ceil(total / limit));
  const currentPage = Math.floor(offset / limit) + 1;
  $("#pagination-bar").hidden = total <= limit && offset === 0;
  $("#prev-page").disabled = offset <= 0;
  $("#next-page").disabled = !has_more;
  $("#pagination-status").textContent = `Trang ${currentPage}/${totalPages}`;
}

function updateResetButtonVisibility() {
  const f = currentFilters();
  const isDefault =
    detectPeriodPreset() === "this_month" &&
    !f.q &&
    !f.category_id &&
    !f.type &&
    f.sort_by === "date" &&
    f.order === "desc";
  $("#reset-filters").hidden = isDefault;
}

async function refresh() {
  const f = currentFilters();
  if (f.start_date && f.end_date && f.start_date > f.end_date) {
    showToast("Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.", true);
    $("#start-date").focus();
    return;
  }

  highlightActivePeriod();
  updateResetButtonVisibility();
  syncUrlFromFilters();

  const list = $("#transaction-list");
  list.setAttribute("aria-busy", "true");

  const commonParams = new URLSearchParams();
  if (f.q) commonParams.set("q", f.q);
  if (f.start_date) commonParams.set("start_date", f.start_date);
  if (f.end_date) commonParams.set("end_date", f.end_date);
  if (f.category_id) commonParams.set("category_id", f.category_id);
  if (f.type) commonParams.set("type", f.type);

  const summaryParams = new URLSearchParams(commonParams);
  summaryParams.set("group_by", state.chartGroupBy);

  const listParams = new URLSearchParams(commonParams);
  listParams.set("sort_by", f.sort_by);
  listParams.set("order", f.order);
  listParams.set("limit", String(PAGE_LIMIT));
  listParams.set("offset", String(f.offset));

  try {
    const [summary, txPage] = await Promise.all([
      api(`/summary?${summaryParams.toString()}`),
      api(`/transactions?${listParams.toString()}`)
    ]);
    renderSummary(summary);
    renderTransactions(txPage);
  } catch (error) {
    showToast(error.message, true);
  } finally {
    list.setAttribute("aria-busy", "false");
  }
}

function openTransactionDialog(tx = null) {
  $("#transaction-error").textContent = "";
  state.returnToTransaction = false;
  state.editingTxId = tx ? tx.id : null;

  $("#transaction-dialog-title").textContent = tx ? "Sửa giao dịch" : "Giao dịch mới";
  $("#transaction-submit").textContent = tx ? "Cập nhật" : "Lưu";

  const form = $("#transaction-form");
  form.reset();
  if (tx) {
    form.querySelector(`input[name="type"][value="${tx.type}"]`).checked = true;
    $("#amount").value = numberFormat.format(tx.amount);
    $("#transaction-category").value = String(tx.category_id);
    $("#transaction-date").value = tx.date;
    $("#note").value = tx.note || "";
  } else {
    form.querySelector('input[name="type"][value="expense"]').checked = true;
    $("#transaction-date").value = localDate();
  }

  $("#transaction-dialog").showModal();
  $("#amount").focus();
}

function resetCategoryEditor() {
  state.editingCatId = null;
  $("#category-form").reset();
  $("#category-error").textContent = "";
  $("#category-form-title").textContent = "Thêm danh mục";
  $("#category-submit").textContent = "Thêm";
  $("#category-cancel-edit").hidden = true;
}

function openCategoryDialog() {
  resetCategoryEditor();
  $("#category-dialog").showModal();
}

function openConfirmDialog(title, message, onConfirm) {
  $("#confirm-dialog-title").textContent = title;
  $("#confirm-message").textContent = message;
  state.confirmAction = onConfirm;
  $("#confirm-dialog").showModal();
}

async function exportFilteredCsv() {
  const f = currentFilters();
  const params = new URLSearchParams();
  if (f.q) params.set("q", f.q);
  if (f.start_date) params.set("start_date", f.start_date);
  if (f.end_date) params.set("end_date", f.end_date);
  if (f.category_id) params.set("category_id", f.category_id);
  if (f.type) params.set("type", f.type);
  params.set("sort_by", f.sort_by);
  params.set("order", f.order);
  params.set("limit", "100");
  params.set("offset", "0");

  try {
    const first = await api(`/transactions?${params.toString()}`);
    let rows = [...first.items];
    let nextOffset = first.items.length;
    while (rows.length < first.pagination.total && first.items.length > 0) {
      params.set("offset", String(nextOffset));
      const next = await api(`/transactions?${params.toString()}`);
      if (!next.items.length) break;
      rows = rows.concat(next.items);
      nextOffset += next.items.length;
    }

    if (!rows.length) {
      showToast("Không có dữ liệu để xuất.", true);
      return;
    }

    const escapeCsv = (val) => `"${String(val ?? "").replace(/"/g, '""')}"`;
    const header = ["ID", "Ngày", "Loại", "Danh mục", "Số tiền (VND)", "Ghi chú"];
    const lines = [
      header.map(escapeCsv).join(","),
      ...rows.map((r) =>
        [
          r.id,
          r.date,
          r.type === "income" ? "Thu nhập" : "Chi tiêu",
          r.category_name,
          r.amount,
          r.note || ""
        ]
          .map(escapeCsv)
          .join(",")
      )
    ];

    const blob = new Blob(["\uFEFF" + lines.join("\r\n")], {
      type: "text/csv;charset=utf-8;"
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `alikaka-${localDate()}.csv`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    showToast(`Đã xuất ${rows.length} dòng.`);
  } catch (error) {
    showToast(error.message, true);
  }
}

function bindEvents() {
  const themeToggle = $("#theme-toggle");
  const syncThemeAria = () => {
    const isDark = document.documentElement.dataset.theme === "dark";
    themeToggle.setAttribute("aria-pressed", String(isDark));
  };
  syncThemeAria();
  themeToggle.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    document.documentElement.style.colorScheme = next;
    localStorage.setItem("alikaka-theme", next);
    syncThemeAria();
  });

  $$(".period-tabs .tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.prevPeriodRange = null;
      setPeriodPreset(btn.dataset.period);
      state.pagination.offset = 0;
      refresh();
    });
  });

  $("#filters").addEventListener("submit", (event) => {
    event.preventDefault();
    state.pagination.offset = 0;
    refresh();
  });

  $("#search-input").addEventListener("input", () => {
    clearTimeout(state.searchTimer);
    state.searchTimer = setTimeout(() => {
      state.pagination.offset = 0;
      refresh();
    }, 260);
  });

  ["#start-date", "#end-date", "#category-filter", "#type-filter", "#sort-filter"].forEach((sel) => {
    $(sel).addEventListener("change", () => {
      if (sel === "#start-date" || sel === "#end-date") state.prevPeriodRange = null;
      state.pagination.offset = 0;
      refresh();
    });
  });

  $("#reset-filters").addEventListener("click", () => {
    state.prevPeriodRange = null;
    $("#search-input").value = "";
    $("#category-filter").value = "";
    $("#type-filter").value = "";
    $("#sort-filter").value = "date:desc";
    setPeriodPreset("this_month");
    state.pagination.offset = 0;
    refresh();
  });

  $("#breakdown-list").addEventListener("click", (event) => {
    const row = event.target.closest("[data-filter-cat]");
    if (!row) return;
    const catId = row.dataset.filterCat;
    const select = $("#category-filter");
    select.value = select.value === catId ? "" : catId;
    state.pagination.offset = 0;
    refresh();
  });

  document.addEventListener("keydown", (event) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (document.querySelector("dialog[open]")) return;
    const tag = event.target && event.target.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
    if (event.key === "n" || event.key === "N") {
      event.preventDefault();
      openTransactionDialog(null);
    } else if (event.key === "/") {
      event.preventDefault();
      $("#search-input").focus();
    }
  });

  $("#export-csv").addEventListener("click", exportFilteredCsv);

  $("#prev-page").addEventListener("click", () => {
    state.pagination.offset = Math.max(0, state.pagination.offset - PAGE_LIMIT);
    refresh();
  });
  $("#next-page").addEventListener("click", () => {
    if (state.pagination.has_more) {
      state.pagination.offset += PAGE_LIMIT;
      refresh();
    }
  });

  $$(".inline-tabs .tab-btn[data-breakdown]").forEach((btn) => {
    btn.addEventListener("click", () => setBreakdownTab(btn.dataset.breakdown));
  });

  $$("[data-chart-mode]").forEach((btn) => {
    btn.addEventListener("click", () => setChartMode(btn.dataset.chartMode));
  });

  $$("[data-chart-group]").forEach((btn) => {
    btn.addEventListener("click", () => setChartGroup(btn.dataset.chartGroup));
  });

  $("#open-transaction").addEventListener("click", () => openTransactionDialog(null));
  $("#manage-categories").addEventListener("click", openCategoryDialog);
  $("#manage-categories-from-transaction").addEventListener("click", () => {
    state.returnToTransaction = true;
    $("#transaction-dialog").close();
    openCategoryDialog();
  });

  $$("[data-close]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById(btn.dataset.close).close();
    });
  });

  $("#category-dialog").addEventListener("close", () => {
    if (state.returnToTransaction) {
      state.returnToTransaction = false;
      $("#transaction-dialog").showModal();
    }
  });

  const amountInput = $("#amount");
  amountInput.addEventListener("input", () => formatAmountInput(amountInput));

  $("#transaction-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const errorEl = $("#transaction-error");
    const submitBtn = $("#transaction-submit");
    errorEl.textContent = "";

    const amount = parseDigits($("#amount").value);
    if (!amount || amount <= 0) {
      errorEl.textContent = "Nhập số tiền lớn hơn 0.";
      $("#amount").focus();
      return;
    }

    const formData = new FormData(event.currentTarget);
    const payload = {
      amount,
      type: formData.get("type"),
      category_id: Number(formData.get("category_id")),
      date: formData.get("date"),
      note: (formData.get("note") || "").toString().trim() || null
    };

    const isEdit = state.editingTxId !== null;
    submitBtn.disabled = true;
    submitBtn.textContent = "Đang lưu…";

    try {
      if (isEdit) {
        await api(`/transactions/${state.editingTxId}`, {
          method: "PATCH",
          body: JSON.stringify(payload)
        });
        showToast("Đã cập nhật.");
      } else {
        await api("/transactions", {
          method: "POST",
          body: JSON.stringify(payload)
        });
        state.pagination.offset = 0;
        showToast("Đã lưu.");
      }
      $("#transaction-dialog").close();
      await Promise.all([loadCategories(), refresh()]);
    } catch (error) {
      errorEl.textContent = error.message;
    } finally {
      submitBtn.textContent = isEdit ? "Cập nhật" : "Lưu";
      submitBtn.disabled = state.categories.length === 0;
    }
  });

  $("#transaction-list").addEventListener("click", (event) => {
    if (event.target.closest("[data-add-first]")) {
      openTransactionDialog(null);
      return;
    }
    const editBtn = event.target.closest("[data-edit-tx]");
    if (editBtn) {
      const tx = state.transactions.find((item) => item.id === Number(editBtn.dataset.editTx));
      if (tx) openTransactionDialog(tx);
      return;
    }
    const delBtn = event.target.closest("[data-delete-tx]");
    if (delBtn) {
      const tx = state.transactions.find((item) => item.id === Number(delBtn.dataset.deleteTx));
      if (!tx) return;
      const label = tx.note || tx.category_name;
      openConfirmDialog(
        "Xóa giao dịch?",
        `Xóa "${label}" (${currency.format(tx.amount)})? Không thể hoàn tác.`,
        async () => {
          await api(`/transactions/${tx.id}`, { method: "DELETE" });
          if (state.transactions.length === 1 && state.pagination.offset > 0) {
            state.pagination.offset = Math.max(0, state.pagination.offset - PAGE_LIMIT);
          }
          showToast("Đã xóa.");
          await Promise.all([loadCategories(), refresh()]);
        }
      );
    }
  });

  $("#category-cancel-edit").addEventListener("click", resetCategoryEditor);

  $("#category-list").addEventListener("click", (event) => {
    const editBtn = event.target.closest("[data-edit-cat]");
    if (editBtn) {
      const cat = state.categories.find((c) => c.id === Number(editBtn.dataset.editCat));
      if (!cat) return;
      state.editingCatId = cat.id;
      $("#category-form-title").textContent = `Sửa: ${cat.name}`;
      $("#category-submit").textContent = "Lưu";
      $("#category-cancel-edit").hidden = false;
      $("#category-error").textContent = "";
      $("#category-name").value = cat.name;
      $("#category-description").value = cat.description || "";
      $("#category-name").focus();
      return;
    }

    const delBtn = event.target.closest("[data-delete-cat]");
    if (delBtn) {
      const cat = state.categories.find((c) => c.id === Number(delBtn.dataset.deleteCat));
      if (!cat) return;
      openConfirmDialog(
        "Xóa danh mục?",
        `Xóa danh mục "${cat.name}"?`,
        async () => {
          try {
            await api(`/categories/${cat.id}`, { method: "DELETE" });
            if (state.editingCatId === cat.id) resetCategoryEditor();
            showToast("Đã xóa danh mục.");
            await loadCategories();
          } catch (error) {
            showToast(error.message, true);
          }
        }
      );
    }
  });

  $("#category-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const errorEl = $("#category-error");
    const submitBtn = $("#category-submit");
    errorEl.textContent = "";

    const name = $("#category-name").value.trim();
    const description = $("#category-description").value.trim() || null;
    if (!name) {
      errorEl.textContent = "Nhập tên danh mục.";
      $("#category-name").focus();
      return;
    }

    const isEdit = state.editingCatId !== null;
    submitBtn.disabled = true;
    submitBtn.textContent = "Đang lưu…";

    try {
      if (isEdit) {
        await api(`/categories/${state.editingCatId}`, {
          method: "PATCH",
          body: JSON.stringify({ name, description })
        });
        showToast("Đã cập nhật danh mục.");
      } else {
        await api("/categories", {
          method: "POST",
          body: JSON.stringify({ name, description })
        });
        showToast("Đã thêm danh mục.");
      }
      resetCategoryEditor();
      await Promise.all([loadCategories(), refresh()]);
    } catch (error) {
      errorEl.textContent = error.message;
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = state.editingCatId !== null ? "Lưu" : "Thêm";
    }
  });

  $("#confirm-accept").addEventListener("click", async () => {
    const action = state.confirmAction;
    state.confirmAction = null;
    $("#confirm-dialog").close();
    if (!action) return;
    try {
      await action();
    } catch (error) {
      showToast(error.message, true);
    }
  });
}

async function start() {
  initFiltersFromUrl();
  bindEvents();
  try {
    await loadCategories();
    await refresh();
  } catch (error) {
    showToast(error.message, true);
  }
}

start();
