# InboundIQ ML Lab

InboundIQ ML Lab is a standalone learning project, not the production InboundIQ application. We'll use fictional purchase orders (POs) to learn how models predict whether an order will arrive late, how many days late it will be, how many cases will arrive, and how long the shipment will take.

**Phase 1 sets up the workspace and checks that Python can load the libraries.** It does not generate data, train models or produce scores.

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

The small automated checks are optional; they exercise success and failure without generating data:

```powershell
python -m unittest discover -s tests
```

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
| `tests/` | Checks that the setup script reports both success and problems. |

The Python files in the future-phase folders are placeholders. Empty output folders contain a `.gitkeep` file so Git includes the folder without including generated results.

## What each Phase 1 file teaches

| File | What it does and why |
| --- | --- |
| `README.md` | Explains how to run the lab and what to learn in each phase. |
| `requirements.txt` | Lists exact versions of the direct dependencies. For example, `numpy==1.26.4` tells pip to install that version rather than the latest one. |
| `main.py` | Uses Python's standard library to check the Python version, import each dependency and verify the folders. For example, it checks the `scikit-learn` package using its import name, `sklearn`. Check setup first so a missing package doesn't interrupt your first experiment. |
| `src/utils/config.py` | Uses `pathlib` to define paths relative to the project and stores settings for later phases. Phase 2 can reuse the 50,000-record setting and the seed of 42. With the same generator code and seed, we can reproduce the same fictional records. |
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
| 2. Synthetic data | Awaiting your approval to start | Generate about 50,000 purchase orders and inspect the dataset before preprocessing. |
| 3. Exploration and preprocessing | Not started | Explore missing values and outliers; prepare only inputs available at the time of prediction. |
| 4. First ML model | Not started | Train and evaluate a baseline for predicting late orders. Review the results before adding more models. |
| 5. Remaining model experiments | Not started | Add and evaluate models one at a time for the four prediction problems. |
| 6. Compare, visualize and save | Not started | Compare measured results, explain the charts and save trained models. |

Stop after Phase 1 and review the setup before approving Phase 2.
