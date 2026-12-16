# InboundIQ ML Lab

InboundIQ ML Lab is a standalone learning project, not the production InboundIQ application. We'll use fictional purchase orders (POs) to learn how models predict whether an order will arrive late, how many days late it will be, how many cases will arrive, and how long the shipment will take.

**Phase 1 checks the workspace. Phase 2 generates a fictional dataset for inspection.** Neither phase trains models or produces scores.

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

The optional automated checks exercise the environment check and the generator without writing a dataset to disk:

```powershell
python -m unittest discover -s tests
```

## Phase 2: Generate and inspect the purchase orders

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

For example, a retailer might order 500 cases, the supplier confirms 480, ships 400 in a partial shipment and the warehouse receives only 390. Only 390 is the target for received cases; these four quantities are not interchangeable. This dataset is the input to the later exploration phase, where you'll examine patterns and decide how to handle missing or unusual values.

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

## Where things live

| Folder | Role |
| --- | --- |
| `data/raw/` | Original synthetic purchase-order data from the generator. |
| `data/processed/` | Cleaned data and prepared inputs for models. |
| `notebooks/` | Jupyter notebooks for data exploration, feature engineering and model experiments. They contain only phase notes for now. |
| `src/data_generation/` | Produces fictional orders and shipments. |
| `src/preprocessing/` | Cleans data and builds features (the inputs a model sees). |
| `src/models/` | Keeps training code separate for each prediction problem. |
| `src/evaluation/` | Measures and compares how well the predictions work. |
| `src/visualization/` | Turns results and errors into charts. |
| `src/utils/` | Holds settings shared across the lab. |
| `artifacts/models/` | Stores trained models so they can be loaded without retraining. |
| `artifacts/evaluation_results/` | Stores calculated metrics and model comparison tables. |
| `reports/` | Holds written findings and figures. |
| `tests/` | Checks the environment checker and synthetic-data generator. |

The Python files in the future-phase folders are placeholders. Empty output folders contain a `.gitkeep` file so Git includes the folder without including generated results.

## What each Phase 1 file teaches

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

| Phase | Status | What you'll learn |
| --- | --- | --- |
| 1. Project setup and requirements | Complete | Create an isolated environment and verify the tools. |
| 2. Synthetic data | Complete; ready for your review | Generate 50,000 purchase orders and inspect the dataset before preprocessing. |
| 3. Exploration and preprocessing | Not started | Explore missing values and outliers; prepare only inputs available at the time of prediction. |
| 4. First ML model | Not started | Train and evaluate a baseline for predicting late orders. Review the results before adding more models. |
| 5. Remaining model experiments | Not started | Add and evaluate models one at a time for the four prediction problems. |
| 6. Compare, visualize and save | Not started | Compare measured results, explain the charts and save trained models. |

Stop after Phase 2 and review the dataset before approving exploration and preprocessing.
