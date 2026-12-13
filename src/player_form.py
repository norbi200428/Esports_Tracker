"""Pre-match player-stat and form features, built in chronological order.

For each series, a team's lineup is taken from its *previous* series, and each
player's stats are exponentially weighted averages over *earlier* series only,
so no feature uses the match it describes.

EXPERIMENT - not used by the model. On the 2025-2026 holdout (1,120 series,
trained on 2023-2024) these features did not reliably beat map-level Elo alone
(61.5% accuracy, log-loss 0.657): adding them gave 60.8-63.0% accuracy and
log-loss 0.653-0.659 depending on the recency half-life, within noise. Player
stats alone reach 56-59%, but that signal is already captured by Elo.

Usage:
    from elo import build_features
    from player_form import load_player_series, build_player_features
    series, _ = build_features("data/raw")
    features = build_player_features(series, load_player_series("data/raw"))
"""
import os

import numpy as np
import pandas as pd

try:
    from .elo import KEY, _read_years
except ImportError:
    from elo import KEY, _read_years

STATS = {
    "Rating": "Rating",
    "Average Combat Score": "ACS",
    "Average Damage Per Round": "ADR",
    "Kill, Assist, Trade, Survive %": "KAST",
    "Headshot %": "HS",
    "Kills - Deaths (FKD)": "FKD",
}


def load_player_series(raw_dir):
    """Per-player, per-series stats (all maps, both sides) keyed by series."""
    cols = KEY + ["Map", "Side", "Player", "Team"] + list(STATS)
    ov = _read_years(raw_dir, os.path.join("matches", "overview.csv"))
    ov = ov.loc[(ov["Map"] == "All Maps") & (ov["Side"] == "both"), cols + ["Year"]]
    for col in STATS:
        ov[col] = pd.to_numeric(ov[col].astype(str).str.rstrip("%"), errors="coerce")
    ov["Team"] = ov["Team"].astype(str)
    ov = ov.rename(columns=STATS)
    out = {}
    for key, g in ov.groupby(KEY, sort=False):
        out[key] = {team: tg[["Player"] + list(STATS.values())].to_dict("records")
                    for team, tg in g.groupby("Team")}
    return out


def build_player_features(series, player_series, halflife=8, form_halflife=6):
    """Return pre-match feature diffs (Team A minus Team B) for every series."""
    names = list(STATS.values())
    alpha = 1 - 0.5 ** (1 / halflife)
    f_alpha = 1 - 0.5 ** (1 / form_halflife)
    player_avg, player_n = {}, {}
    last_lineup, team_form = {}, {}
    rows = []
    for rec in series.to_dict("records"):
        a, b = str(rec["Team A"]), str(rec["Team B"])
        feats = {}
        side_vals = {}
        for side, team in (("A", a), ("B", b)):
            lineup = last_lineup.get(team, [])
            known = [player_avg[p] for p in lineup if p in player_avg]
            side_vals[side] = np.nanmean(np.array(known), axis=0) if known else np.full(len(names), np.nan)
            side_vals[side + "_exp"] = np.mean([min(player_n.get(p, 0), 20) for p in lineup]) if lineup else 0
        for i, n in enumerate(names):
            feats[f"{n}_Advantage"] = side_vals["A"][i] - side_vals["B"][i]
        feats["Experience_Diff"] = side_vals["A_exp"] - side_vals["B_exp"]
        feats["Form_Diff"] = team_form.get(a, 0.5) - team_form.get(b, 0.5)
        rows.append(feats)

        # updates after the series
        result = {a: rec["Team_A_Win"], b: 1 - rec["Team_A_Win"]}
        for team in (a, b):
            team_form[team] = team_form.get(team, 0.5) + f_alpha * (result[team] - team_form.get(team, 0.5))
        played = player_series.get(tuple(rec[k] for k in KEY), {})
        for team, players in played.items():
            if team not in result:
                continue
            last_lineup[team] = [p["Player"] for p in players]
            for p in players:
                x = np.array([p[n] for n in names], dtype=float)
                old = player_avg.get(p["Player"])
                if old is None:
                    player_avg[p["Player"]] = x
                else:
                    upd = old + alpha * (x - old)
                    player_avg[p["Player"]] = np.where(np.isnan(x), old, np.where(np.isnan(old), x, upd))
                player_n[p["Player"]] = player_n.get(p["Player"], 0) + 1
    return pd.DataFrame(rows, index=series.index)
