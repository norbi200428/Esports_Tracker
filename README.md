# Esports Tracker

A Python project for exploring Valorant esports data, managing synthetic player match records, and training/predicting match outcomes.

The repository combines:

- a CSV-backed match tracking CLI;
- a Streamlit analytics dashboard for VCT data;
- processed VCT datasets for map, agent, team, and match analysis;
- a Jupyter notebook for cleaning raw VCT data;
- a saved logistic regression model for match prediction.

## Features

### Match tracking CLI

`main.py` provides an interactive menu with two areas:

- **CRUD operations**
  - View all matches
  - View career statistics for a player
  - Create a match
  - Update a match's map, agent, and combat statistics
  - Delete a match after confirmation
- **Search and sort**
  - Search by player ID, map, agent, or result
  - Sort by player ID, map, rounds won, or rounds lost
  - Choose ascending or descending sorting

The CLI stores records in `matches.csv` and recalculates match totals and player metrics through `crud.py`.

### VCT analytics dashboard

`app.py` launches a Streamlit dashboard that visualizes processed VCT data:

- map play counts and attacker/defender win percentages;
- agent pick rates, with map filtering;
- team agent compositions.

The dashboard filters by year and tournament and uses:

- `data/processed/clean_maps_stats.csv`
- `data/processed/clean_agents_pick_rates.csv`
- `data/processed/clean_teams_agents.csv`

### Data cleaning and match prediction

`notebook/01_data_cleaning.ipynb` combines yearly raw VCT datasets, cleans percentage columns, removes aggregate map rows, maps team names, and exports cleaned CSV files to `data/processed/`.

The processed `vct_ml_ready.csv` dataset contains Elo, form, head-to-head, and player-stat advantage features. `src/model.py` loads the saved pipeline from `models/logreg_all_features.joblib` and predicts:

- Team A or Team B as the winner;
- Team A's win probability.

The model is a logistic regression pipeline trained with median imputation and feature scaling.

## Project structure

```text
Esports_Tracker/
├── app.py                              # Streamlit VCT dashboard
├── main.py                             # Interactive match tracking CLI
├── crud.py                             # CSV persistence and match/player utilities
├── generate_data.py                    # Generates synthetic match records
├── matches.csv                         # Synthetic CSV match database
├── requirements.txt                    # Current environment information
├── data/
│   ├── raw/                            # Raw VCT data organized by year
│   └── processed/
│       ├── clean_maps_stats.csv
│       ├── clean_agents_pick_rates.csv
│       ├── clean_teams_agents.csv
│       └── vct_ml_ready.csv
├── models/
│   └── logreg_all_features.joblib     # Trained match prediction pipeline
├── notebook/
│   └── 01_data_cleaning.ipynb
└── src/
    └── model.py                        # Model loading and prediction helpers
```

## Setup

Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install the packages used by the dashboard and prediction module:

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Run all commands from the repository root so relative paths to `matches.csv` and `data/` work correctly.

## Usage

### Generate sample match data

```powershell
python generate_data.py
```

This replaces `matches.csv` with 100 synthetic match records.

### Run the match tracking CLI

```powershell
python main.py
```

The top-level menu provides CRUD operations, search/sort operations, and an exit option.

### Run the VCT dashboard

```powershell
streamlit run app.py
```

Streamlit will open the dashboard in a local browser window. Use the sidebar to select a year and tournament, then switch between the map, agent, and team tabs.

### Use the trained prediction helper

```python
from src.model import load_predictor, predict_match

predictor = load_predictor()
winner, team_a_probability = predict_match({
    "Elo_Diff": 10,
    "Form_Diff": 0.2,
    "H2H_Diff": 1,
    "ACS_Advantage": 5,
    "Rating_Advantage": 0.1,
    "ADR_Advantage": 3,
    "KAST_Advantage": 2,
    "HS_Advantage": 1,
    "FK_Diff_Advantage": 1,
}, predictor)
```

`match_features` must contain the feature names saved with the model. Missing values are handled by the pipeline.

## Match data model

`matches.csv` contains:

| Field | Description |
|---|---|
| `match_id` | Unique synthetic match ID |
| `player_id` | Player identifier |
| `map_name` | Valorant map |
| `character` | Agent name |
| `result` | `Win` or `Lose` |
| `rounds_won` | Rounds won by the player/team |
| `rounds_lost` | Rounds lost |
| `total_rounds` | Sum of rounds won and lost |
| `kills` | Elimination count |
| `deaths` | Death count |
| `assists` | Assist count |
| `headshots` | Headshot count |
| `damage` | Total damage dealt |

Match validation accepts regulation scores (`13-X`, with X <= 11) and overtime scores with a two-round winning margin. CSV updates and deletes are persisted immediately.

## Raw and processed VCT data

Raw VCT data is organized under `data/raw/vct_YYYY/` and includes match, ID, player, and agent-related CSV files. The cleaning notebook exports three consolidated datasets:

- map statistics;
- agent pick rates;
- team-picked agents.

It also creates `vct_ml_ready.csv`, which combines match-level features for modeling.

## Notes

- Most CSV files are ignored by Git through `*.csv` in `.gitignore`; tracked datasets may not be reproduced by a fresh clone unless they are supplied separately.
- `matches.csv` is synthetic and intended for testing the CLI.
- The dashboard reads CSV files from `data/processed/`; run or restore the cleaning notebook/exported files before starting it.
- The saved model and processed ML data should be used for experimentation rather than as a guarantee of match outcomes.
