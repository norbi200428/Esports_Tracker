"""Map-level Elo ratings for VCT teams, built from the raw Kaggle dataset.

Ratings are updated once per map played, scaled by the round margin, and pulled
halfway back to the mean at the start of each season. Series win probabilities
are derived from the map win probability and the series format (Bo1/Bo3/Bo5).

Raw data: https://www.kaggle.com/datasets/ryanluong1/valorant-champion-tour-2021-2023-data
extracted so that data/raw/vct_YYYY/ and data/raw/all_ids/ exist.

The raw scores.csv files list each season in reverse chronological order, so
series are sorted by vlr.gg match ID before any rating is computed.
"""
import glob
import math
import os

import pandas as pd

KEY = ["Tournament", "Stage", "Match Type", "Match Name"]

# Tuned on the 2024 season, tested on 2025-2026.
DEFAULT_PARAMS = {
    "k": 24,             # rating change per map
    "season_reg": 0.5,   # share of distance to the mean removed at each new season
    "init": 1500.0,      # rating of a team's first appearance
}


def _read_years(raw_dir, subpath):
    frames = []
    for year_dir in sorted(glob.glob(os.path.join(raw_dir, "vct_*"))):
        path = os.path.join(year_dir, subpath)
        if os.path.exists(path):
            year = int(os.path.basename(year_dir).split("_")[1])
            frames.append(pd.read_csv(path).assign(Year=year))
    if not frames:
        raise FileNotFoundError(f"No {subpath} found under {raw_dir}/vct_*")
    return pd.concat(frames, ignore_index=True)


def load_raw(raw_dir):
    """Return (series, maps): decided series in chronological order, and map scores per series."""
    series = _read_years(raw_dir, os.path.join("matches", "scores.csv")).drop_duplicates(KEY)
    ids = _read_years(raw_dir, os.path.join("ids", "tournaments_stages_matches_games_ids.csv"))
    ids = ids.drop_duplicates(KEY)[KEY + ["Match ID"]]
    series = series.merge(ids, on=KEY, how="left").dropna(subset=["Match ID"])

    a, b = series["Team A Score"], series["Team B Score"]
    series = series[a.notna() & b.notna() & (a != b)].copy()
    winner_score = series[["Team A Score", "Team B Score"]].max(axis=1)
    # Bo1 results are stored as round scores (13-x), Bo3/Bo5 as map scores.
    series["Best_Of"] = winner_score.map({1: 1, 2: 3, 3: 5})
    series.loc[winner_score >= 13, "Best_Of"] = 1
    series = series.dropna(subset=["Best_Of"])
    series["Best_Of"] = series["Best_Of"].astype(int)
    series["Team_A_Win"] = (series["Team A Score"] > series["Team B Score"]).astype(int)
    series = series.sort_values("Match ID", kind="stable").reset_index(drop=True)

    maps = _read_years(raw_dir, os.path.join("matches", "maps_scores.csv")).drop_duplicates(KEY + ["Map"])
    maps = maps[(maps["Team A Score"] + maps["Team B Score"]) > 0]
    maps_by_series = {
        key: list(zip(g["Team A"], g["Team A Score"], g["Team B Score"]))
        for key, g in maps.groupby(KEY)
    }
    return series, maps_by_series


def expected(diff):
    """Probability that the higher-rated side wins a map, for a rating difference."""
    return 1.0 / (1.0 + 10 ** (-diff / 400.0))


def series_prob(p_map, best_of):
    """Probability of winning a best-of-N series when each map is won with p_map."""
    need = (best_of + 1) // 2
    q = 1.0 - p_map
    # Win `need` maps, losing j maps first (j < need), last map won.
    return sum(math.comb(need - 1 + j, j) * p_map ** need * q ** j for j in range(need))


def series_logit(elo_diff, best_of):
    p = min(max(series_prob(expected(elo_diff), best_of), 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


class MapElo:
    def __init__(self, k=24, season_reg=0.5, init=1500.0):
        self.k, self.season_reg, self.init = k, season_reg, init
        self.ratings, self.last_season = {}, {}

    def rating(self, team, season=None):
        r = self.ratings.get(team, self.init)
        last = self.last_season.get(team)
        if season is not None and last is not None and season > last:
            r = self.init + (r - self.init) * (1 - self.season_reg)
        return r

    def _start_season(self, team, season):
        if team in self.ratings:
            self.ratings[team] = self.rating(team, season)
        self.last_season[team] = season

    def update_map(self, team_a, team_b, rounds_a, rounds_b):
        ra, rb = self.ratings.get(team_a, self.init), self.ratings.get(team_b, self.init)
        result = 1.0 if rounds_a > rounds_b else 0.0
        margin = math.log1p(abs(rounds_a - rounds_b)) / math.log1p(5)  # 13-8 counts as 1x
        delta = self.k * margin * (result - expected(ra - rb))
        self.ratings[team_a], self.ratings[team_b] = ra + delta, rb - delta

    def fit(self, series, maps_by_series):
        """Process series in order; return pre-match features for every series."""
        rows = []
        for rec in series.to_dict("records"):
            a, b, season = rec["Team A"], rec["Team B"], rec["Year"]
            self._start_season(a, season)
            self._start_season(b, season)
            diff = self.ratings.get(a, self.init) - self.ratings.get(b, self.init)
            rows.append({"Elo_Diff": diff, "Series_Logit": series_logit(diff, rec["Best_Of"])})
            for team_a, rounds_a, rounds_b in maps_by_series.get(tuple(rec[k] for k in KEY), []):
                if team_a != a:
                    rounds_a, rounds_b = rounds_b, rounds_a
                self.update_map(a, b, rounds_a, rounds_b)
        return pd.DataFrame(rows, index=series.index)


def build_features(raw_dir, params=None):
    """Load raw data and return (series with pre-match Elo features, fitted MapElo)."""
    series, maps_by_series = load_raw(raw_dir)
    elo = MapElo(**(params or DEFAULT_PARAMS))
    features = elo.fit(series, maps_by_series)
    return series.join(features), elo
