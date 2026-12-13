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
- team agent compositions;
- a match predictor: pick two teams and a format (Bo1/Bo3/Bo5) to see each team's win probability, plus a table of current team ratings.

The dashboard filters by year and tournament and uses:

- `data/processed/clean_maps_stats.csv`
- `data/processed/clean_agents_pick_rates.csv`
- `data/processed/clean_teams_agents.csv`

### Data cleaning and match prediction

`notebook/01_data_cleaning.ipynb` combines yearly raw VCT datasets, cleans percentage columns, removes aggregate map rows, maps team names, and exports cleaned CSV files to `data/processed/`.

`src/elo.py` builds map-level Elo ratings from the raw match and map scores. Ratings are updated after every map, scaled by the round margin, and pulled halfway back to the mean at the start of each season. Series are processed in vlr.gg match-ID order, because the raw `scores.csv` files list each season in reverse chronological order.

`src/train_model.py` turns the rating gap and series format (Bo1/Bo3/Bo5) into a series win probability, calibrates it with logistic regression on the 2023+ seasons, and saves the model with the current team ratings to `models/map_elo.joblib`. On the held-out 2025-2026 seasons (1,120 top-tier series) it predicts the winner 61.5% of the time, with log-loss 0.657.

`src/model.py` loads that model and predicts:

- Team A or Team B as the winner;
- Team A's win probability.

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
│   ├── raw/                            # Raw VCT data by year (Kaggle, see below)
│   └── processed/
│       ├── clean_maps_stats.csv
│       ├── clean_agents_pick_rates.csv
│       ├── clean_teams_agents.csv
│       └── vct_ml_ready.csv
├── models/
│   └── map_elo.joblib                  # Trained model and current team ratings
├── notebook/
│   └── 01_data_cleaning.ipynb
└── src/
    ├── elo.py                          # Map-level Elo ratings from raw data
    ├── train_model.py                  # Builds ratings, evaluates and saves the model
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

Streamlit will open the dashboard in a local browser window. Use the sidebar to select a year and tournament, then switch between the map, agent, and team tabs. The Match Predictor tab uses `models/map_elo.joblib` (included in the repository); the year and tournament filters do not affect it.

### Train the prediction model

```powershell
python src/train_model.py
```

This needs the raw data in `data/raw/` and prints the held-out accuracy before saving `models/map_elo.joblib`.

### Predict a match

```python
from src.model import predict_teams

winner, team_a_probability = predict_teams("Sentinels", "LOUD", best_of=3)
```

Team names must match the dataset (case-insensitive); unknown teams get the starting rating. To reuse a loaded model, call `load_predictor()`, `match_features(...)` and `predict_match(...)` directly.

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

Raw VCT data comes from the Kaggle dataset [Valorant Champion Tour 2021-2026 Data](https://www.kaggle.com/datasets/ryanluong1/valorant-champion-tour-2021-2023-data). Extract it so that `data/raw/vct_YYYY/` and `data/raw/all_ids/` exist; it includes match, ID, player, and agent-related CSV files. The cleaning notebook exports three consolidated datasets:

- map statistics;
- agent pick rates;
- team-picked agents.

`vct_ml_ready.csv` holds the earlier model's features. It was built in the raw files' reverse-chronological order, so its Elo, form, and head-to-head values partly use later matches within a season; the current model does not use it.

## Notes

- Most CSV files are ignored by Git through `*.csv` in `.gitignore`; tracked datasets may not be reproduced by a fresh clone unless they are supplied separately.
- `matches.csv` is synthetic and intended for testing the CLI.
- The dashboard reads CSV files from `data/processed/`; run or restore the cleaning notebook/exported files before starting it.
- The saved model and processed ML data should be used for experimentation rather than as a guarantee of match outcomes.
