import streamlit as st
import pandas as pd
import plotly.express as px

st.set_page_config(page_title="VCT Data Explorer", layout="wide")

@st.cache_data
def load_data():
    maps = pd.read_csv("data/processed/clean_maps_stats.csv")
    agents = pd.read_csv("data/processed/clean_agents_pick_rates.csv")
    teams = pd.read_csv("data/processed/clean_teams_agents.csv")
    return maps, agents, teams

maps_df, agents_df, teams_df = load_data()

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
tab1, tab2, tab3 = st.tabs(["Map Meta & Win Rates", "Agent Pick Rates", "Team Compositions"])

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
        st.plotly_chart(fig_play, use_container_width=True)
        
    with col2:
        fig_side = px.bar(
            map_summary, x="Map",
            y=["Attacker Side Win Percentage", "Defender Side Win Percentage"],
            barmode="group", title="Side Balance (Attacker vs Defender %)"
        )
        st.plotly_chart(fig_side, use_container_width=True)

with tab2:
    st.subheader(f"Agent Meta Pick Rates ({selected_year})")
    map_filter = st.selectbox("Filter by Map", ["All"] + sorted(f_agents["Map"].unique().tolist()))
    agent_view = f_agents[f_agents["Map"] == map_filter] if map_filter != "All" else f_agents
    
    agent_summary = agent_view.groupby("Agent", as_index=False)["Pick Rate"].mean().sort_values("Pick Rate", ascending=False)
    fig_agents = px.bar(
        agent_summary, x="Agent", y="Pick Rate", color="Pick Rate",
        color_continuous_scale="Viridis", title=f"Average Pick Rate (%) - {map_filter}"
    )
    st.plotly_chart(fig_agents, use_container_width=True)

with tab3:
    st.subheader("Team Agent Preferences")
    team_list = sorted(f_teams["Team"].dropna().unique())
    if team_list:
        selected_team = st.selectbox("Select Team", team_list)
        team_data = f_teams[f_teams["Team"] == selected_team]
        st.dataframe(team_data, use_container_width=True)
    else:
        st.info("No team data available for the current filter selection.")