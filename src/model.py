import joblib
import pandas as pd
import os

MODEL_PATH = os.path.join(os.path.dirname(__file__), '../models/logreg_all_features.joblib')

def load_predictor():
    """Loads the trained Logistic Regression pipeline and feature list."""
    if not os.path.exists(MODEL_PATH):
        raise FileNotFoundError(f"Model not found at {MODEL_PATH}. Please run the training notebook.")
    
    # The notebook saved a dict: {'model': final_logreg, 'features': ALL_FEATURES}
    return joblib.load(MODEL_PATH)

def predict_match(match_features, predictor_dict):
    """
    Takes a dictionary of match features and the loaded predictor dictionary,
    returns the predicted winner and the calculated probability.
    """
    model = predictor_dict['model']
    expected_features = predictor_dict['features']
    
    # Ensure the DataFrame matches the exact column order the model was trained on
    input_df = pd.DataFrame([match_features], columns=expected_features)
    
    # Predict outcome and probability (Index 1 is the probability of Team A winning)
    prediction = model.predict(input_df)[0]
    win_probability = model.predict_proba(input_df)[0][1]
    
    winner = "Team A" if prediction == 1 else "Team B"
    
    return winner, win_probability