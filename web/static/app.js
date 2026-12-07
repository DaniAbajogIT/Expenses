const byId = id => document.getElementById(id);
let databaseBuffer = null;
let databaseName = "";
let fileHandle = null;
let sqlDatabase = null;
let activeView = "dashboard";
let activeTable = "movements";
let editedRow = null;
let tableColumns = [];
let queryResult = [];

const tableViews = {
  movements: { title: "Movements", table: "movements", order: "date DESC, id DESC" },
  concepts: { title: "Categories", table: "concepts", order: "name" },
  budgets: { title: "Budgets", table: "category_budgets", order: "budgetPeriodId, category" },
  projects: { title: "Projects", table: "projects", order: "sortOrder, id" },
  tickets: { title: "Tickets", table: "tickets", order: "id DESC" },
  items: { title: "Ticket items", table: "movement_items", order: "ticketId, id" },
  products: { title: "Products", table: "products", order: "lower(concept), unitPriceCents, id" },
  suppliers: { title: "Suppliers", table: "suppliers", order: "lower(name)" },
};

const moneyColumns = new Set([
  "cents", "unitPriceCents", "totalCents", "estimatedCents",
  "budgetCents", "spentCents", "manualBudgetCents",
  "variosBudgetCents",
]);

const euros = value => new Intl.NumberFormat("es-ES", {
  style: "currency", currency: "EUR"
}).format(Number(value) / 100);

const escapeHtml = value => String(value ?? "").replace(
  /[&<>"']/g, character => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;",
    "\"": "&quot;", "'": "&#039;"
  }[character]));

function quoteIdentifier(value) {
  return `"${String(value).replaceAll('"', '""')}"`;
}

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

function columnsFor(table) {
  return rows(sqlDatabase, `PRAGMA table_info(${quoteIdentifier(table)})`);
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

function accountingMonth(value, startDay) {
  const current = parseDate(value);
  let start = monthStart(
    current.getUTCFullYear(), current.getUTCMonth(), startDay);
  if (current < start) {
    const previous = addMonth(start, -1);
    start = monthStart(
      previous.getUTCFullYear(), previous.getUTCMonth(), startDay);
  }
  const next = addMonth(start, 1);
  const following = monthStart(
    next.getUTCFullYear(), next.getUTCMonth(), startDay);
  const middle = new Date(
    (start.getTime() + following.getTime() - 86400000) / 2);
  return middle.toISOString().slice(0, 7);
}

function readDatabaseData() {
  const settings = Object.fromEntries(rows(
    sqlDatabase, "SELECT key, value FROM app_settings"
  ).map(row => [row.key, row.value]));
  const monthStartDay = Math.min(
    31, Math.max(1, Number(settings.month_start_day) || 1));
  const movements = rows(
    sqlDatabase,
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
  const projects = rows(
    sqlDatabase,
    "SELECT p.id, p.name, p.estimatedCents AS budget, p.status, " +
    "COALESCE((SELECT SUM(mi.totalCents) FROM movement_items mi " +
    "LEFT JOIN project_materials material ON material.id = mi.materialId " +
    "WHERE COALESCE(material.projectId, mi.projectId) = p.id), 0) AS spent " +
    "FROM projects p ORDER BY p.sortOrder, p.id");
  return {
    database: databaseName,
    monthStartDay,
    totals: {
      income,
      expenses,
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
    projects: projects.map(project => ({
      ...project,
      id: Number(project.id),
      budget: Number(project.budget),
      spent: Number(project.spent),
      progress: Number(sqlDatabase.exec(
        `SELECT COALESCE(SUM(budgetCents * progress) * 1.0 / NULLIF(SUM(budgetCents), 0), 0) FROM project_materials WHERE projectId = ${Number(project.id)}`)[0]?.values[0][0] || 0),
    })),
    movements: movements.slice(0, 40).map(movement => ({
      id: Number(movement.id),
      date: movement.date,
      type: movement.type,
      description: movement.description,
      amount: Number(movement.cents),
    })),
  };
}

function renderDashboard(data) {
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
  byId("months").innerHTML = data.months.slice(0, 24).map(month =>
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

async function loadDatabaseFile(file) {
  databaseName = file.name;
  databaseBuffer = await file.arrayBuffer();
  const SQL = await initSqlJs({
    locateFile: name =>
      `https://cdn.jsdelivr.net/npm/sql.js@1.13.0/dist/${name}`
  });
  if (sqlDatabase) sqlDatabase.close();
  sqlDatabase = new SQL.Database(new Uint8Array(databaseBuffer));
  byId("databasePanel").hidden = true;
  byId("application").hidden = false;
  byId("saveButton").disabled = false;
  populateDatabaseTables();
  populateProjectTabs();
  renderActiveView();
}

function selectView(name) {
  activeView = name;
  for (const button of byId("tabs").querySelectorAll("button")) {
    button.classList.toggle("active", button.dataset.view === name);
  }
  byId("dashboardView").hidden = name !== "dashboard";
  byId("tableView").hidden = name === "dashboard" || name === "database";
  byId("databaseView").hidden = name !== "database";
  if (name in tableViews) {
    activeTable = name;
    renderTableView();
  } else if (name === "dashboard") {
    renderDashboard(readDatabaseData());
  }
}

function renderActiveView() {
  selectView(activeView);
}

function filteredRows(data, needle) {
  if (!needle) return data;
  needle = needle.toLocaleLowerCase();
  return data.filter(row =>
    Object.values(row).some(value =>
      String(value ?? "").toLocaleLowerCase().includes(needle)));
}

function displayValue(column, value) {
  if (moneyColumns.has(column) && value !== null) return euros(value);
  return value ?? "";
}

function renderTableView() {
  const config = tableViews[activeTable];
  byId("tableTitle").textContent = config.title;
  tableColumns = columnsFor(config.table);
  const filter = config.where
    ? ` WHERE ${config.where}` : "";
  const data = filteredRows(
    rows(sqlDatabase, `SELECT * FROM ${quoteIdentifier(config.table)}${filter} ORDER BY ${config.order}`),
    byId("tableSearch").value.trim());
  byId("tableSummary").textContent = `${data.length} rows`;
  renderDataTable(byId("dataTable"), data, tableColumns, row => {
    editedRow = { table: config.table, values: row };
    openRowDialog();
  });
}

function renderDataTable(table, data, columns, onOpen) {
  const headers = columns.map(column => column.name);
  table.innerHTML = `<thead><tr>${headers.map(header =>
    `<th>${escapeHtml(header)}</th>`).join("")}</tr></thead>` +
    `<tbody>${data.map((row, index) =>
      `<tr data-index="${index}">${headers.map(header =>
        `<td>${escapeHtml(displayValue(header, row[header]))}</td>`
      ).join("")}</tr>`).join("")}</tbody>`;
  for (const rowElement of table.tBodies[0].rows) {
    rowElement.addEventListener("click", () =>
      onOpen(data[Number(rowElement.dataset.index)]));
  }
}

function populateDatabaseTables() {
  const tables = rows(
    sqlDatabase,
    "SELECT name FROM sqlite_master " +
    "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name");
  byId("databaseTable").innerHTML = tables.map(row =>
    `<option value="${escapeHtml(row.name)}">${escapeHtml(row.name)}</option>`
  ).join("");
}

function populateProjectTabs() {
  for (const button of byId("tabs").querySelectorAll("[data-project-tab]")) {
    button.remove();
  }
  const projects = rows(
    sqlDatabase, "SELECT id, name FROM projects ORDER BY sortOrder, id");
  const insertBefore = byId("tabs").querySelector('[data-view="tickets"]');
  for (const project of projects) {
    const view = `project_${project.id}`;
    tableViews[view] = {
      title: `Materials · ${project.name}`,
      table: "project_materials",
      where: `projectId = ${Number(project.id)}`,
      order: "sortOrder, id",
      defaults: { projectId: project.id },
    };
    const button = document.createElement("button");
    button.dataset.view = view;
    button.dataset.projectTab = "true";
    button.textContent = project.name;
    byId("tabs").insertBefore(button, insertBefore);
  }
}

function openRowDialog() {
  byId("rowDialogTitle").textContent =
    editedRow.values ? "Edit row" : "Add row";
  const values = editedRow.values || editedRow.defaults || {};
  const fields = byId("rowFields");
  fields.innerHTML = tableColumns.map(column => {
    const autoId = column.pk && column.type.toUpperCase() === "INTEGER" && !values[column.name];
    const disabled = Boolean(
      values[column.name] !== undefined && column.pk);
    return `<label for="field-${escapeHtml(column.name)}">${escapeHtml(column.name)}${column.notnull ? " *" : ""}</label>` +
      `<input id="field-${escapeHtml(column.name)}" data-column="${escapeHtml(column.name)}" value="${escapeHtml(values[column.name] ?? column.dflt_value?.replace(/^'|'$/g, "") ?? "")}" ${disabled || autoId ? "disabled" : ""}>`;
  }).join("");
  byId("deleteRowButton").hidden = !editedRow.values;
  byId("rowDialog").showModal();
  fields.querySelector("input:not(:disabled)")?.focus();
}

function fieldValues() {
  const values = {};
  for (const input of byId("rowFields").querySelectorAll("input:not(:disabled)")) {
    const value = input.value;
    const column = tableColumns.find(
      item => item.name === input.dataset.column);
    if (!editedRow.values && value === ""
        && column?.dflt_value !== null) continue;
    values[input.dataset.column] = value === "" ? null : value;
  }
  return values;
}

function primaryWhere(table, original) {
  const keys = columnsFor(table).filter(column => column.pk);
  if (!keys.length) keys.push({ name: "rowid" });
  const values = keys.map(column => original[column.name]);
  return {
    clause: keys.map(column =>
      `${quoteIdentifier(column.name)} IS ?`).join(" AND "),
    values,
  };
}

function saveEditedRow(event) {
  event.preventDefault();
  const values = fieldValues();
  try {
    if (editedRow.values) {
      const primary = primaryWhere(editedRow.table, editedRow.values);
      const columns = Object.keys(values);
      sqlDatabase.run(
        `UPDATE ${quoteIdentifier(editedRow.table)} SET ` +
        columns.map(column => `${quoteIdentifier(column)} = ?`).join(", ") +
        ` WHERE ${primary.clause}`,
        [...columns.map(column => values[column]), ...primary.values]);
    } else {
      const columns = Object.keys(values);
      sqlDatabase.run(
        `INSERT INTO ${quoteIdentifier(editedRow.table)} (` +
        columns.map(quoteIdentifier).join(", ") + ") VALUES (" +
        columns.map(() => "?").join(", ") + ")",
        columns.map(column => values[column]));
    }
    recalculateDerivedData();
    databaseBuffer = sqlDatabase.export();
    byId("rowDialog").close();
    renderActiveView();
  } catch (error) {
    showError(error);
  }
}

function deleteEditedRow() {
  if (!editedRow.values || !confirm("Delete this row?")) return;
  try {
    const primary = primaryWhere(editedRow.table, editedRow.values);
    sqlDatabase.run(
      `DELETE FROM ${quoteIdentifier(editedRow.table)} WHERE ${primary.clause}`,
      primary.values);
    recalculateDerivedData();
    databaseBuffer = sqlDatabase.export();
    byId("rowDialog").close();
    renderActiveView();
  } catch (error) {
    showError(error);
  }
}

function recalculateDerivedData() {
  if (!sqlDatabase) return;
  const linkedMaterials = rows(
    sqlDatabase,
    "SELECT material.id, material.totalUnits, product.concept, " +
    "product.magnitude, product.unitPriceCents " +
    "FROM project_materials material JOIN products product " +
    "ON product.id = material.productId");
  for (const material of linkedMaterials) {
    const quantity = Number(String(
      material.totalUnits || "").replace(",", "."));
    const budget = Number.isFinite(quantity)
      ? Math.round(Number(material.unitPriceCents) * quantity)
      : 0;
    sqlDatabase.run(
      "UPDATE project_materials SET stage = ?, budgetCents = ?, " +
      "unit = ?, automaticBudget = 2 WHERE id = ?",
      [material.concept, budget, material.magnitude, material.id]);
  }
  sqlDatabase.run(
    "UPDATE projects SET estimatedCents = COALESCE((" +
    "SELECT SUM(budgetCents) FROM project_materials " +
    "WHERE project_materials.projectId = projects.id), 0)");
}

async function saveDatabase() {
  if (!sqlDatabase) return;
  recalculateDerivedData();
  databaseBuffer = sqlDatabase.export();
  const blob = new Blob([databaseBuffer], {
    type: "application/vnd.sqlite3"
  });
  if (fileHandle?.createWritable) {
    try {
      const writable = await fileHandle.createWritable();
      await writable.write(blob);
      await writable.close();
      showSaved("Database saved.");
      return;
    } catch (error) {
      if (error.name !== "AbortError") showError(error);
    }
  }
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = databaseName || "Expenses.sqlite3";
  link.click();
  URL.revokeObjectURL(url);
  showSaved("Modified copy downloaded.");
}

function showSaved(message) {
  byId("errorPanel").textContent = message;
  byId("errorPanel").classList.remove("error");
  byId("errorPanel").hidden = false;
  setTimeout(() => {
    byId("errorPanel").hidden = true;
    byId("errorPanel").classList.add("error");
  }, 2500);
}

function showError(error) {
  byId("errorPanel").classList.add("error");
  byId("errorPanel").textContent = error.message;
  byId("errorPanel").hidden = false;
}

function runQuery() {
  if (!sqlDatabase) return;
  try {
    const result = rows(sqlDatabase, byId("sqlQuery").value);
    recalculateDerivedData();
    queryResult = result;
    if (!result.length) {
      byId("queryMessage").textContent = "Query completed.";
      byId("queryTable").innerHTML = "";
      return;
    }
    const columns = Object.keys(result[0]).map(name => ({ name }));
    byId("queryMessage").textContent = `${result.length} row(s)`;
    renderDataTable(byId("queryTable"), result, columns, () => {});
  } catch (error) {
    byId("queryMessage").textContent = error.message;
  }
}

async function copyQueryCsv() {
  if (!queryResult.length) return;
  const columns = Object.keys(queryResult[0]);
  const csv = [
    columns.join(","),
    ...queryResult.map(row => columns.map(column =>
      `"${String(row[column] ?? "").replaceAll('"', '""')}"`).join(","))
  ].join("\n");
  await navigator.clipboard.writeText(csv);
  showSaved("CSV copied.");
}

async function chooseDatabase() {
  if ("showOpenFilePicker" in window) {
    try {
      [fileHandle] = await window.showOpenFilePicker({
        types: [{
          description: "Expenses SQLite database",
          accept: { "application/vnd.sqlite3": [".sqlite3", ".sqlite", ".db"] }
        }]
      });
      await loadDatabaseFile(await fileHandle.getFile());
      return;
    } catch (error) {
      if (error.name === "AbortError") return;
    }
  }
  byId("databaseInput").click();
}

byId("tabs").addEventListener("click", event => {
  const button = event.target.closest("button[data-view]");
  if (button) selectView(button.dataset.view);
});
byId("databaseButton").addEventListener("click", chooseDatabase);
byId("chooseDatabaseButton").addEventListener("click", chooseDatabase);
byId("saveButton").addEventListener("click", () =>
  saveDatabase().catch(showError));
byId("databaseInput").addEventListener("change", event => {
  fileHandle = null;
  const file = event.target.files[0];
  if (file) loadDatabaseFile(file).catch(showError);
});
byId("tableSearch").addEventListener("input", renderTableView);
byId("addRowButton").addEventListener("click", () => {
  const config = tableViews[activeTable];
  editedRow = {
    table: config.table,
    values: null,
    defaults: config.defaults || {},
  };
  tableColumns = columnsFor(editedRow.table);
  openRowDialog();
});
byId("rowForm").addEventListener("submit", saveEditedRow);
byId("deleteRowButton").addEventListener("click", deleteEditedRow);
byId("closeDialogButton").addEventListener("click", () =>
  byId("rowDialog").close());
byId("databaseTable").addEventListener("change", () => {
  const table = byId("databaseTable").value;
  byId("sqlQuery").value =
    `SELECT * FROM ${quoteIdentifier(table)} LIMIT 500;`;
  runQuery();
});
byId("runQueryButton").addEventListener("click", runQuery);
byId("copyCsvButton").addEventListener("click", () =>
  copyQueryCsv().catch(showError));
byId("tokenForm").addEventListener("submit", event =>
  event.preventDefault());
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("./sw.js");
}
