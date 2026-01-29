import streamlit as st
import pandas as pd
import os
from datetime import datetime

from streamlit_autorefresh import st_autorefresh


st.set_page_config(page_title="Attendance Dashboard", layout="wide")
st.title("Face Authentication Attendance Dashboard")
st.caption("Shows punch-in / punch-out records written by `test.py`.")

st_autorefresh(interval=2000, limit=None, key="attendance_refresh")

os.makedirs("Attendance", exist_ok=True)

today = datetime.now().strftime("%d-%m-%Y")
date_str = st.text_input("Date (DD-MM-YYYY)", value=today)

attendance_path = os.path.join("Attendance", f"Attendance_{date_str}.csv")

if os.path.exists(attendance_path):
    df = pd.read_csv(attendance_path)

    # Backward compat for old files with NAME,TIME
    cols = [c.strip() for c in df.columns.tolist()]
    if cols == ["NAME", "TIME"]:
        df = df.rename(columns={"TIME": "PUNCH_IN"})
        df["PUNCH_OUT"] = ""

    for col in ["NAME", "PUNCH_IN", "PUNCH_OUT"]:
        if col not in df.columns:
            df[col] = ""

    df = df[["NAME", "PUNCH_IN", "PUNCH_OUT"]].copy()
    st.subheader(f"Attendance for {date_str}")
    st.dataframe(df, use_container_width=True)

    total = len(df)
    punched_in = int((df["PUNCH_IN"].astype(str) != "").sum())
    punched_out = int((df["PUNCH_OUT"].astype(str) != "").sum())
    c1, c2, c3 = st.columns(3)
    c1.metric("Rows", total)
    c2.metric("Punch-ins", punched_in)
    c3.metric("Punch-outs", punched_out)

    st.download_button(
        "Download CSV",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name=os.path.basename(attendance_path),
        mime="text/csv",
    )
else:
    st.info(f"No attendance file found for {date_str}. Run `python test.py` and press `i`/`o` to create entries.")
    st.dataframe(pd.DataFrame(columns=["NAME", "PUNCH_IN", "PUNCH_OUT"]), use_container_width=True)