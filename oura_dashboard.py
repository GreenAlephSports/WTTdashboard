import streamlit as st
import requests
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from datetime import date, timedelta

OURA_BASE_URL = "https://api.ouraring.com/v2"


def get_oura_token():
    try:
        return st.secrets["OURA_ACCESS_TOKEN"]
    except Exception:
        return None


def fetch_oura(endpoint, token, start_date, end_date):
    headers = {"Authorization": f"Bearer {token}"}
    params = {"start_date": str(start_date), "end_date": str(end_date)}
    response = requests.get(f"{OURA_BASE_URL}/{endpoint}", headers=headers, params=params, timeout=10)
    if response.status_code == 200:
        return response.json().get("data", [])
    elif response.status_code == 401:
        st.error("Oura API: Unauthorized. Check your OURA_ACCESS_TOKEN in Streamlit secrets.")
    else:
        st.error(f"Oura API error {response.status_code}: {response.text}")
    return []


def show_oura_dashboard():
    st.title("Oura Ring Dashboard")

    token = get_oura_token()
    if not token:
        st.warning(
            "No Oura access token found. Add `OURA_ACCESS_TOKEN` to your Streamlit secrets.\n\n"
            "To get a Personal Access Token, go to https://cloud.ouraring.com/personal-access-tokens"
        )
        return

    # Date range selector
    col1, col2 = st.columns(2)
    with col1:
        end_date = st.date_input("End date", value=date.today())
    with col2:
        days_back = st.selectbox("Days to show", [7, 14, 30, 60, 90], index=0)
    start_date = end_date - timedelta(days=days_back - 1)

    with st.spinner("Fetching Oura data..."):
        sleep_data = fetch_oura("usercollection/daily_sleep", token, start_date, end_date)
        readiness_data = fetch_oura("usercollection/daily_readiness", token, start_date, end_date)
        activity_data = fetch_oura("usercollection/daily_activity", token, start_date, end_date)

    if not sleep_data and not readiness_data and not activity_data:
        st.info("No data returned for the selected date range.")
        return

    # --- Readiness & Sleep Score Summary ---
    st.subheader("Daily Scores")
    score_cols = st.columns(3)

    if readiness_data:
        latest_readiness = readiness_data[-1]
        score_cols[0].metric("Readiness Score", latest_readiness.get("score", "—"))

    if sleep_data:
        latest_sleep = sleep_data[-1]
        score_cols[1].metric("Sleep Score", latest_sleep.get("score", "—"))
        total_sleep_s = latest_sleep.get("contributors", {}).get("total_sleep", None)
        if total_sleep_s is None:
            total_sleep_s = latest_sleep.get("total_sleep_duration", None)
        if total_sleep_s is not None:
            hours = total_sleep_s // 3600
            minutes = (total_sleep_s % 3600) // 60
            score_cols[2].metric("Last Night's Sleep", f"{hours}h {minutes}m")

    if activity_data:
        latest_activity = activity_data[-1]
        st.metric("Steps (latest)", f"{latest_activity.get('steps', '—'):,}" if latest_activity.get('steps') else "—")

    # --- Trend Charts ---
    st.subheader("Trends")

    def make_df(data, fields):
        rows = []
        for d in data:
            row = {"day": d.get("day")}
            for f in fields:
                row[f] = d.get(f)
            rows.append(row)
        df = pd.DataFrame(rows)
        df["day"] = pd.to_datetime(df["day"])
        return df.sort_values("day")

    fig, axes = plt.subplots(3, 1, figsize=(12, 12))
    fig.patch.set_facecolor("#1e1e1e")

    def style_ax(ax, title, ylabel):
        ax.set_facecolor("#2b2b2b")
        ax.set_title(title, color="white", fontsize=13, fontweight="bold")
        ax.set_ylabel(ylabel, color="white")
        ax.tick_params(colors="white")
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
        fig.autofmt_xdate()
        for spine in ax.spines.values():
            spine.set_edgecolor("#444")

    # Readiness score trend
    if readiness_data:
        df_r = make_df(readiness_data, ["score"])
        axes[0].plot(df_r["day"], df_r["score"], color="#77dd77", marker="o", linewidth=2)
        axes[0].fill_between(df_r["day"], df_r["score"], alpha=0.2, color="#77dd77")
        style_ax(axes[0], "Readiness Score", "Score")
        axes[0].set_ylim(0, 100)
    else:
        axes[0].text(0.5, 0.5, "No readiness data", ha="center", va="center", color="white", transform=axes[0].transAxes)
        style_ax(axes[0], "Readiness Score", "Score")

    # Sleep score trend
    if sleep_data:
        df_s = make_df(sleep_data, ["score"])
        axes[1].plot(df_s["day"], df_s["score"], color="#89cff0", marker="o", linewidth=2)
        axes[1].fill_between(df_s["day"], df_s["score"], alpha=0.2, color="#89cff0")
        style_ax(axes[1], "Sleep Score", "Score")
        axes[1].set_ylim(0, 100)
    else:
        axes[1].text(0.5, 0.5, "No sleep data", ha="center", va="center", color="white", transform=axes[1].transAxes)
        style_ax(axes[1], "Sleep Score", "Score")

    # Steps trend
    if activity_data:
        df_a = make_df(activity_data, ["steps"])
        axes[2].bar(df_a["day"], df_a["steps"], color="#ffb347", width=0.7)
        style_ax(axes[2], "Daily Steps", "Steps")
    else:
        axes[2].text(0.5, 0.5, "No activity data", ha="center", va="center", color="white", transform=axes[2].transAxes)
        style_ax(axes[2], "Daily Steps", "Steps")

    plt.tight_layout()
    st.pyplot(fig)
    plt.close(fig)

    # --- Sleep Breakdown Table ---
    if sleep_data:
        st.subheader("Sleep Details")
        sleep_rows = []
        for d in sleep_data:
            total_s = d.get("total_sleep_duration", 0) or 0
            rem_s = d.get("rem_sleep_duration", 0) or 0
            deep_s = d.get("deep_sleep_duration", 0) or 0
            light_s = d.get("light_sleep_duration", 0) or 0
            awake_s = d.get("awake_time", 0) or 0
            sleep_rows.append({
                "Date": d.get("day"),
                "Score": d.get("score"),
                "Total Sleep": f"{total_s // 3600}h {(total_s % 3600) // 60}m",
                "REM": f"{rem_s // 3600}h {(rem_s % 3600) // 60}m",
                "Deep": f"{deep_s // 3600}h {(deep_s % 3600) // 60}m",
                "Light": f"{light_s // 3600}h {(light_s % 3600) // 60}m",
                "Awake": f"{awake_s // 60}m",
                "Efficiency %": d.get("sleep_phase_5_min") and None or d.get("average_breath"),
            })
        sleep_df = pd.DataFrame(sleep_rows).drop(columns=["Efficiency %"])
        st.dataframe(sleep_df, use_container_width=True)

    # --- Activity Table ---
    if activity_data:
        st.subheader("Activity Details")
        act_rows = []
        for d in activity_data:
            act_rows.append({
                "Date": d.get("day"),
                "Score": d.get("score"),
                "Steps": d.get("steps"),
                "Active Calories": d.get("active_calories"),
                "Total Calories": d.get("total_calories"),
                "Distance (m)": d.get("equivalent_walking_distance"),
            })
        st.dataframe(pd.DataFrame(act_rows), use_container_width=True)
