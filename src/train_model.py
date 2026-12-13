"""Train the match prediction model from data/raw.

Usage: python src/train_model.py

1. Builds map-level Elo ratings over every series in chronological order.
2. Evaluates on the 2025+ seasons with calibration fit on 2023-2024 (held out).
3. Fits the final calibration on all seasons from 2023 and saves it with the
   current team ratings to models/map_elo.joblib.

Calibration only uses 2023+ because earlier seasons include thousands of
lower-tier qualifier matches whose rating gaps behave differently.
No intercept, so swapping Team A and Team B gives the complementary probability.
"""
import os
import sys

import joblib
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, log_loss

sys.path.insert(0, os.path.dirname(__file__))
from elo import DEFAULT_PARAMS, build_features  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
RAW_DIR = os.path.join(ROOT, "data", "raw")
MODEL_PATH = os.path.join(ROOT, "models", "map_elo.joblib")
FEATURES = ["Series_Logit"]
CALIBRATION_FROM, TEST_FROM = 2023, 2025


def main():
    df, elo = build_features(RAW_DIR)
    y = df["Team_A_Win"]
    print(f"{len(df):,} series, seasons {df.Year.min()}-{df.Year.max()}, {len(elo.ratings):,} teams")

    train = (df.Year >= CALIBRATION_FROM) & (df.Year < TEST_FROM)
    test = df.Year >= TEST_FROM
    holdout = LogisticRegression(fit_intercept=False).fit(df.loc[train, FEATURES], y[train])
    p = holdout.predict_proba(df.loc[test, FEATURES])[:, 1]
    print(f"Holdout {TEST_FROM}+ ({test.sum():,} series): "
          f"accuracy {accuracy_score(y[test], p > 0.5):.3f}, log-loss {log_loss(y[test], p):.4f}, "
          f"always-Team-A {y[test].mean():.3f}")

    fit_rows = df.Year >= CALIBRATION_FROM
    model = LogisticRegression(fit_intercept=False).fit(df.loc[fit_rows, FEATURES], y[fit_rows])
    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
    joblib.dump({
        "model": model,
        "features": FEATURES,
        "ratings": dict(elo.ratings),
        "last_season": dict(elo.last_season),
        "elo_params": DEFAULT_PARAMS,
        "trained_through_season": int(df.Year.max()),
        "sklearn_version": sklearn.__version__,
    }, MODEL_PATH)
    print(f"Saved {os.path.normpath(MODEL_PATH)}")


if __name__ == "__main__":
    main()
