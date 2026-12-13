import os

import joblib
import pandas as pd

try:
    from .elo import MapElo, series_logit
except ImportError:  # imported with src/ on sys.path
    from elo import MapElo, series_logit

MODEL_PATH = os.path.join(os.path.dirname(__file__), '../models/map_elo.joblib')


def load_predictor():
    """Loads the trained model, its feature list and the current team ratings."""
    if not os.path.exists(MODEL_PATH):
        raise FileNotFoundError(f"Model not found at {MODEL_PATH}. Run: python src/train_model.py")
    return joblib.load(MODEL_PATH)


def match_features(team_a, team_b, best_of, predictor_dict, season=None):
    """
    Builds the model's input features for a match between two teams.
    Team names must match the dataset (case-insensitive). Unknown teams get the
    starting rating. `season` defaults to the last trained season, so teams that
    have not played since an earlier season get the new-season adjustment.
    """
    if season is None:
        season = predictor_dict['trained_through_season']
    elo = MapElo(**predictor_dict['elo_params'])
    elo.ratings, elo.last_season = predictor_dict['ratings'], predictor_dict['last_season']
    by_lower = {name.casefold(): name for name in elo.ratings}
    a = by_lower.get(team_a.casefold(), team_a)
    b = by_lower.get(team_b.casefold(), team_b)
    diff = elo.rating(a, season) - elo.rating(b, season)
    return {'Series_Logit': series_logit(diff, best_of)}


def team_ratings(predictor_dict, season=None, active_since=None):
    """
    Returns a DataFrame of teams with their current rating and last season played,
    highest rated first. `active_since` keeps only teams that played in or after that season.
    """
    if season is None:
        season = predictor_dict['trained_through_season']
    elo = MapElo(**predictor_dict['elo_params'])
    elo.ratings, elo.last_season = predictor_dict['ratings'], predictor_dict['last_season']
    df = pd.DataFrame({
        'Team': list(elo.ratings),
        'Rating': [elo.rating(t, season) for t in elo.ratings],
        'Last Season': [elo.last_season.get(t) for t in elo.ratings],
    })
    if active_since is not None:
        df = df[df['Last Season'] >= active_since]
    return df.sort_values('Rating', ascending=False).reset_index(drop=True)


def predict_match(match_features, predictor_dict):
    """
    Takes a dictionary of match features and the loaded predictor dictionary,
    returns the predicted winner and Team A's win probability.
    """
    model = predictor_dict['model']
    input_df = pd.DataFrame([match_features], columns=predictor_dict['features'])
    win_probability = model.predict_proba(input_df)[0][1]
    winner = "Team A" if win_probability >= 0.5 else "Team B"
    return winner, win_probability


def predict_teams(team_a, team_b, best_of=3, season=None):
    """Convenience wrapper: predict a match from team names."""
    predictor = load_predictor()
    return predict_match(match_features(team_a, team_b, best_of, predictor, season), predictor)
