import streamlit as st
import pandas as pd
import time 
import os
from datetime import datetime

ts=time.time()
date=datetime.fromtimestamp(ts).strftime("%d-%m-%Y")
timestamp=datetime.fromtimestamp(ts).strftime("%H:%M-%S")

from streamlit_autorefresh import st_autorefresh

count = st_autorefresh(interval=2000, limit=100, key="fizzbuzzcounter")

if count == 0:
    st.write("Count is zero")
elif count % 3 == 0 and count % 5 == 0:
    st.write("FizzBuzz")
elif count % 3 == 0:
    st.write("Fizz")
elif count % 5 == 0:
    st.write("Buzz")
else:
    st.write(f"Count: {count}")


attendance_path = os.path.join("Attendance", f"Attendance_{date}.csv")
# Ensure Attendance folder exists
os.makedirs(os.path.dirname(attendance_path), exist_ok=True)

if os.path.exists(attendance_path):
    df = pd.read_csv(attendance_path)
    st.dataframe(df.style.highlight_max(axis=0))
else:
    # Show an empty attendance table and a helpful message
    st.info(f"No attendance file found for {date}. Run the recognizer to create one.")
    empty_df = pd.DataFrame(columns=["NAME", "TIME"])
    st.dataframe(empty_df)