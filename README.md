# InboundIQ ML Lab

InboundIQ ML Lab is a standalone learning project, not the production InboundIQ application. The original lab prepares fictional purchase orders (POs) for four prediction tasks: late or on time, days late, cases received, and transit duration. The revised goal adds a central forecast: **how many cases will arrive at each distribution centre (DC), on each day, for each product category, based on information known at the time of the forecast**.

**Status: revised Phase 1 — architecture approved.** The original generator and preprocessing still work with the flat PO dataset. No relational generator, inbound forecast, trained model or evaluation score exists yet. See the [revised data architecture](docs/revised_data_architecture.md) for the approved tables, relationships and proposed forecast logic.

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

## Original lab: generate and inspect the flat PO dataset

From the project root in PowerShell, with the environment from Phase 1 activated:

```powershell
python -m src.data_generation.generate_data
Import-Csv .\data\raw\synthetic_purchase_orders.csv | Select-Object -First 5 -Property po_number, supplier_id, transport_mode, ordered_cases, confirmed_cases, shipped_cases, actual_received_cases, delay_days
```

The generator writes **50,000 rows** to `data/raw/synthetic_purchase_orders.csv`. Re-running it overwrites the file with the same data when the code, dependencies and seed stay the same. Git ignores the CSV; generate it locally rather than downloading it from the repository. If activation is blocked, run the generator with the virtual environment's Python:

```powershell
.\.venv\Scripts\python.exe -m src.data_generation.generate_data
```

For a quick check of the saved file with Pandas:

```powershell
python -c "import pandas as pd; df = pd.read_csv('data/raw/synthetic_purchase_orders.csv', parse_dates=['po_creation_date', 'expected_delivery_date', 'dispatch_date', 'actual_arrival_date'], dtype={'confirmed_cases': 'Int64'}); print(df.shape); print(df.dtypes); print(df['is_delayed'].value_counts()); print(df.isna().sum().loc[lambda count: count > 0])"
```

### What the generator does

`src/data_generation/generate_data.py` uses NumPy to draw repeatable values and Pandas to put them into a table and write the CSV. Each row represents one PO and its one tracked shipment; the orders were created in 2022–2024. The generator gives 24 fictional suppliers different starting profiles instead of making every order independent. For example, a supplier can usually dispatch on time but often ship fewer cases than ordered. Longer routes and transport mode affect transit time; carriers and year-end congestion add delays. A few rare major disruptions produce unusually long trips. Blanks in confirmed cases and carrier delay history imitate gaps in source data; a blank confirmed quantity is not a zero.

For example, a retailer might order 500 cases, the supplier confirms 480, ships 400 in a partial shipment and the warehouse receives only 390. Only 390 is the target for received cases; these four quantities are not interchangeable. The original preprocessing uses this dataset to examine patterns and decide how to handle missing or unusual values.

`tests/test_generate_data.py` uses Python's built-in `unittest` to check the generator without training anything. It checks examples of business rules, such as a shipment never arriving before dispatch, and confirms that using the same random seed gives the same table. These checks help catch bad data before you explore or model it.

### Column guide: use only what you know at prediction time

Each stage can also use information from earlier stages. The latest value in a CSV is not necessarily available when the business would need a prediction.

| First available | Columns | Meaning |
| --- | --- | --- |
| PO creation | `po_number`, `po_creation_date`, `product_category`, `destination_dc`, `ordered_cases` | The order identifier, date, what was ordered, where it should go and the requested case count. Identifiers are mainly for tracking, not default model inputs. |
| PO creation | `expected_delivery_date`, `planned_lead_time_days` | The **original** expected date and planned days from order to delivery, not revised estimates or actual outcomes. |
| PO creation | `supplier_id`, `supplier_country`, `supplier_reliability_score`, `supplier_historical_avg_delay_days`, `supplier_historical_fill_rate`, `supplier_partial_delivery_frequency`, `supplier_lead_time_variability_days` | Supplier identity and country, plus starting scores for on-time reliability, typical delay, the share of cases filled, how often shipments are partial, and the spread in lead times. Scores and rates are proportions from 0 to 1; delay and variability are in days. These fictional profiles exist before the first simulated PO; they are **not** computed from future outcomes in this CSV. |
| Supplier confirmation | `confirmed_cases` | How many cases the supplier says it can deliver, if confirmation is recorded. |
| Dispatch | `shipment_id`, `dispatch_date`, `transport_mode`, `carrier_id`, `origin_country`, `destination_country`, `distance_km`, `carrier_historical_delay_days`, `shipped_cases` | Details from the actual shipment booking and dispatch record: mode (Road, Air or Ocean), route, carrier's prior delay profile and the number of cases sent. The countries are known indirectly from the supplier and DC in this simulation; the columns in this group represent the actual shipment record. |
| After arrival | `actual_arrival_date`, `actual_received_cases`, `actual_transit_duration_days`, `delay_days`, `is_delayed` | Receiving outcomes and prediction targets. Transit is arrival minus dispatch. Delay days is arrival minus original expected delivery, with early or on-time orders set to zero. The label is 1 for positive delay and 0 otherwise. |

Using a receiving outcome to predict another outcome on the same order would give the model information from the future. This is **data leakage**: for example, a model using the actual arrival date to predict whether a PO is late would already have the answer. At PO creation use only the creation-stage fields; add confirmed cases after confirmation and shipment fields only at dispatch. In a real dataset, calculate any supplier/carrier historical features from orders or shipments completed before the cutoff. An ETA can later be made by adding *predicted* transit days to the dispatch date (e.g., 5 predicted days after May 10 gives May 15).

## Original lab: explore, clean and build features

From the project root in PowerShell, with the Phase 1 environment activated:

```powershell
python -m src.data_generation.generate_data
python -m src.preprocessing.clean_data
python -m src.preprocessing.feature_engineering
python -m jupyter nbconvert --to notebook --execute --inplace notebooks/01_data_exploration.ipynb notebooks/02_feature_engineering.ipynb
python -m unittest discover -s tests
```

Open the notebooks in your editor or start Jupyter from the same terminal:

```powershell
python -m jupyter lab
```

| File | What to look for |
| --- | --- |
| `notebooks/01_data_exploration.ipynb` | Pandas inspects the column types, blanks, repeats and distributions. Matplotlib and Seaborn plot supplier volume, delay, fill rate, transport mode and numeric correlations. Figures are written to `reports/`. |
| `src/preprocessing/clean_data.py` | Pandas validates the raw data and writes `data/processed/cleaned_purchase_orders.csv`. If 100 cases were ordered and the supplier usually fills 92%, a blank confirmation is estimated as 92, not zero. Carrier blanks get the mode median, with the overall median as a fallback. Flags retain where estimates were used. |
| `src/preprocessing/feature_engineering.py` | Pandas turns dates, quantities and route information into inputs, such as the confirmed share of the order. The module writes `data/processed/engineered_purchase_orders.csv` and defines the inputs and target for each task. Use those lists rather than passing every column in the CSV. |
| `notebooks/02_feature_engineering.ipynb` | Walks through the cleaning, feature lists and time split. It demonstrates scikit-learn transformers and shows how to format CatBoost inputs without fitting a prediction model. |
| `tests/test_preprocessing.py` | Uses `unittest` to check imputation, duplicate rejection, outlier retention, stage boundaries, preprocessing and the time split. |

The cleaner flags unusually high values above the 99th percentile and values outside the IQR fences (1.5 times the spread of the middle half, below or above it). It keeps those orders: a disruption can be rare and still be exactly what the eventual model needs to learn. The flags are for inspection, not predictive inputs.

| Prediction | What it may use | Target |
| --- | --- | --- |
| Delay classification | Order and supplier information at PO creation | `is_delayed` |
| Delay days | Order and supplier information at PO creation | `delay_days` (zero includes on-time and early orders) |
| Received cases | PO creation inputs plus confirmation information | `actual_received_cases` |
| Transit duration | Earlier inputs plus shipment information at dispatch | `actual_transit_duration_days` |

The engineered table puts the carrier gaps back: the median in the cleaned table uses all rows and is only for inspection. For modeling, split by date first, then fit the scikit-learn transformer on the older rows and apply it to the newer rows. Both transformers fill missing numbers using the training median and create indicator columns for categories. Linear models also get scaled numbers; trees can use the original units. CatBoost can keep the categories as strings and accept missing numbers.

To review the original pipeline, check unusually long delays and missing values in notebook 01, confirm that neither output drops orders, and use notebook 02 to see what each task can know at prediction time. The generated CSVs and `reports/` figures are local outputs, not tracked by Git. These commands reproduce the original dataset; they do not generate the revised entities or train models.

## Where things live

| Folder | Role |
| --- | --- |
| `data/raw/` | Original synthetic purchase-order data from the generator. |
| `data/processed/` | Cleaned data and prepared inputs for models. |
| `notebooks/` | Jupyter notebooks for exploration and feature engineering; the model notebook is still a placeholder. |
| `src/data_generation/` | Produces fictional orders and shipments. |
| `src/preprocessing/` | Cleans data and builds features (the inputs a model sees). |
| `src/models/` | Keeps training code separate for each prediction problem. |
| `src/evaluation/` | Measures and compares how well the predictions work. |
| `src/visualization/` | Turns results and errors into charts. |
| `src/utils/` | Holds settings shared across the lab. |
| `artifacts/models/` | Stores trained models so they can be loaded without retraining. |
| `artifacts/evaluation_results/` | Stores calculated metrics and model comparison tables. |
| `reports/` | Holds written findings and figures. |
| `tests/` | Checks the environment checker, synthetic-data generator and preprocessing. |

The Python files in the future-phase folders are placeholders. Empty output folders contain a `.gitkeep` file so Git includes the folder without including generated results.

### Revised folder plan

| Path | Planned role |
| --- | --- |
| `docs/` | Architecture now; a data dictionary for all CSVs in Phase 3. |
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
| `src/utils/config.py` | Uses `pathlib` to define paths relative to the project. The generator uses its raw data path, the 50,000-record setting and the seed of 42 to reproduce the same fictional records. |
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

**Original lab:** Phase 1 (setup) is complete. The original flat PO generator and preprocessing are implemented. Those steps do not complete any implementation phase of the revised project.

| Revised phase | Status | What you'll learn |
| --- | --- | --- |
| 1. Inspect and propose | Approved | See how the connected entities address the gaps in the flat PO dataset. |
| 2. Generate relational data | Not started | Produce linked CSV tables from a fixed seed. |
| 3. Validate and document data | Not started | Check dates, quantities and keys; read the data dictionary. |
| 4. Build baseline and snapshots | Not started | Estimate inbound volumes without counting the same cases twice. |
| 5. Prepare model inputs | Not started | Create PO and DC features from only what was known at each cutoff. |
| 6. Train and compare PO models | Not started | Predict delay, days late, received cases and transit time. |
| 7. Train and compare DC models | Not started | Forecast daily inbound cases by DC and category and compare to the baseline. |
| 8. Evaluate and report | Not started | Measure errors on held-out data and explain the charts. |

The [approved architecture](docs/revised_data_architecture.md#revised-phases-and-design-defaults) guides the Phase 2 relational generator.
