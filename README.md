# InboundIQ ML Lab

InboundIQ ML Lab is a standalone learning project, not the production InboundIQ application. The original lab prepares fictional purchase orders (POs) for four prediction tasks: late or on time, days late, cases received, and transit duration. The revised goal adds a central forecast: **how many cases will arrive at each distribution centre (DC), on each day, for each product category, based on information known at the time of the forecast**.

**Status: revised Phase 3 — data validation and dictionary are ready for review.** See the [revised data architecture](docs/revised_data_architecture.md) and [data dictionary](docs/data_dictionary.md) for the linked tables and field meanings. No inbound forecast, trained model or evaluation score exists yet.

## What the revised lab will represent

- **Planning:** planners and buyers, replenishment plans, the daily MABD plan, and planned arrivals that do not yet have a PO.
- **Order to receipt:** supplier records, multi-line POs, and acknowledgements that confirm a quantity and ship date (`revised_sta`). Suppliers choose the carrier for each shipment reported in an ASN, and dock appointments schedule its arrival. Partial goods receipts (GRNs) record what the DC actually received.
- **DC operations and history:** doors, chambers and receiving capacity, plus prior-year receipts aligned by fiscal calendar and holidays. GRNs update the daily WMS inventory snapshot by DC and SKU. That snapshot is for reporting, not a forecast input.
- **Forecast outputs and feedback:** forecasts as of planning, confirmation, shipment and dock scheduling; capacity breaches, rule-based recommendations, and accuracy against posted receipts. Supplier performance weights confidence in open and acknowledged cases, and past accuracy can correct forecast bias. Both use only history available before the snapshot cutoff. Accepted dock recommendations create a replacement booking; suggestions alone do not change it.

Ordered, acknowledged and shipped cases are stages of the same flow, so the forecast must not simply add them together. The [three design defaults](docs/revised_data_architecture.md#revised-phases-and-design-defaults) explain which dates count, why a posted receipt links to a PO line in the first dataset, and what happens when last year had no fiscal week 53.

## Phase 1: Set up on Windows

Use Windows 10/11 with 64-bit Python 3.12. Open the project folder in your editor, then open a PowerShell terminal at the project root (the folder containing `main.py`).

```powershell
py -3.12 --version
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

A virtual environment is a local Python workspace. It keeps this project's libraries separate from other projects. Activation makes the terminal's `python` use that workspace; you may see `(.venv)` in your prompt. In a new terminal, activate the existing environment again instead of reinstalling everything.

If PowerShell says script execution is disabled, you can allow the activation script for the **current terminal only**, if local policy permits:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
```

If policy still blocks activation, use the virtual environment's Python directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

A successful check prints Python 3.12, each installed library's version, `OK` beside each required folder, and `Phase 1 check passed.` A missing library or folder is reported by name.

The optional automated checks exercise the environment check, generator and preprocessing without writing project datasets:

```powershell
python -m unittest discover -s tests
```

## Revised Phase 2: Generate the linked CSVs

From the project root in PowerShell with the Python 3.12 environment activated:

```powershell
python -m src.data_generation.generate_data
Get-ChildItem .\data\raw\*.csv
Import-Csv .\data\raw\purchase_order_lines.csv | Select-Object -First 5
Import-Csv .\data\raw\goods_receipts.csv | Select-Object -First 5
python -m unittest discover -s tests
```

If activation is blocked, use `.\.venv\Scripts\python.exe -m src.data_generation.generate_data`. The generator prints the file names and row counts. It rewrites the same named files on a rerun; the fixed seed gives the same dataset with the same code and dependencies. CSVs are local and ignored by Git.

**How to explore:** Pick a `po_id` in `purchase_orders.csv` and look up its rows in `purchase_order_lines.csv`. Now use a `po_line_id` to follow its acknowledgement, shipment notices and receipts. A PO line can have several shipments and receipts. A blank ASN link on a GRN means the receipt was recorded without a matching shipment notice; it does not mean zero cases shipped. A planned arrival may have no PO, or only part of its cases may appear in `planned_arrival_po_allocations.csv`.

| File | What it does |
| --- | --- |
| `src/data_generation/generate_data.py` | Uses NumPy and Pandas to generate linked plans, orders, bookings and receipts. Receipt history then supplies actual prior-year totals, supplier performance and WMS stock snapshots. |
| `src/utils/config.py` | Shares the output folder, seed and approximate PO header count. The transaction count spans several tables, not 50,000 rows in every file. |
| `tests/test_generate_data.py` | Checks identifiers, links, balances, event order, derived outputs and repeatability. This is a smoke test, not the full Phase 3 data-quality report. |
| `tests/legacy_purchase_orders.json` | Small, fixed flat-format examples for the existing preprocessing tests while those modules await their Phase 5 update. |

The synthetic fiscal calendar uses ISO weeks with 4-4-5 period grouping. An observed receipt date is kept separately from physical arrival and posting time. The generator adds no actual receipts on or after January 1, 2025, although planned arrivals, due dates and appointments can extend into the future. WMS stock is a receipt-only teaching snapshot for selected stocked SKUs; it does not simulate reservations or outbound movements and is not a forecast input.

**Scope:** Forecast snapshots, inbound forecasts, capacity breaches, recommendations and forecast accuracy depend on later phases and are not generated here. The original flat generator was replaced; it no longer writes `synthetic_purchase_orders.csv`. The original cleaner, feature module and notebooks still expect that flat schema and will not read the linked tables. Keep any previously generated flat CSV only for historical reference; use the new CSVs to review Phase 2. The project does not yet train models.

## Revised Phase 3: Validate the linked data

After generating the CSVs, run these commands from the project root in PowerShell:

```powershell
python -m src.validation.validate_data
Get-Content .\reports\data_quality_report.md
Import-Csv .\reports\data_quality_checks.csv | Where-Object Status -eq FAIL
python -m unittest discover -s tests
```

- `src/validation/validate_data.py` tests the files without changing them. A duplicate primary key means two records claim the same identity; a broken foreign key means a row points to a record that doesn't exist. The validator also checks event dates, quantities and totals against the original receipts. A failed check returns exit code 1 and still writes the reports.
- `src/validation/schema.py` describes each file's grain (what one row means), keys, types and allowed blanks. Run `python -m src.validation.schema` to regenerate [the data dictionary](docs/data_dictionary.md) after updating the schema.
- `tests/test_validate_data.py` checks known-good data and deliberately broken inputs. The reports are local and ignored by Git. Intentional missing ASNs, multiple partial receipts and long transit delays are explained separately from failures.

Phase 3 checks when source records became available. Testing whether the forecast itself uses only data known at each snapshot, as well as forecast totals, capacity breaches and forecast accuracy, is pending Phase 4.

## Where things live

| Folder | Role |
| --- | --- |
| `data/raw/` | Linked CSVs from the synthetic generator. |
| `data/processed/` | Cleaned data and prepared inputs for models. |
| `notebooks/` | Jupyter notebooks for exploration and feature engineering; the model notebook is still a placeholder. |
| `src/data_generation/` | Produces fictional orders and shipments. |
| `src/preprocessing/` | Legacy flat-format cleaner and feature code; update planned in Phase 5. |
| `src/models/` | Keeps training code separate for each prediction problem. |
| `src/evaluation/` | Measures and compares how well the predictions work. |
| `src/visualization/` | Turns results and errors into charts. |
| `src/utils/` | Holds settings shared across the lab. |
| `src/validation/` | Validates the linked CSVs and documents their fields. |
| `artifacts/models/` | Stores trained models so they can be loaded without retraining. |
| `artifacts/evaluation_results/` | Stores calculated metrics and model comparison tables. |
| `reports/` | Holds written findings and figures. |
| `tests/` | Checks the setup, linked synthetic data and legacy preprocessing. |

The Python files in the future-phase folders are placeholders. Empty output folders contain a `.gitkeep` file so Git includes the folder without including generated results.

### Revised folder plan

| Path | Planned role |
| --- | --- |
| `docs/` | Architecture and the data dictionary for the linked CSVs. |
| `data/raw/` | Separate CSVs for the linked source entities, replacing the old flat PO input. |
| `src/data_generation/`, `src/preprocessing/` | Evolve the existing generator and preprocessing entry points; no second competing pipeline. |
| `src/forecasting/` | New rule-based baseline and snapshots, independent of fitted models. |
| `data/processed/` | As-of snapshots, PO and DC feature tables, and derived outputs such as capacity breaches and forecast accuracy. |
| `src/models/`, `src/evaluation/`, `src/visualization/` | PO and DC model experiments, metrics and charts. |
| `artifacts/`, `reports/` | Saved models, metric results, data-quality reporting and charts. |

## What each setup file teaches

| File | What it does and why |
| --- | --- |
| `README.md` | Explains how to run the lab and what to learn in each phase. |
| `requirements.txt` | Lists exact versions of the direct dependencies. For example, `numpy==1.26.4` tells pip to install that version rather than the latest one. |
| `main.py` | Uses Python's standard library to check the Python version, import each dependency and verify the folders. For example, it checks the `scikit-learn` package using its import name, `sklearn`. Check setup first so a missing package doesn't interrupt your first experiment. |
| `src/utils/config.py` | Uses `pathlib` to define paths relative to the project. The generator uses its raw data path, PO header count and seed of 42 to reproduce the same fictional records. |
| `.gitignore` | Keeps local environments, caches, datasets and generated outputs out of version control. |
| `tests/test_environment.py` | Uses Python's built-in `unittest` to simulate a complete setup and missing items. It checks the script's response without needing to train a model. |

## What the libraries are for

| Library | Where we'll use it |
| --- | --- |
| pandas | Work with tables; for example, count orders by supplier. |
| NumPy | Work with numerical arrays and generate reproducible synthetic values. |
| scikit-learn | Prepare data, train baseline models such as Logistic Regression, and measure prediction quality. |
| CatBoost | Try a tree-based model that can handle categories such as supplier IDs directly. |
| XGBoost | Try another tree-based model to compare with the baseline. |
| Matplotlib | Draw charts, such as a histogram of delay days. |
| Seaborn | Build statistical charts, such as a plot comparing delay distributions by transport mode. |
| Joblib | Save and reload fitted models for later experiments. |
| Jupyter | Run and explain small steps in notebooks while inspecting their tables and plots. |

## Phase tracker

**Original lab:** Phase 1 (setup) is complete. The original flat generator has been replaced; the preprocessing code and notebooks remain as a reference until they are updated for linked data.

| Revised phase | Status | What you'll learn |
| --- | --- | --- |
| 1. Inspect and propose | Approved | See how the connected entities address the gaps in the flat PO dataset. |
| 2. Generate relational data | Complete, approved | Inspect linked CSV tables produced from a fixed seed. |
| 3. Validate and document data | Complete; ready for review | Check dates, quantities and keys; read the data dictionary. |
| 4. Build baseline and snapshots | Not started | Estimate inbound volumes without counting the same cases twice. |
| 5. Prepare model inputs | Not started | Create PO and DC features from only what was known at each cutoff. |
| 6. Train and compare PO models | Not started | Predict delay, days late, received cases and transit time. |
| 7. Train and compare DC models | Not started | Forecast daily inbound cases by DC and category and compare to the baseline. |
| 8. Evaluate and report | Not started | Measure errors on held-out data and explain the charts. |

Review the Phase 3 validation results before approving Phase 4 forecasting.
