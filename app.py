import streamlit as st
import pandas as pd
import plotly.express as px

from src.model import load_predictor, match_features, predict_match, team_ratings

st.set_page_config(page_title="VCT Data Explorer", layout="wide")

@st.cache_data
def load_data():
    maps = pd.read_csv("data/processed/clean_maps_stats.csv")
    agents = pd.read_csv("data/processed/clean_agents_pick_rates.csv")
    teams = pd.read_csv("data/processed/clean_teams_agents.csv")
    return maps, agents, teams

maps_df, agents_df, teams_df = load_data()


@st.cache_resource
def get_predictor():
    try:
        return load_predictor()
    except FileNotFoundError:
        return None

st.title("Valorant Champions Tour (VCT) Analytics Dashboard")

# --- Sidebar Filters ---
st.sidebar.header("Global Filters")
years = sorted(maps_df["Year"].unique())
selected_year = st.sidebar.selectbox("Select Year", years, index=len(years)-1)

tournaments = ["All"] + sorted(maps_df[maps_df["Year"] == selected_year]["Tournament"].unique().tolist())
selected_tournament = st.sidebar.selectbox("Select Tournament", tournaments)

# Filter helper
def filter_df(df):
    d = df[df["Year"] == selected_year]
    if selected_tournament != "All" and "Tournament" in d.columns:
        d = d[d["Tournament"] == selected_tournament]
    return d

f_maps = filter_df(maps_df)
f_agents = filter_df(agents_df)
f_teams = filter_df(teams_df)

# --- Navigation Tabs ---
tab1, tab2, tab3, tab4 = st.tabs(["Map Meta & Win Rates", "Agent Pick Rates", "Team Compositions", "Match Predictor"])

with tab1:
    st.subheader(f"Attacker vs. Defender Win Rates ({selected_year})")
    # Aggregate by Map
    map_summary = f_maps.groupby("Map", as_index=False)[
        ["Total Maps Played", "Attacker Side Win Percentage", "Defender Side Win Percentage"]
    ].mean()
    
    col1, col2 = st.columns(2)
    with col1:
        fig_play = px.bar(
            map_summary.sort_values("Total Maps Played", ascending=False),
            x="Map", y="Total Maps Played", color="Map",
            title="Most Played Maps"
        )
        st.plotly_chart(fig_play, width="stretch")
        
    with col2:
        fig_side = px.bar(
            map_summary, x="Map",
            y=["Attacker Side Win Percentage", "Defender Side Win Percentage"],
            barmode="group", title="Side Balance (Attacker vs Defender %)"
        )
        st.plotly_chart(fig_side, width="stretch")

with tab2:
    st.subheader(f"Agent Meta Pick Rates ({selected_year})")
    map_filter = st.selectbox("Filter by Map", ["All"] + sorted(f_agents["Map"].unique().tolist()))
    agent_view = f_agents[f_agents["Map"] == map_filter] if map_filter != "All" else f_agents
    
    agent_summary = agent_view.groupby("Agent", as_index=False)["Pick Rate"].mean().sort_values("Pick Rate", ascending=False)
    fig_agents = px.bar(
        agent_summary, x="Agent", y="Pick Rate", color="Pick Rate",
        color_continuous_scale="Viridis", title=f"Average Pick Rate (%) - {map_filter}"
    )
    st.plotly_chart(fig_agents, width="stretch")

with tab3:
    st.subheader("Team Agent Preferences")
    team_list = sorted(f_teams["Team"].dropna().unique())
    if team_list:
        selected_team = st.selectbox("Select Team", team_list)
        team_data = f_teams[f_teams["Team"] == selected_team]
        st.dataframe(team_data, width="stretch")
    else:
        st.info("No team data available for the current filter selection.")

with tab4:
    st.subheader("Match Predictor")
    predictor = get_predictor()
    if predictor is None:
        st.info("No trained model found. Run `python src/train_model.py` to create models/map_elo.joblib.")
    else:
        latest = predictor["trained_through_season"]
        show_inactive = st.checkbox(f"Include teams that have not played since before {latest - 1}", value=False)
        ratings = team_ratings(predictor, active_since=None if show_inactive else latest - 1)
        teams = ratings["Team"].tolist()

        col_a, col_b, col_fmt = st.columns([2, 2, 1])
        team_a = col_a.selectbox("Team A", teams, index=0)
        team_b = col_b.selectbox("Team B", teams, index=min(1, len(teams) - 1))
        best_of = col_fmt.radio("Format", [1, 3, 5], index=1, format_func=lambda n: f"Bo{n}", horizontal=True)

        if team_a == team_b:
            st.warning("Pick two different teams.")
        else:
            _, prob_a = predict_match(match_features(team_a, team_b, best_of, predictor), predictor)
            favourite, fav_prob = (team_a, prob_a) if prob_a >= 0.5 else (team_b, 1 - prob_a)
            m1, m2 = st.columns(2)
            m1.metric(f"{team_a} win chance", f"{prob_a:.0%}")
            m2.metric(f"{team_b} win chance", f"{1 - prob_a:.0%}")
            fig_pred = px.bar(
                pd.DataFrame({"Team": [team_a, team_b], "Win probability": [prob_a, 1 - prob_a]}),
                x="Win probability", y="Team", orientation="h", range_x=[0, 1], text_auto=".0%",
            )
            fig_pred.update_layout(height=220, showlegend=False, yaxis_title=None)
            st.plotly_chart(fig_pred, width="stretch")
            if fav_prob < 0.53:
                st.write(f"This Bo{best_of} is close to a coin flip.")
            else:
                st.write(f"**{favourite}** is favoured to win this Bo{best_of} ({fav_prob:.0%}).")

        st.caption(
            f"Map-level Elo ratings from VCT results through {latest}. On the held-out 2025-2026 seasons the "
            "model picked the winner in about 62% of series, so treat these as estimates, not certainties. "
            "Ratings do not account for roster changes after a team's last match."
        )

        with st.expander("Team ratings"):
            st.dataframe(
                ratings.assign(Rating=ratings["Rating"].round(0).astype(int)),
                width="stretch", hide_index=True,
            )
