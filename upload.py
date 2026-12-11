import pandas as pd
import streamlit as st

from backend.services import save_readings
from frontend.prepare import add_baseline, from_long, from_wide


def show():
    st.header("Upload dataset")
    file = st.file_uploader("CSV file", type="csv")
    if file is None:
        return
    try:
        raw = pd.read_csv(file)
        st.dataframe(raw.head())
        cols = list(raw.columns)
        layout = st.radio("Layout", ["One column per building (BDG2)",
                                     "One row per reading"])
        time_col = st.selectbox("Time column", cols)
        others = [c for c in cols if c != time_col]
        if layout.startswith("One column"):
            names = st.multiselect("Building or zone columns", others, default=others[:3])
        else:
            building_col = st.selectbox("Building or zone column", others)
            kwh_col = st.selectbox("Electricity (kWh) column", others,
                                   index=min(1, len(others) - 1))
        if not st.button("Load data"):
            return
        if layout.startswith("One column"):
            if not names:
                st.error("Choose at least one building column.")
                return
            df = from_wide(raw, names, time_col)
        else:
            df = from_long(raw, time_col, building_col, kwh_col)
        count = save_readings(add_baseline(df))
        st.success(f"Saved {count:,} readings. Open Overview to see them.")
    except (ValueError, TypeError, KeyError) as error:
        st.error(f"Could not load this file: {error}")
