const byId = id => document.getElementById(id);
const euros = value => new Intl.NumberFormat("es-ES", {
  style: "currency", currency: "EUR"
}).format(value / 100);

const escapeHtml = value => String(value).replace(/[&<>"']/g, character => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#039;"
}[character]));

async function loadDashboard() {
  byId("errorPanel").hidden = true;
  const token = sessionStorage.getItem("expensesToken") || "";
  const response = await fetch("/api/dashboard", {
    headers: token ? { Authorization: `Bearer ${token}` } : {}
  });
  if (response.status === 401) {
    byId("tokenPanel").hidden = false;
    byId("tokenInput").focus();
    return;
  }
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Cannot load Expenses.");
  byId("tokenPanel").hidden = true;
  render(data);
}

function render(data) {
  byId("databaseName").textContent = data.database;
  byId("periodLabel").textContent =
    `Month starts on day ${data.monthStartDay}`;
  const metrics = [
    ["Income", data.totals.income, "positive"],
    ["Expenses", data.totals.expenses, "negative"],
    ["Profit", data.totals.profit, data.totals.profit >= 0 ? "positive" : "negative"],
    ["Current", data.totals.current, ""]
  ];
  byId("summary").innerHTML = metrics.map(([label, value, color]) =>
    `<article class="metric"><span>${label}</span><strong class="${color}">${euros(value)}</strong></article>`
  ).join("");
  byId("months").innerHTML = data.months.slice(0, 12).map(month =>
    `<article class="month"><h2>${escapeHtml(month.month)}</h2>
      <div class="row"><span>Income</span><strong>${euros(month.income)}</strong></div>
      <div class="row"><span>Expenses</span><strong>${euros(month.expenses)}</strong></div>
      <div class="row"><span>Profit</span><strong class="${month.profit >= 0 ? "positive" : "negative"}">${euros(month.profit)}</strong></div>
    </article>`
  ).join("") || "<p>No movements yet.</p>";
  byId("projects").innerHTML = data.projects.map(project =>
    `<article class="card"><h2>${escapeHtml(project.name)}</h2>
      <div class="row"><span>Status</span><strong>${escapeHtml(project.status)}</strong></div>
      <div class="row"><span>Budget</span><strong>${euros(project.budget)}</strong></div>
      <div class="row"><span>Spent</span><strong>${euros(project.spent)}</strong></div>
      <div class="row"><span>Progress</span><strong>${Math.round(project.progress)}%</strong></div>
    </article>`
  ).join("") || "<p>No projects yet.</p>";
  byId("movements").innerHTML = data.movements.map(movement =>
    `<tr><td>${escapeHtml(movement.date)}</td>
      <td>${escapeHtml(movement.description)}</td>
      <td>${escapeHtml(movement.type)}</td>
      <td class="amount ${movement.type === "Ingreso" ? "positive" : ""}">${euros(movement.amount)}</td></tr>`
  ).join("");
}

function showError(error) {
  byId("databaseName").textContent = "Expenses Web";
  byId("errorPanel").textContent = error.message;
  byId("errorPanel").hidden = false;
}

byId("tokenForm").addEventListener("submit", event => {
  event.preventDefault();
  sessionStorage.setItem("expensesToken", byId("tokenInput").value.trim());
  loadDashboard().catch(showError);
});
byId("refreshButton").addEventListener("click", () => loadDashboard().catch(showError));
window.addEventListener("load", () => loadDashboard().catch(showError));
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js");
