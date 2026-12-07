# Expenses and savings

Desktop application for importing and managing movements in a local SQLite database.

## Set up Google Sheets (optional)

The application requests read-only access to Google Sheets and metadata for Google Drive files accessible to your account, not just the selected sheet. Drive metadata is used to locate virtual Google Drive shortcuts. Imported movements are saved locally; Google Sheets is never modified.

1. In Google Cloud, enable the Google Sheets API and Google Drive API, configure the consent screen and create a Desktop application OAuth client. If the application is in testing mode, add your account as a test user.
2. Save the client JSON as `%LOCALAPPDATA%\Expenses\client.json`. Do not share it or store it on Google Drive.
The browser opens for authorization on first use. The token is saved in `%LOCALAPPDATA%\Expenses\token.json`, outside Google Drive. Access can be revoked in your Google account. If authorization cannot be renewed, delete the token file and authorize again.

## Start in VS Code on Windows

Open the `Expenses` folder in VS Code. Install Python with pip and tkinter, and the VS Code Python extension, on each computer. Select that computer's Python interpreter in VS Code, open `Expenses.py` and choose **Run Python File**, or use the terminal:

In PowerShell, from `Utilidades`:

```powershell
py .\Expenses\Expenses.py
```

Or, from the `Expenses` folder:

```powershell
py .\Expenses.py
```

On Windows the application creates `%LOCALAPPDATA%\Expenses\venv-py<version>` using the selected Python and installs the dependencies from `config\requirements.txt` there. Later launches compare the requirements fingerprint and skip pip when the last installation succeeded and the file is unchanged. Changed requirements trigger installation again; a failed installation is retried next time. The first installation and dependency changes need internet access. Installation errors are displayed in the terminal; retry after fixing the error. If the environment has no Python executable, repair or remove that specific environment before retrying. To force a dependency check after manually changing the environment, delete only its `requirements.sha256` file.

Virtual environments are specific to their original machine and location. Do not copy `.venv` or select a copied interpreter in VS Code. Select a working Python installed on the destination computer, or run the command above with its Python launcher. The AppData environment is local to each computer and is not stored in the shared project folder. On other operating systems, install the requirements in the selected Python environment manually.

## Build a standalone Windows executable

The generated application does not require Python on the destination computer:

```powershell
py -m venv "$env:LOCALAPPDATA\Expenses\venv"
& "$env:LOCALAPPDATA\Expenses\venv\Scripts\python.exe" -m pip install -r .\Expenses\config\requirements.txt
& "$env:LOCALAPPDATA\Expenses\venv\Scripts\python.exe" -m pip install pyinstaller
PowerShell -ExecutionPolicy Bypass -File .\Expenses\scripts\buildWindows.ps1
```

The executable is created at `Expenses\bin\Expenses.exe`. Temporary build files remain inside the `Expenses` folder only while PyInstaller is running and are removed afterwards. Copy the single executable to another 64-bit Windows computer and run it. The first launch can be slower because the bundled files are extracted to a temporary directory.

The Windows build uses Python bytecode optimization level 2 and stripped executable metadata while keeping the existing Tkinter application and SQLite format unchanged.

## Build the separate browser and mobile route

The `web` directory is a separate read-only route that reuses the Expenses SQLite schema and pure calculation modules without replacing `Expenses.exe` or the Tkinter interface:

```powershell
PowerShell -ExecutionPolicy Bypass -File .\Expenses\scripts\buildWeb.ps1
```

This creates `Expenses\web\webdist\expensesweb.zip`. Unpack it on a computer with Python and the desktop requirements, then start:

```powershell
py .\web\serveWeb.py --database "C:\path\to\expenses.sqlite3"
```

Open the printed local URL in a browser and enter the printed private access token. The page is responsive and can be installed as a PWA when the browser supports it. It currently shows summary totals, accounting months, projects and recent movements; it does not modify the database. The server binds to `127.0.0.1` by default. For controlled access from a phone on the same trusted network, add `--host 0.0.0.0`; keep the token private and do not expose this server directly to the internet.

Windows remains available through the top-level `Expenses.py` launcher and `bin\Expenses.exe`. The web package has independent startup, static UI and release files under `web`; its generated distribution is `web\webdist`. Windows and browser/mobile development can proceed separately while sharing domain modules and the same database format.

The static `web/static` route is also deployed as a full mobile PWA. On that route, choose **Open database** and select an Expenses `.sqlite3` file. It includes dashboard, monthly summaries, Movements, Categories, Budgets, Projects, Materials, Tickets, Items, Products, Suppliers, every database table and a SQL/CSV utility. Rows can be searched, added, edited or deleted. Linked material budgets and project totals are recalculated automatically. **Save database** writes back through the browser when supported or downloads the modified copy on other devices. SQLite runs through WebAssembly; the database stays on the device and is not uploaded to GitHub or a backend. This is suitable for a public PWA shell because financial data remains private.

Window placement, the last database and optional Google authorization files remain in `%LOCALAPPDATA%\Expenses`; they are not embedded or copied with the executable. Place `client.json` there for Google Sheets import. Database files are separate and should be backed up normally.

## Compile and deploy everything

When ready to publish a complete update, close `bin\Expenses.exe` and run:

```powershell
PowerShell -ExecutionPolicy Bypass -File .\Expenses\scripts\deployExpenses.ps1
```

The deployment routine builds the optimized Windows executable in `bin`, refreshes the browser/mobile package in `web\webdist`, runs the focused web regression, rejects tracked databases or credentials, commits all source changes, pushes `master`, and waits until the GitHub Pages release marker matches the deployed commit. It also prints the final executable, web package and PWA URL. GitHub's public Pages shell is code only; financial databases remain local and are selected inside the browser.

## View settings

Each database stores its own chart options, legend visibility and colors, date order and period, table appearance, visible columns, sorting and filters for the main fixed-column tables, Dynamic grouping, layout, sorting and filters, duplicate visibility, concept mode, and project/material ordering. Applied numeric entries are saved only after validation. These settings follow the database when it is reopened or copied; separate databases keep separate preferences. Restoring a period does not move balance adjustments. Temporary selections and choices in import or edit dialogs are not saved.

Projects, materials, tickets, products and items use the current schema. Obsolete project and purchase schemas are no longer migrated automatically: incompatible databases are rejected without deleting their data. Create a new database for a fresh start or retain a backup of an older database.

Executables are platform-specific. This build is for Windows; macOS and Linux require building on their respective operating systems, although the same Python source supports their standard configuration directories.

## Source structure

Source startup indexes local modules once to avoid repeatedly searching every Google Drive folder. Excel support loads only when an Excel file is opened. Initial rendering runs after view settings are restored; subsequent refreshes reuse bounded caches for pure concept-text transformations and configure shared row colors once per pass. Database results are still refreshed from the active connection.

The root is kept to the `Expenses.py` launcher, README and `.gitignore`. Application modules are grouped under `code` by domain; shared calculations, data access, formatting, parsing and validation are under `lib`. Build and deployment commands live in `scripts`, dependencies in `config`, and tests in `tests`. The web server and static app stay in `web`, with its generated package in lowercase `web\webdist`; the Windows executable is `bin\Expenses.exe`.

```text
Expenses/
  code/  config/  lib/  scripts/  tests/
  web/
    static/
    webdist/
  bin/
    Expenses.exe
  Expenses.py  README.md
```

Keep new actions in verb-first modules and preserve the façade methods used by Tk callbacks and tests.

`code/projects/projectTickets/manageTableEditing.py` shares the cell-editor lifecycle and permanent draft-row handling for Projects, Materials, Products, Suppliers and Tickets. Invalid edits keep their editor open; Escape cancels the edit, and completed/cancelled editors are destroyed. Background refreshes do not discard an active edit, and filtered-out rows remain available after inline saves and deletions.

## Import

**File > Import > Generic...** accepts pasted tables or text from **Load file...**, separated by tabs, semicolons or commas. Paste into the text box with Ctrl+V or load a CSV/TSV/text file, then choose **Prepare table**; all visible rows are selected by default. Use **Clear** to start over. The application detects whether the table has headers and suggests columns from headers and data; check the results and adjust **Table has headers** or the column mapping if necessary. In comma-separated CSV, quote values containing commas, such as `"-12,50"`. Prepare the table again after editing the text or header option. Import preview columns fit their contents; use the horizontal scrollbar if needed. This import does not require Google access.

**File > Import > Google Sheets...** opens a `.gsheet` shortcut in Google Drive. Choose **Select sheet...**, then select a tab; `BANCO` is chosen if present. Headers are detected automatically; if necessary, enter their row number in **Header row** and choose **Read sheet**. Virtual Drive shortcuts can be located under My Drive; ambiguous names are reported rather than selected automatically.

Choose **Import** to import the selected rows directly. Negative amounts are expenses and positive amounts are income. Empty amounts are skipped. Zero amounts are accepted automatically as income or expense according to the source type column, defaulting to expense. Dates such as `19 Nov`, `jue 19 nov`, `23/03/2024`, `2026-11-26 10:00:30` and `Hoy` are normalized in the preview; timestamps retain only their date. Dates without a year use the current year, while `Hoy` and `Ayer` use the current date. Invalid dates remain visible and are reported. Other columns are not imported, and transfers are not automatically classified as savings.

The import window is modal: finish or close it before using the main window. Invalid rows are shown in full for correction, skipping or cancellation. Corrections affect only the import. If the source changes after preparing the table, prepare it again.

New imported rows are accepted unless they duplicate an existing or earlier imported movement. After the import confirmation closes, **Find duplicates** opens automatically if there are unaccepted duplicate candidates, including outside the selected date period. Existing acceptance decisions are not changed by an import.

## Merge databases

**Tools > Split Database Movement...** can create the split in the active database or, with **Create new database** enabled by default, copy the source database first, apply the split to the copy and open that copy as another database tab for comparison. Right-click an Expenses chart bar and choose **Decompose movements...** to open Split with the category and month preselected; when another database is open it is used as Child, with rows from that month onward.

When editing a Child factor or a manual Child amount in Split, increasing it automatically reduces the other assigned Child rows for the same Parent only if the Parent total would otherwise be exceeded. The reduction is proportional and the requested Child keeps priority. If the requested amount alone exceeds the Parent, it is clamped to the full Parent amount and the other Children are set to zero.

In the Expenses chart, categories below **10% of that month's total** are grouped independently per month into one gray **Other (small)** bar. Zero-value categories no longer create minimum-height bars. Hovering the gray bar lists its categories, amounts and monthly percentages; clicking it opens a detail table and filters the matching movements below.

Chart and monthly-table movement selections appear directly in **Movements**. Use **All** there to clear the chart selection and table filters and show every movement within the selected date period, including movements hidden in chart reports.

**Budgets**, between **Monthly** and **Concepts**, shows each budget's name and effective date range in its column heading. **Add Budget** suggests a start near the current month and offers **Previous budget** and **Next budget** selectors to place it between existing periods. Right-click a heading and choose **Edit Budget...** to change its name or dates, or **Delete Budget...** to remove it. The **Delete Budget** button also offers a selector; confirmation deletes that budget's category amounts. Automatic ends adjust to the remaining budgets. A **Never** end automatically stops the day before the next budget and follows it when its start changes. Existing dated ends remain explicit; choose Never when editing if they should adjust automatically. Overlapping edits show the affected periods for confirmation; budgets can be shortened, split with their amounts copied, or moved to make room. Cancel leaves them unchanged.

Hover a Monthly category or Expenses amount to see its budget, spending, remaining amount and percentage used. The Expenses total includes active budgets for categories without spending; if a spent category has no budget, the total budget is shown as not set. A zero or missing budget has no percentage. With **Show budget** enabled, hover an Expenses chart bar or the empty area inside its budget outline to see the same details.

The category ordering selector also appears above the Expenses legend and stays synchronized with Categories. Separate bars have subtle dividers between months.

The **General** chart's right-hand legend contains Income, Expenses and Profit; the category legend appears only in **Expenses**. Use the checkboxes to show or hide series, click a name to show its movements, and double-click a color to change it. With the legend focused, use the arrow keys to select a series, Space to toggle it and Enter to show its movements.

The lower **Monthly** tab sits immediately to the right of **Movements**. Selecting the upper **Expenses** tab opens **Monthly** below, and selecting **Monthly** opens **Expenses** above. Opening Monthly by selecting months in **General** also switches the chart to Expenses; select General again to continue there.

**Tools > Merge Database...** lets you choose the Parent and Child database. It creates a new SQLite database by copying Parent, applies the selected Child movements, concepts, categories and assignments to that copy, and opens the result as a new tab. Parent and Child remain unchanged. Exact movements are marked **Already** and each copy can be toggled before applying. Matching internal transfers are handled separately with **Find Internal Transfers...**; it previews expense/income pairs and deletes both sides only for the selected pairs. Transfer descriptions may use directional wording such as `To`, `Pago`, `Sent` or `Received`; when both sides contain the same counterparty, matching amounts can be paired up to 31 days apart.

## Reuse concept/category mappings

**File > Export > ConceptsCategory** combines the assigned pairs from every open database tab, using the current renamed concept for each movement or its original description. **Reduced** is selected by default and removes unusual reference IDs before or after the concept; choose **Full** to export the complete names. Duplicate rows are consolidated and whitespace is cleaned. Conflicting categories are shown as one row per concept, with a `Category (database)` column for each loaded database. `A / B` means that one database contains both categories for matching concept variants. Double-click the cell and choose one category; it is applied immediately to all matching variants in that database, and the combined text is never saved as a category. All changed databases refresh when this export window closes. Unresolved conflicts remain exportable using the first loaded database as priority. **Export CSV...** saves a portable `Concept,Category,Color` file.

**Concepts > Import reference...** also accepts an optional **Color** column. The selected color is stored for each category and is then used by charts, tables and auto-assigned movements. Colors must be six-digit hex values such as `#2468AC`.

**File > Import > ConceptCategoryColor** reads a `Concept,Category,Color` CSV and updates only matching categories in the active database. Empty colors are ignored; categories and concept assignments are not created or changed. Conflicting colors or ambiguous category names stop the import.

Right-click an expense movement and choose **Correct overstated income...** when an erroneous expense was introduced because an income was recorded too high. Select the matching income and confirm the result. Expenses sets the expense amount to zero, subtracts that amount from the income, and stores a link between both movements. The table concept shows the correction on each side; use the same context menu to undo it. Lines generated by a split must be undone first so the split remains reversible.

The lower **Projects** tab is an editable table for projects such as `Roof` or `Chicken coop`. Creating a project, including with **New project...**, keeps you in this table; it never opens the project's details automatically. The project Budget is read-only and equals the sum of material budgets. Previously stored manual project budgets are retained but no longer used for the total. Double-click a read-only cell to open the project; double-click **Items** to show only that project's lines in Tickets. Right-click a project tab and choose **Close project tab** to close the project table and chart. Add a material using **New material...** or the new row. New materials start with Quantity `1` and Units `units`; both can be edited. A ticket item's **Split** material distributes its amount equally across the project's materials, with any remaining cents assigned in material-ID order. The material's spent amount shows its share; opening its tickets shows the full item. If the project has no materials, only **Varios** is offered instead of Split. A real **Varios** material is created automatically when needed, with the same Quantity and Units defaults; its budget follows its assigned spending until edited manually.

Drag a project-specific tab in either notebook to reorder both rows together. The open tabs and their order are saved per database.

Right-click any lower table tab—Movements, Monthly, Budgets, Concepts, Projects, Tickets, Products, Suppliers, or an opened project—and choose **Edit color...** to change its marker and table background. Projects, Tickets, Products, Suppliers, and opened projects also offer this option on their upper chart tabs; both markers stay synchronized. Alternating rows follow the chosen color, while warning text and the blank entry row keep their distinction. The color is saved in that database and restored when the application reopens or the project tab is recreated.

Projects initially follow their creation order. Drag a project row to define a manual order; dragging while filtered preserves the positions of hidden projects. **OrderByTime** restores the manual order, and **OrderByStatus** sorts by progress with the lowest first. Clicking **Progress** also sorts by progress, clicking again reverses the direction; the selector shows **OrderByProgressDescending** for that direction. Clicking **Project** restores the manual order. Dragging from a sorted view creates a new manual order. Both the manual order and the active order choice are saved in the database and restored on reopening; project charts and project selectors use that order too.

Edit a material's **Progress** percentage from 0 to 100 in its progress bar. The project's read-only Progress is the average weighted by material budgets; when all budgets are zero it is the simple average, and a project without materials starts at 0%. Materials and projects are **Closed** at 100% and **Open** otherwise. The project's order selector switches between **OrderByTime** (defined order) and **OrderByStatus** (open first) for both its material table and chart. The choice is saved per project without changing the defined order; dragging materials to reorder them is available in OrderByTime.

The upper chart notebook also has a **Projects** tab beside **General** and **Expenses**. Project-specific chart tabs open before the blue Tickets, Products and Suppliers tabs. The Projects chart shows the project overview beside the per-project Budget, Spent and Progress bars. Progress bar height represents the corresponding portion of the budget and its label shows the percentage, independently of spending. Project progress is calculated from its materials; overview progress is weighted by project budget, or averaged when all visible projects have zero budget. **Stacked** is enabled by default in Projects and project detail charts: it overlays the red spent amount and a thin horizontal green progress marker on the blue budget outline. Disable it to restore separate Budget, Spent and green Progress bars. The **Stacked** controls share their state across the Projects chart and all project detail tabs, including newly opened tabs. Each project's material comparison uses each material's own Progress percentage in both modes. Spending above budget extends beyond the blue outline.

The active chart's controls and summary appear in one line after the chart tabs. Use the arrow buttons to scroll the line when needed; if the tabs leave too little room, the line moves immediately below them. Table controls remain inside their tabs and use a horizontal scrollbar when needed. Chart legends stay in the chart area rather than in the controls line. Expenses includes **Fixed order**, and Projects includes **Show finished**.

The upper **Tickets**, **Products** and **Suppliers** chart tabs share the blue square marker with their lower tables. Selecting either tab activates its counterpart. Products shows spending per product and Suppliers shows spending per supplier across all saved ticket items in the database, independently of the movement date period. Tickets shows both comparisons side by side for the selected visible rows in its items table, or all visible rows when none are selected. Table filters also limit these comparisons; draft rows and empty tickets do not contribute. Amounts come from saved item totals, not current catalog prices; a ticket item contributes once to each comparison. Items without a supplier appear as **No supplier**. The charts refresh after edits and deletions; use their horizontal scrollbar when there are many groups.

Each of these charts has independent **Stacked** and **SmallGroups** options, both off by default. Stacked displays each comparison as a segmented bar with an amount legend. SmallGroups combines entries strictly below the editable percentage into **Varios**, separately for products and suppliers. The threshold starts at 3%; enter a value from 0 to 100 and press Enter or leave the field to apply it. Grouping changes only the display, not the saved items.

Click a product or supplier bar, label or stacked legend to select its catalog record; when no unique record exists, the matching ticket items open instead. Double-click to open the represented ticket items, including all members of a grouped bar. The Tickets chart retains its current visible or selected item scope. Items outside that scope are preserved when editing or deleting the displayed items.

A budget-share pie shows each visible project's percentage of the combined project budget, or each material's percentage of its project's material budget. Both project charts place the pie below the compact overview and the comparison bars to its right. Comparison bars automatically become more compact as their count increases or the window narrows, rotating their labels when needed; horizontal scrolling remains available if they no longer fit. **CompactX** forces the most compact spacing, regardless of available width. Hover over a shortened name to see it in full. This option is shared by project charts and saved per database. Stacked bar labels show spending and budget rounded to whole euros; progress remains visible in the chart. **SmallGroups** is on by default and groups shares strictly below 3% as **Varios** in both the pie and comparison bars. Change the percentage (0–100) and press Enter or leave the field to apply it, or turn off **SmallGroups** to show each item separately. The setting is shared by the project overview and individual project charts. Grouped bars sum their budget and spending and use budget-weighted progress (or the simple average when their combined budget is zero). If the total budget is zero, bars remain separate. Zero budgets do not create pie slices, but their spending is retained in the grouped bar. The project charts follow **Show finished**. Pie legends show the names and percentages in both Stacked modes; long legends use columns and the horizontal scrollbar, as do additional comparison bars. Grouping changes only the charts, not the saved data. Click an individual project bar to open the project, or double-click it to show its ticket items. Click or double-click a material bar to show its ticket items. Grouped project or material bars open the combined ticket items instead of an individual project or material.

For detailed purchases, right-click a movement and choose **Set items...**. An Item contains Concept, Magnitude, Price / unit, Units, calculated Total and Project. The movement can be split into any number of Items and each Item can target a different project/budget step. Choose **Set project...** to assign the complete movement instead. Saving Items removes the previous whole-movement project association to avoid double counting. Projects calculate spent from Item totals first and use the whole-movement total only when that movement has no Items.

The **Products** tab is an editable catalog table with Concept, Magnitude, Price / unit and Supplier, plus a permanent empty row for direct entry. Type in Supplier or Magnitude to filter existing choices, then use the dropdown arrow to select one; new supplier names can also be entered directly. Duplicate concepts are allowed so supplier/price history remains available. In an Item, double-click Concept to choose a catalog Product; its magnitude and unit price are filled automatically. Entering a new Concept asks whether to create a Product, including an optional Supplier.

All five project/purchase tables keep one draft row at the bottom, including after deleting their last record and while filters are active. In Tickets, an empty single-ticket view shows the movement name in the draft, except after deleting the last item or clearing the draft with **Delete items**, when every cell is empty. If the database has only one project, it is used by default. Once items exist, the new row stays empty until edited; when Enter or Tab advances from the last item to the new row, it preselects that item's ticket and opens Product directly. Selecting or entering a product inherits the previous item's supplier, plus the last assigned project and material from the selected ticket, with quantity 1. If there is no previous project or project context, the first available project is selected; if no projects exist, it stays blank. Existing project choices are preserved. The movement ticket editor uses the same project default. All fields remain editable. When there are no tickets, entering the first product in the draft creates a standalone ticket; leaving the draft empty creates no database record.

Confirming the same project preserves the ticket item's material, including an explicitly chosen **Split**. For a new item or a different project, the default is the last actual material used for that project in the same ticket, then a uniquely matching product material, then the first material. **Split** remains available for explicit selection but is not inherited as the default when a material exists.

When adding or changing ticket items would increase spending beyond a project or material budget, a warning asks whether to continue; **Yes** is selected by default. Split allocations and automatically adjusted Varios budgets are included. Choosing **No** leaves the item unsaved. The movement ticket editor checks its items when saving.

When editing a table cell, Tab saves it and opens the next visible editable column; Enter saves it and opens the same column in the next row. Read-only and hidden columns are skipped; invalid edits stay open for correction. Draft rows open their required first field before other columns. This also applies when choosing a value in an editor's dropdown.

Tickets, Products, Suppliers and Projects use subtle table-specific row backgrounds and open editable cells with a click or double-click. Product-linked Materials always derive their Budget from the linked Product price and Quantity; product name, unit and price updates propagate to linked Materials.

In a project's Materials table, Enter and Tab also skip Quantity, Units and Progress. These cells remain editable directly.

In Tickets, **Quantity** appears before **Supplier**. In the Product and Supplier cells, type to filter the dropdown without losing focus, even when there are no matches. Click a suggestion or use Down and Enter to select it. Clicking a catalog product opens Quantity for that item. Press Enter on a new name to choose whether to add it to the corresponding catalog; the product prompt appears inside the application window and explains why the name is new. Changing a supplier does not automatically suggest adding its products. If supplier creation is declined, the previous supplier is restored.

Use **New ticket** in Tickets to start a ticket without a movement; the first row shows its provisional name immediately. It is saved when its first product is added; switching tickets before then discards the empty draft. In the Tickets Ticket cell, search all movements and standalone tickets by typing; matching movements appear newest first, and search words can occur in any order. Opening an existing item's Ticket dropdown selects and scrolls to its assigned ticket. For a blank draft, the dropdown suggests the last visible item's ticket without filling the row until the selection is confirmed. Select a suggestion to assign the item, creating a ticket for the movement if necessary; editing then continues in Product. Choose **New ticket...** or press Enter on a new name to confirm creation of a ticket without a movement.

The Tickets **All** view includes tickets with and without movements. Empty standalone tickets are listed too; double-click one or press Enter to open it.

In **Assign movement**, only expense movements are listed, and the ticket name and ID appear above the list. Movements whose absolute amount is below the ticket's item total appear in red.

Use **Unassign movement** beside it to detach the selected ticket without deleting its items or the movement. An unassigned ticket has no movement amount limit. If an edit would exceed an assigned movement, choose **Adjust quantity**, **Unassign movement** to keep the entered amount, or **Cancel** to keep editing. Unassignment from this dialog is saved together with the item.

Entering a supplier that is not in the supplier list shows a warning and asks for confirmation before creating it, with **Yes** selected by default.

**File > Export > Movements** exports every movement from the active database to CSV with its ID, date, type, current concept, original description, category, account and signed amount. The database itself is not changed.

## Compare a bank statement

**Tools > Compare bank statement...** opens an independent, modal table tool. Paste the complete statement, choose **Prepare table**, check the detected headers and columns, and select the rows to compare. **Compare** changes no database data. **Exclude last day** is enabled by default: every bank row on the latest date is ignored, and the database period ends on the previous calendar day. The excluded date is shown in the results. Uncheck it to include the last day; if the table has only one day, uncheck it to compare. The inclusive period is otherwise determined by the earliest and latest dates in the prepared table; all dates and the compared descriptions and amounts must be valid. Changing the option requires a new comparison before applying changes.

The **Differences** tab orders rows by date. Add rows are missing from the database; Delete rows exist only in the database. Add rows are green and Delete rows are red. Matching first uses exact date, type, description and amount across all accounts, preferring the same account where possible. Unique movements with the same type and amount can also match similar descriptions on dates up to seven days apart, including merchant names with appended `*` references and matching booking references; masked account numbers must agree when both are available. Exact descriptions with a unique remaining match can also match across a larger date difference. Different database dates and descriptions are shown in **Match**. Ambiguous repeated rows are not matched automatically. Savings and savings withdrawals are excluded. Ensure the selected rows cover the entire period before deleting anything. Added rows retain the mapped account, or have an empty account if none is mapped.

The comparison totals treat positive card transactions as refunds by default: they reduce expenses rather than increase income. This is an estimate based on account names such as Visa or Mastercard, not information from the bank's categories; review the rows marked **Refund**, or uncheck **Card refunds (estimated)** if the estimate does not apply. This changes comparison totals only, not the stored movement types or the matching of individual signed movements. A refund already present in the database is not proposed for addition; a genuinely missing refund remains **Add**.

Comparison-result columns initially fit the window. Widen a column and scroll horizontally to read longer values.

Use **Set Add** or **Set Delete** to change selected rows' actions, and **Apply Yes** or **Apply No** to mark or unmark them. Adding requires a bank row; deleting requires a database row or a match. Suggested additions and deletions are marked **Yes** by default; possible ambiguous matches are not preselected, and when only some prepared bank rows are selected, deletions are not preselected. An **Already** row has no change until its action is set to **Add** or **Delete**. **Accept changes...** applies all rows marked **Yes** after confirmation, even if they are no longer selected. Review the proposed deletions and ensure the statement is complete for the period and all accounts before confirming. If the bank table, its selection, mapping or database changes after comparison, compare again. Changes to a saved database are saved immediately.

The totals table shows **Difference** as bank minus database and **Difference Applied** as the estimated difference after applying all rows marked **Yes**, including those hidden by filters. The estimate updates when actions, Apply values or the refund option change. **Balance** here is income minus expenses within the comparison period, not the bank's account balance or the main window's Available.

## Main window

The main window opens maximized on Windows. The top database tabs allow several SQLite databases to remain open at once, each with its own filters, selections, chart state and connection. **File > New** and **File > Open...** add a database tab instead of replacing the current one. **File > Close** closes all databases, including detached windows, and leaves one unnamed, unsaved database; modified unsaved databases can be saved or the operation cancelled. Tab closing remains available from the tab's right-click menu. Each tab shows **General** and **Expenses** charts above the lower tabs. Drag the divider to resize them. **Monthly** displays all months in the selected date period by default. Select months using the chart controls to show them in Monthly; both charts share the selection. **All** in Monthly clears that selection and restores all months in the date period. Click a chart bar or its value to open **Movements** with the corresponding month's movements. Clicking a category bar shows its expenses; a grouped bar includes its original categories. Selecting months does not change the date period or the filters in **Movements**.

The tables initially receive slightly more space than the charts. Project and material bars adapt to the available chart height as the divider moves.

In narrow windows, the main header and tab control panels reduce spacing and move controls onto additional lines instead of scrolling. Monthly's summary omits redundant counts and rounds amounts when needed; rounded amounts are marked with ≈, while the underlying values retain their cents.

In **Monthly**, **Group every** defaults to 1 month. Enter another positive integer and press Enter or leave the field to combine periods, for example 3 months for calendar quarters or 7 days for weekly intervals. Month groups are aligned to the calendar; day groups start at the selected From date, or the earliest movement when From is empty. Only movements in the selected date period and selected chart months contribute, even when a group spans other months. The totals beside the selection summary cover these same periods, independently of table filters. When there are no income or expenses, the message appears beside the selection summary. **Categories** hides or shows the expense breakdown by category, following the Expenses legend order while keeping small categories separate. **Periods in rows** transposes the table. Double-click a category value to see its contributing movements.

Category amounts above their budget appear in light red. Each month uses the single budget active on the most days of that month, including the configured month-start day; ties use the latest start, then the most recently added. Overlapping budgets are resolved by that same priority before counting days. Grouped months add their budgets; partial months are prorated by the number of days in the configured month, and selected months are respected. Merged categories combine their configured budgets. A category without an amount in the selected budget is not highlighted.

In the Expenses chart, **Show budget** outlines each category's monthly budget in a similar category color. Switching **Stacked** on or off also switches off **Show budget**; it can then be enabled manually in either mode. Its automatic vertical scale uses the visible months and updates while scrolling; a manually entered axis maximum still takes precedence. The same category order is used in stacked and separate bars.

In **Supercategories**, the vertical axis defaults to 100%. Click its maximum to enter another positive percentage; **Auto** restores 100%. The Categories axis retains its own maximum.

The **From** and **To** dates at the top limit the chart, monthly totals, movements, duplicates and their summary to an inclusive period. The separate **Database** range shows the earliest and latest valid movement dates in the database. The default period is the trailing twelve calendar months through today. Enter dates as `YYYY-MM-DD`; either date may be blank. Enter a positive whole number in **Months** to select that many trailing calendar months through today, or choose **All** to clear the period. Changes apply when leaving the field or pressing Enter. Invalid dates, reversed ranges or invalid month counts restore the previous values. A database movement with an invalid date remains visible; when a period is active, the monthly views report that it cannot be filtered and period totals are unavailable.

The top **Movements** count covers the entire database. Income, Expenses and Profit cover the selected period, independently of table filters, chart selections and hidden chart series or categories; they follow the card-refund setting, and Profit is Income minus Expenses. Current is the whole-database balance, including savings and balance adjustments. Counts and selection summaries for each table appear in that table's toolbar and exclude draft rows.

The date controls and summary stay on one line. When space is limited, the movement count, the database date range and then individual totals are hidden as needed; they reappear when the window is widened.

Dates and months are newest first by default. **View > Dates ascending** switches date-based tables, import previews, comparisons and both charts to oldest first; **Dates descending** switches back. The choice is saved locally and applies to newly opened databases and import windows. Invalid dates in import previews remain at the end. Sorting a preview does not change the original source order used when importing.

Monthly and the monthly chart display **Profit** (income minus expenses), income and expenses for periods with income or expenses, independently of column filters. Profit is the first numeric column; optional breakdown columns come last. Columns keep their useful width instead of being automatically squeezed; when several periods are transposed into columns, those columns fill the available width. The first table column stays visible, including row names in transposed mode. Double-click a heading to sort; click it to filter. The chart adapts to the available width and opens at the latest months when scrolling is needed. Each bar shows its amount vertically, rounded to the nearest whole euro (halves away from zero); the table retains cents. Negative profit appears below zero. Income and expenses use their stored types; positive card transactions are counted as income unless the refund-offset option is enabled. Savings, savings withdrawals and balance adjustments are excluded. All movements in the period are included, including duplicate candidates. Use the horizontal scrollbar to see additional months.

The **Expenses** chart shows expenses per category for each month with a consistent colour legend. **Fixed order** is enabled by default and orders categories by their average monthly expense, highest first. Disable it to adapt the order to each month's amounts. Hover over or click a bar to see its category and exact amount. **Stacked** and **SmallGroups** are checked by default; uncheck them for columns or individual categories. Values appear inside bars when they fit, using a smaller font if needed; values that do not fit are hidden, but remain available on hover. In stacked mode, the largest category is at the bottom. The editable grouping threshold defaults to 2%: categories each representing less than that percentage of the selected period's expenses are combined when at least two qualify. Enter a percentage from 0 to 100 and press Enter or leave the field to apply it. **Axis max** is calculated automatically so one or two unusually tall bars do not flatten the others; edit the amount to set it manually, or click **Auto** to restore automatic clipping. Hover or click a clipped bar to retain its exact real amount. The value axis stays visible while scrolling horizontally. Unassigned expenses appear as **Uncategorized**. Both views follow the selected date period and update when assignments change; category expenses exclude income, savings and balance adjustments.

Charts fit the available height without vertical scrolling. Move the divider to give them more space; long category legends use columns and their own horizontal scrollbar.

Expand **New movement** below the table to add a movement with date (`YYYY-MM-DD`), type, description and a positive amount. **Tools > Find duplicates...** opens the duplicates window for the active database, whose name or path is displayed in the window. It compares movements within the selected period by date, type, description and amount; account does not prevent duplicate detection. One row is kept as a reference and the others are shown: three identical rows produce two candidates. Ctrl-click selects or deselects nonconsecutive rows. Alt-click selects cells for summaries, and Alt-click a heading selects that column. **Matches** identifies the oldest database movement used as reference. Matching rows may represent distinct movements.

In **Movements**, **Duplicates** or **MovementsSelected**, double-click an Amount to edit it inline. Double-click a Category cell to open its editor, or click the cell and start typing. The editor matches existing category names without regard to case; choose a suggestion or press Enter to use the first match. An empty value removes the assignment, and Escape cancels the edit. The change applies to all movements with that exact description, not every description in a reduced concept group. Right-click any movement for **Delete movement...**.

**Budgets** contains the reusable categories saved in the database; use **Add Category** to enter a name in a dialog, or click the blank last row and enter a name there. In a movement table, typing a category that does not exist asks for explicit confirmation before creating it and applying the assignment. Each category keeps a color in the database; double-click its **Color** cell to choose a new color, which updates the Expenses chart immediately and survives database reopen. Right-click a category and select **Delete** to remove it and clear its assignments after confirmation. In the Budgets table, Ctrl+C copies the selected name and Ctrl+V adds one or more category names, one per line; duplicates are rejected. **Concepts** lists each distinct movement description in the entire database, irrespective of the selected period. Unassigned concepts and groups with unassigned members appear first when the list is loaded; assigning a category does not move the row. Use Ctrl or Shift to select multiple concepts, then click a selected row's **Category** cell or paste one copied category to assign the entire selection. Sorting a column overrides the initial order. **Uncategorized** counts visible rows with at least one unassigned description, respecting the reduced mode and filters. Click its **Category** cell to choose a category from the dropdown, or choose the blank entry to remove an assignment. Typing filters existing categories without regard to case, preferring names that start with the typed text; Enter or leaving the cell chooses the first match. Add new categories in **Budgets**. Ctrl+C copies the selected concept cell; Ctrl+V on a selected concept or its category dropdown assigns one existing category from the clipboard to the whole reduced group. Assignments appear in **Movements** and **Duplicates** for every exact matching description, including future imports. Different movement spelling or capitalization means a different concept.

The Budgets order selector offers **OrderByAmount** (descending expense total for the selected period) and **OrderByUser**. Drag rows to set a manual order; it is saved per database and also controls the Expenses legend and bar segments. A grouped small-categories block remains separate.

Right-click a category and choose **Check movements** to show all movements assigned to that category in the database, regardless of date, movement type or chart filters.

In **Concepts**, the description column is read-only. Clicking a category cell opens its list immediately; typing filters the list, and Enter or Tab saves the category and moves to the next row's category.

Click a category name in the **Expenses** legend to open all matching movements from the selected period in **MovementsSelected**. Click Income, Expenses or Profit in the **General** legend for all corresponding movements. Ctrl+double-click an expense category name to rename it everywhere; double-click a swatch to change its color. General chart legend swatches can be recolored and the colors are saved. In **Budgets**, right-click a category to merge it into another. A merged category keeps its original name and assignments; its expenses are shown with the target category until you select **Unmerge**. **Concepts** lists each distinct movement description in the entire database, irrespective of the selected period. Unassigned concepts and groups with unassigned members appear first when the list is loaded; assigning a category does not move the row. Sorting a column overrides the initial order. **Uncategorized** counts visible rows with at least one unassigned description, respecting the reduced mode and filters. Click its **Category** cell to choose a category from the dropdown, or choose the blank entry to remove an assignment. Typing filters existing categories without regard to case, preferring names that start with the typed text; Enter or leaving the cell chooses the first match. Add new categories in **Budgets**. Ctrl+C copies the selected concept cell; Ctrl+V on a selected concept or its category dropdown assigns one existing category from the clipboard to the whole reduced group. Assignments appear in **Movements** and **Duplicates** for every exact matching description, including future imports. Different movement spelling or capitalization means a different concept.

**Auto assign** in **Concepts** first checks category rules against the original descriptions in each group, then the saved category reference, and finally saved category names appearing as complete words in the displayed concept. Use **Import reference...** to paste an external table with any number of columns: prepare it, choose the **Concept** and **Category** columns, select the rows and save. The selected mappings replace the previous reference and remain in the active SQLite database; when no saved reference exists, `lib/data/categoryReference.tsv` remains the fallback. Reference matching prefers exact descriptions, then the longest complete-word match of at least four characters. Conflicting matches are skipped. Matching ignores capitalization, accents and punctuation. The review table reports how many unassigned concepts will be assigned and how many will remain empty, then shows each original description, its current category and the proposed category. New assignments are marked **Apply Yes**; changes to existing categories are marked **Apply No** and highlighted. Select rows and use **Apply Yes** or **Apply No**, then choose **Accept changes** to apply the marked rows or **Cancel** to leave everything unchanged. New categories are created only when the corresponding assignments are accepted. Changes to the database, rules or reference invalidate the affected review. Concept records and assignments remain saved if their movements are deleted; **Concepts** shows descriptions with current movements.

**Tools > Movement Decomposition...** always works with parent movements. Select one or several parent rows, then choose a child database from the databases already open, a saved SQLite file, or **Manual split only**. Child movements are assigned to the latest selected parent on or before their date. Every child movement and factor is visible in the preview and selected by default; use the Use cell, change its factor, or choose **Do not use selected**. Removed child movements are no longer added. Parent movements without matching child rows stay visible with blank New date/New concept/New amount fields and remain unchanged. Manual split creates equal exact-cent parts that can be edited. Applying stores reversible references to the complete original parent and replaces only movements with approved detail rows; a final remainder keeps the original concept and any remaining amount. Split rows are marked **Split from #...** and offer **Undo split** to restore the exact original movement.

Use **Tools > Reduce concepts...** to add a text pattern, an optional reduced name and an optional category; each rule has a saved ID. For example, `bar` with category `OCIO` proposes that category when **Auto assign** is used. A blank reduced name defaults to the pattern. Click a rule's category cell to edit it in a popup, or select a rule and use **Update selected** to edit all its fields; a new category is added to the category list. Deleting a category clears it from its rules. An Amazon rule is included initially and can be edited or deleted. Patterns match anywhere in a description, ignoring capitalization, accents and punctuation. **Concepts** starts in **Reduced** mode, grouping matching descriptions under their reduced name; uncheck **Reduced** to show them separately. Without matching rules, it also groups equivalent spelling and punctuation and removes a long numeric reference at the beginning (with optional `N`), a final `ID`/`REF` reference, a final `N`, `Nº`, `No.` or `NUMERO` followed by a number, or a long mixed letter-and-number reference. It also groups at least three descriptions starting with a single-word reference when their reference categories agree. Other automatic groups require at least two distinct descriptions; plain numeric suffixes are retained because they can identify different establishments. The counter shows the number of visible concepts in the selected mode. Conflicting rules with different reduced names leave the description unchanged. Changing a group's category applies it to all its original descriptions; `<Multiple>` indicates different existing categories and does not change them unless edited. The original movements are never changed.

An `amazon` reduction rule also recognizes the standalone misspelling `amazo`.

**Show accepted** is off by default, so only unaccepted candidates are displayed. Check it to include accepted movements. Unaccepted rows are red and accepted rows are green; rows are initially ordered by date, and sorting a column overrides this order. Acceptance is saved in the database and persists across restarts. **Find all duplicates**, beside **Show accepted** in the duplicates window, refreshes the list and includes accepted movements. Select multiple rows using Ctrl or Shift, or use **Select all**, then accept, unaccept or delete them. New identical movements can be flagged even if another was previously accepted.

All tables support column filtering and sorting: click a header to choose values or a date range; double-click it to toggle sort direction. Ctrl+click adds or removes cells and Alt+click on a header selects that visible column. The blue selection summary sums every numeric value selected; a normal row selection sums its amount column. Filters can be combined. Hidden rows and cells are removed from the blue selection total to prevent stale or accidental bulk changes.
The **Account** column is hidden by default in movement and comparison tables; it remains available from **Columns...**. Ctrl+click adds or removes cells and Alt+click on a header selects that visible column. The blue selection summary sums every numeric value selected; a normal row selection sums its amount column. Filters can be combined. Hidden rows and cells are removed from the blue selection total to prevent stale or accidental bulk changes.

The blue selection summary in **Movements**, **Duplicates** and both comparison tables counts selected rows and sums their displayed amounts. The bank preview retains the original signs; the movement and comparison-result tables sum their displayed positive amounts. Empty or invalid selected amounts are excluded and counted.

Import previews count visible rows and sum the selected amount column, retaining its signs; blank or invalid amounts are excluded and counted separately.

The editable Balance field shows the total saved adjustment across all dates:

- **Saved** = savings minus savings withdrawals.
- **Profit** = income minus expenses in the selected period.
- **Current** = total income minus expenses minus saved, plus balance adjustments.

These values can be negative. The **Balance adjustment** field loads the saved total adjustment, or zero in a new database. Enter a signed adjustment and press Enter or leave the field to save it. Each change is recorded as a dated **Balance adjustment** movement; together these affect Current without changing income, expenses or bank-statement comparisons. Adjustments remain visible and can be deleted like other movements. A new unsaved database must still be saved.

## Data and backups

At startup the last opened or saved database is reopened. If it is missing, an empty in-memory session starts without prompting. **File > New** also starts an empty session without changing the previous database. **File > Save** asks for a filename and location only when the session has no file, suggesting `movements.sqlite3`. Before leaving a modified unsaved session, the application asks whether to save it.

Changes to saved databases are recorded immediately. **File > Open...** opens an existing database; **File > Save** saves the active database without asking for a path. **File > Save As...** creates a copy and makes it active without overwriting existing files.

**File > Clear...** deletes every movement in the active database, including filtered-out rows, after confirmation. This takes effect immediately and cannot be undone. Use **File > New** to start afresh while keeping the previous database.

Files in Google Drive or similar services may sync. Close the application before copying a database for backup, and avoid opening or modifying the same synced database on multiple computers simultaneously.

## Test

From `Expenses`:

```powershell
& "$env:LOCALAPPDATA\Expenses\venv\Scripts\python.exe" -m unittest tests.testExpenses tests.testSheet tests.testImport tests.testEnvironment tests.testGeneric tests.testMaterials
```
On Windows, the Tkinter test modules automatically run on a private desktop, including when individual tests are run directly. Their windows do not appear on the user's desktop. For standalone GUI test scripts, call `isolateTestDesktop()` from `code/testing/isolateTestDesktop.py` before creating any Tk windows.
- **View > Table visualization** controls alternate row colors, category colors in text or cell backgrounds, column borders, and Auto/On/Off column auto-adjustment for all tables.
- Shift-clicking the Month column in Monthly selects a complete range and shows the selected monthly sum in blue.
- Double-click a movement concept to edit its display name inline while preserving the original bank description for comparison.
- Double-click a category to edit its name and color together. The Merged into column shows the category itself when it is not merged.
- Budgets includes a default **Budget (All dates)** column. Double-click a budget cell to set an amount. **Add Budget** suggests consecutive names and creates another column with a start and end date; **Never** leaves the start open or automatically ends the budget before the next one.
