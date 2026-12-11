import streamlit as st

from backend.services import get_anomaly_alerts


def show(building):
    st.header("Anomaly alerts")
    df = get_anomaly_alerts(building)
    if df.empty:
        st.success("No unusual consumption found.")
        return
    st.caption(f"{len(df)} alerts. These are things to check, not confirmed faults.")
    for row in df.head(10).itertuples():
        st.warning(f"**{row.building_id}**, {row.timestamp:%d %b %Y %H:%M}: "
                   f"{row.electricity_kwh:.1f} kWh used. {row.recommendation}")
    st.subheader("All alerts")
    table = df[["timestamp", "building_id", "electricity_kwh", "predicted_kwh",
                "situation", "recommendation"]]
    st.dataframe(table, hide_index=True)
    st.download_button("Download as CSV", table.to_csv(index=False), "alerts.csv")
