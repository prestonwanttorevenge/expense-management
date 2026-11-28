const $ = (selector) => document.querySelector(selector);
const currency = new Intl.NumberFormat("vi-VN", {
  style: "currency",
  currency: "VND",
  maximumFractionDigits: 0
});
const dateFormat = new Intl.DateTimeFormat("vi-VN", {
  day: "numeric",
  month: "long",
  year: "numeric"
});
const barColors = ["#39795a", "#b7791f", "#477c87", "#8a6c9e", "#c26755", "#678044"];
let categories = [];
let returnToTransaction = false;
let toastTimer;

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

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { "Content-Type": "application/json", ...options.headers }
  });
  if (!response.ok) {
    let detail = `Không thể hoàn tất yêu cầu (${response.status}).`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
      else if (Array.isArray(body.detail)) detail = body.detail.map((item) => item.msg).join(", ");
    } catch {
      // Keep the HTTP error message when the response has no JSON body.
    }
    throw new Error(detail);
  }
  return response.status === 204 ? null : response.json();
}

function showToast(message, isError = false) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.toggle("error", isError);
  toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { toast.hidden = true; }, 3600);
}

function dateQuery() {
  const params = new URLSearchParams();
  const start = $("#start-date").value;
  const end = $("#end-date").value;
  if (start) params.set("start_date", start);
  if (end) params.set("end_date", end);
  return params;
}

function updatePeriodLabel() {
  const start = $("#start-date").value;
  const end = $("#end-date").value;
  if (!start && !end) {
    $("#period-title").textContent = "từ trước đến nay";
  } else if (start && end && start.slice(0, 7) === end.slice(0, 7)) {
    const [year, month] = start.split("-");
    const firstOfMonth = `${year}-${month}-01`;
    const lastOfMonth = localDate(new Date(Number(year), Number(month), 0));
    if (start === firstOfMonth && end === localDate()) {
      $("#period-title").textContent = "trong tháng này";
    } else if (start === firstOfMonth && end === lastOfMonth) {
      $("#period-title").textContent = `trong tháng ${Number(month)}`;
    } else {
      $("#period-title").textContent = "trong khoảng đã chọn";
    }
  } else {
    $("#period-title").textContent = "trong khoảng đã chọn";
  }
}

function categoryOptions() {
  const currentFilter = $("#category-filter").value;
  $("#category-filter").innerHTML = '<option value="">Tất cả danh mục</option>' +
    categories.map((item) => `<option value="${item.id}">${escapeHTML(item.name)}</option>`).join("");
  $("#category-filter").value = currentFilter;
  $("#transaction-category").innerHTML = categories.length
    ? categories.map((item) => `<option value="${item.id}">${escapeHTML(item.name)}</option>`).join("")
    : '<option value="">Tạo danh mục trước khi lưu</option>';
  $("#transaction-form button[type=submit]").disabled = categories.length === 0;
  $("#category-list").innerHTML = categories.length
    ? categories.map((item) => `<div class="category-line"><span>${escapeHTML(item.name)}</span><span>${escapeHTML(item.description || "")}</span></div>`).join("")
    : '<p class="empty">Chưa có danh mục nào.</p>';
}

async function loadCategories() {
  categories = await api("/categories");
  categoryOptions();
}

function transactionMarkup(item) {
  const isExpense = item.type === "expense";
  const icon = isExpense
    ? '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M4 7h16M6 4h12a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Z"/><path d="M8 14h4"/></svg>'
    : '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M12 3v18m0-18 7 7m-7-7L5 10"/></svg>';
  const date = dateFormat.format(new Date(`${item.date}T00:00:00`));
  return `<article class="transaction">
    <span class="category-icon ${isExpense ? "expense" : "income"}">${icon}</span>
    <div class="transaction-copy">
      <div class="transaction-name">${escapeHTML(item.note || item.category_name)}</div>
      <div class="transaction-meta">
        <span>${escapeHTML(item.category_name)}</span><span class="separator" aria-hidden="true">·</span><span>${escapeHTML(date)}</span>
      </div>
    </div>
    <div class="row-end">
      <span class="transaction-amount ${isExpense ? "expense" : "income"}">${isExpense ? "−" : "+"}${currency.format(item.amount)}</span>
      <button class="delete-transaction" type="button" data-delete="${item.id}" aria-label="Xóa giao dịch ${escapeHTML(item.note || item.category_name)}">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M4 7h16M10 11v6m4-6v6M6 7l1 14h10l1-14M9 7V4h6v3"/></svg>
      </button>
    </div>
  </article>`;
}

async function refresh() {
  const list = $("#transaction-list");
  list.setAttribute("aria-busy", "true");
  const filters = dateQuery();
  const categoryId = $("#category-filter").value;
  const type = $("#type-filter").value;
  if (categoryId) filters.set("category_id", categoryId);
  if (type) filters.set("type", type);
  const summaryFilters = dateQuery();
  if (categoryId) summaryFilters.set("category_id", categoryId);
  if (type) summaryFilters.set("type", type);
  try {
    const [summary, transactions] = await Promise.all([
      api(`/summary?${summaryFilters.toString()}`),
      api(`/transactions?${filters.toString()}&limit=100`)
    ]);
    $("#balance-value").textContent = currency.format(summary.balance);
    $("#income-value").textContent = currency.format(summary.income_total);
    $("#expense-value").textContent = currency.format(summary.expense_total);
    $("#spending-total").textContent = currency.format(summary.expense_total);
    if (summary.income_total > 0) {
      const ratio = Math.round(summary.expense_total / summary.income_total * 100);
      $("#income-ratio-label").textContent = `Đã chi ${ratio}% số tiền nhận được`;
      $("#income-ratio-fill").style.width = `${Math.min(ratio, 100)}%`;
    } else {
      $("#income-ratio-label").textContent = "Chưa có khoản thu để so sánh";
      $("#income-ratio-fill").style.width = "0";
    }
    list.innerHTML = transactions.length
      ? transactions.map(transactionMarkup).join("")
      : '<div class="empty"><strong>Chưa có khoản nào trong sổ</strong>Thêm một khoản thu hoặc chi để bắt đầu.<br><button class="inline-button" type="button" data-add-first>Ghi khoản đầu tiên</button></div>';
    renderSpending(summary.by_category);
    $("#transaction-caption").textContent = `${transactions.length} giao dịch${transactions.length === 100 ? " gần nhất" : ""}`;
    updatePeriodLabel();
  } catch (error) {
    showToast(error.message, true);
  } finally {
    list.setAttribute("aria-busy", "false");
  }
}

function renderSpending(items) {
  const target = $("#spending-list");
  if (!items.length) {
    target.innerHTML = '<div class="empty">Chưa có khoản chi nào trong khoảng này.</div>';
    return;
  }
  const max = Math.max(...items.map((item) => item.amount));
  target.innerHTML = items.map((item, index) => {
    const color = barColors[index % barColors.length];
    const width = Math.max(3, Math.round(item.amount / max * 100));
    return `<div class="spending-row">
      <div class="spending-info"><span>${escapeHTML(item.category_name)}</span><span>${currency.format(item.amount)}</span></div>
      <div class="spending-track" role="img" aria-label="${escapeHTML(item.category_name)}: ${currency.format(item.amount)}">
        <div class="spending-fill" style="--bar-color:${color};width:${width}%"></div>
      </div>
    </div>`;
  }).join("");
}

function openTransactionDialog() {
  $("#transaction-error").textContent = "";
  returnToTransaction = false;
  $("#transaction-date").value = localDate();
  $("#transaction-dialog").showModal();
  $("#amount").focus();
}

$("#today-label").textContent = new Intl.DateTimeFormat("vi-VN", {
  weekday: "long",
  day: "numeric",
  month: "long",
  year: "numeric"
}).format(new Date());
const today = new Date();
$("#start-date").value = localDate(new Date(today.getFullYear(), today.getMonth(), 1));
$("#end-date").value = localDate(today);
$("#transaction-date").value = localDate(today);

$("#filters").addEventListener("submit", (event) => {
  event.preventDefault();
  if ($("#start-date").value && $("#end-date").value && $("#start-date").value > $("#end-date").value) {
    showToast("Ngày bắt đầu phải trước hoặc cùng ngày với ngày kết thúc.", true);
    $("#start-date").focus();
    return;
  }
  refresh();
});

$("#open-transaction").addEventListener("click", openTransactionDialog);
$("#manage-categories").addEventListener("click", () => $("#category-dialog").showModal());
$("#manage-categories-from-transaction").addEventListener("click", () => {
  returnToTransaction = true;
  $("#transaction-dialog").close();
  $("#category-dialog").showModal();
});
document.querySelectorAll("[data-close]").forEach((button) => {
  button.addEventListener("click", () => document.getElementById(button.dataset.close).close());
});
document.querySelectorAll(".nav-link").forEach((link) => {
  link.addEventListener("click", () => {
    document.querySelectorAll(".nav-link").forEach((item) => {
      item.classList.remove("active");
      item.removeAttribute("aria-current");
    });
    link.classList.add("active");
    link.setAttribute("aria-current", "page");
  });
});
$("#category-dialog").addEventListener("close", () => {
  if (returnToTransaction) {
    returnToTransaction = false;
    $("#transaction-dialog").showModal();
  }
});

$("#transaction-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const submit = form.querySelector('button[type="submit"]');
  const error = $("#transaction-error");
  error.textContent = "";
  submit.disabled = true;
  submit.textContent = "Đang lưu…";
  try {
    const formData = new FormData(form);
    await api("/transactions", {
      method: "POST",
      body: JSON.stringify({
        amount: Number(formData.get("amount")),
        type: formData.get("type"),
        category_id: Number(formData.get("category_id")),
        date: formData.get("date"),
        note: formData.get("note") || null
      })
    });
    form.reset();
    $("#transaction-date").value = localDate();
    $("#transaction-dialog").close();
    showToast("Đã lưu giao dịch.");
    await refresh();
  } catch (exception) {
    error.textContent = exception.message;
  } finally {
    submit.textContent = "Lưu vào sổ";
    submit.disabled = categories.length === 0;
  }
});

$("#category-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const submit = form.querySelector('button[type="submit"]');
  const error = $("#category-error");
  error.textContent = "";
  submit.disabled = true;
  try {
    const formData = new FormData(form);
    await api("/categories", {
      method: "POST",
      body: JSON.stringify({
        name: formData.get("name"),
        description: formData.get("description") || null
      })
    });
    form.reset();
    await loadCategories();
    $("#category-dialog").close();
    showToast("Đã tạo danh mục.");
  } catch (exception) {
    error.textContent = exception.message;
  } finally {
    submit.disabled = false;
  }
});

$("#transaction-list").addEventListener("click", async (event) => {
  if (event.target.closest("[data-add-first]")) {
    openTransactionDialog();
    return;
  }
  const button = event.target.closest("[data-delete]");
  if (!button || !window.confirm("Xóa giao dịch này? Không thể hoàn tác.")) return;
  button.disabled = true;
  try {
    await api(`/transactions/${button.dataset.delete}`, { method: "DELETE" });
    showToast("Đã xóa giao dịch.");
    await refresh();
  } catch (error) {
    showToast(error.message, true);
    button.disabled = false;
  }
});

async function start() {
  try {
    await loadCategories();
    await refresh();
  } catch (error) {
    showToast(error.message, true);
  }
}

start();
