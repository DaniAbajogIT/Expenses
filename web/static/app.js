const byId = id => document.getElementById(id);
let databaseBuffer = null;
let databaseName = "";

const euros = value => new Intl.NumberFormat("es-ES", {
  style: "currency", currency: "EUR"
}).format(value / 100);

const escapeHtml = value => String(value).replace(
  /[&<>"']/g, character => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;",
    "\"": "&quot;", "'": "&#039;"
  }[character]));

function rows(database, sql, parameters = []) {
  const statement = database.prepare(sql);
  const result = [];
  try {
    statement.bind(parameters);
    while (statement.step()) result.push(statement.getAsObject());
  } finally {
    statement.free();
  }
  return result;
}

function scalar(database, sql, fallback = 0) {
  const result = rows(database, sql);
  return result.length ? Object.values(result[0])[0] : fallback;
}

function parseDate(value) {
  const [year, month, day] = value.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day));
}

function monthStart(year, month, startDay) {
  const lastDay = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
  return new Date(Date.UTC(year, month, Math.min(startDay, lastDay)));
}

function addMonth(value, count) {
  return new Date(Date.UTC(
    value.getUTCFullYear(),
    value.getUTCMonth() + count, 1));
}

function previousMonthStart(value, startDay) {
  let start = monthStart(
    value.getUTCFullYear(), value.getUTCMonth(), startDay);
  if (value < start) {
    start = monthStart(
      addMonth(start, -1).getUTCFullYear(),
      addMonth(start, -1).getUTCMonth(), startDay);
  }
  return start;
}

function accountingMonth(value, startDay) {
  const start = previousMonthStart(parseDate(value), startDay);
  const following = monthStart(
    addMonth(start, 1).getUTCFullYear(),
    addMonth(start, 1).getUTCMonth(), startDay);
  const middle = new Date(
    (start.getTime() + following.getTime() - 86400000) / 2);
  return middle.toISOString().slice(0, 7);
}

function readDatabaseData(database, name) {
  const settings = Object.fromEntries(rows(
    database, "SELECT key, value FROM app_settings"
  ).map(row => [row.key, row.value]));
  const monthStartDay = Math.min(
    31, Math.max(1, Number(settings.month_start_day) || 1));
  const movements = rows(
    database,
    "SELECT id, date, type, description, cents, account " +
    "FROM movements ORDER BY date DESC, id DESC");
  let income = 0;
  let expenses = 0;
  let savings = 0;
  let adjustment = 0;
  const months = {};
  for (const movement of movements) {
    const amount = Number(movement.cents);
    if (movement.type === "Ingreso") income += amount;
    else if (movement.type === "Gasto") expenses += amount;
    else if (movement.type === "Ahorro") savings += amount;
    else if (movement.type === "Retirada de ahorro") savings -= amount;
    else if (movement.type === "Ajuste de saldo") adjustment += amount;
    if (!["Ingreso", "Gasto"].includes(movement.type)) continue;
    try {
      const key = accountingMonth(movement.date, monthStartDay);
      const values = months[key] ||= [0, 0];
      values[movement.type === "Ingreso" ? 0 : 1] += amount;
    } catch (_) {}
  }
  const projectTotals = rows(
    database,
    "SELECT projectId, SUM(budgetCents) AS budget, " +
    "SUM(budgetCents * progress) AS weighted, " +
    "COUNT(*) AS count, SUM(progress) AS progress " +
    "FROM project_materials GROUP BY projectId");
  const projects = rows(
    database,
    "SELECT p.id, p.name, p.estimatedCents AS budget, p.status, " +
    "COALESCE((SELECT SUM(mi.totalCents) FROM movement_items mi " +
    "LEFT JOIN project_materials material ON material.id = mi.materialId " +
    "WHERE COALESCE(material.projectId, mi.projectId) = p.id), 0) + " +
    "COALESCE((SELECT SUM(m.cents) FROM project_movements pm " +
    "JOIN movements m ON m.id = pm.movementId WHERE pm.projectId = p.id), 0) " +
    "AS spent FROM projects p ORDER BY p.sortOrder, p.id"
  ).map(project => {
    const totals = projectTotals.find(
      item => Number(item.projectId) === Number(project.id));
    const progress = totals
      ? Number(totals.budget) > 0
        ? Number(totals.weighted) / Number(totals.budget)
        : Number(totals.progress) / Number(totals.count)
      : 0;
    return {
      id: Number(project.id),
      name: project.name,
      budget: Number(project.budget),
      status: progress >= 100 ? "Closed" : "Open",
      progress,
      spent: Number(project.spent),
    };
  });
  return {
    database: name,
    monthStartDay,
    totals: {
      income,
      expenses,
      savings,
      profit: income - expenses,
      current: income - expenses - savings + adjustment,
    },
    months: Object.entries(months)
      .sort(([left], [right]) => right.localeCompare(left))
      .map(([month, values]) => ({
        month,
        income: values[0],
        expenses: values[1],
        profit: values[0] - values[1],
      })),
    projects,
    movements: movements.slice(0, 40).map(movement => ({
      id: Number(movement.id),
      date: movement.date,
      type: movement.type,
      description: movement.description,
      amount: Number(movement.cents),
      account: movement.account,
    })),
  };
}

async function loadDatabaseFile(file) {
  databaseName = file.name;
  databaseBuffer = await file.arrayBuffer();
  await loadLocalDatabase();
}

async function loadLocalDatabase() {
  if (!databaseBuffer) return;
  byId("databasePanel").hidden = true;
  byId("databaseName").textContent = "Opening database…";
  const SQL = await initSqlJs({
    locateFile: file =>
      `https://cdn.jsdelivr.net/npm/sql.js@1.13.0/dist/${file}`
  });
  const database = new SQL.Database(new Uint8Array(databaseBuffer));
  try {
    render(readDatabaseData(database, databaseName));
  } finally {
    database.close();
  }
}

async function loadServerDashboard() {
  const token = sessionStorage.getItem("expensesToken") || "";
  const response = await fetch("./api/dashboard", {
    headers: token ? { Authorization: `Bearer ${token}` } : {}
  });
  if (response.status === 401) {
    byId("tokenPanel").hidden = false;
    return;
  }
  if (!response.ok) return;
  const data = await response.json();
  byId("tokenPanel").hidden = true;
  byId("databasePanel").hidden = true;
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
  byId("databasePanel").hidden = false;
  byId("databaseName").textContent = "Expenses Web";
  byId("errorPanel").textContent = error.message;
  byId("errorPanel").hidden = false;
}

function chooseDatabase() {
  byId("databaseInput").click();
}

byId("databaseButton").addEventListener("click", chooseDatabase);
byId("chooseDatabaseButton").addEventListener("click", chooseDatabase);
byId("databaseInput").addEventListener(
  "change", event => {
    const file = event.target.files[0];
    if (file) loadDatabaseFile(file).catch(showError);
  });
byId("tokenForm").addEventListener("submit", event => {
  event.preventDefault();
  sessionStorage.setItem("expensesToken", byId("tokenInput").value.trim());
  loadServerDashboard().catch(showError);
});
window.addEventListener("load", () => {
  if (location.hostname.endsWith(".github.io")) return;
  loadServerDashboard().catch(() => {});
});
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("./sw.js");
}
