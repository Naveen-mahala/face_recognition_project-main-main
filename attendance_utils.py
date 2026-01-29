from __future__ import annotations

import os
from dataclasses import dataclass

import pandas as pd


ATTENDANCE_DIR = "Attendance"
DEFAULT_COLUMNS = ["NAME", "PUNCH_IN", "PUNCH_OUT"]


def attendance_path(date_str: str) -> str:
    os.makedirs(ATTENDANCE_DIR, exist_ok=True)
    return os.path.join(ATTENDANCE_DIR, f"Attendance_{date_str}.csv")


def _normalize_df(df: pd.DataFrame) -> pd.DataFrame:
    # Backward compatibility: older format ["NAME", "TIME"]
    cols = [c.strip() for c in df.columns.tolist()]
    if cols == ["NAME", "TIME"]:
        df = df.rename(columns={"TIME": "PUNCH_IN"})
        df["PUNCH_OUT"] = ""

    for col in DEFAULT_COLUMNS:
        if col not in df.columns:
            df[col] = ""

    df = df[DEFAULT_COLUMNS].copy()
    df["NAME"] = df["NAME"].astype(str)
    for col in ["PUNCH_IN", "PUNCH_OUT"]:
        df[col] = df[col].fillna("").astype(str)
    return df


def load_attendance(date_str: str) -> pd.DataFrame:
    path = attendance_path(date_str)
    if not os.path.exists(path):
        return pd.DataFrame(columns=DEFAULT_COLUMNS)
    df = pd.read_csv(path)
    return _normalize_df(df)


def save_attendance(date_str: str, df: pd.DataFrame) -> None:
    path = attendance_path(date_str)
    df = _normalize_df(df)
    df.to_csv(path, index=False)


@dataclass(frozen=True)
class PunchResult:
    action: str  # "in" | "out"
    name: str
    status: str  # "recorded" | "already_recorded" | "created_out_without_in"


def punch_in(date_str: str, name: str, time_str: str) -> PunchResult:
    df = load_attendance(date_str)

    if (df["NAME"] == name).any():
        # If there is an open session (in set, out empty), don't create a new one.
        open_session = df[(df["NAME"] == name) & (df["PUNCH_IN"] != "") & (df["PUNCH_OUT"] == "")]
        if not open_session.empty:
            return PunchResult(action="in", name=name, status="already_recorded")

    df.loc[len(df)] = {"NAME": name, "PUNCH_IN": time_str, "PUNCH_OUT": ""}
    save_attendance(date_str, df)
    return PunchResult(action="in", name=name, status="recorded")


def punch_out(date_str: str, name: str, time_str: str) -> PunchResult:
    df = load_attendance(date_str)

    open_idx = df.index[(df["NAME"] == name) & (df["PUNCH_OUT"] == "")]
    if len(open_idx) > 0:
        # Close the most recent open session
        idx = int(open_idx.max())
        if str(df.at[idx, "PUNCH_OUT"]) != "":
            return PunchResult(action="out", name=name, status="already_recorded")
        df.at[idx, "PUNCH_OUT"] = time_str
        save_attendance(date_str, df)
        return PunchResult(action="out", name=name, status="recorded")

    # No punch-in exists; still record punch-out (explicitly marked by status)
    df.loc[len(df)] = {"NAME": name, "PUNCH_IN": "", "PUNCH_OUT": time_str}
    save_attendance(date_str, df)
    return PunchResult(action="out", name=name, status="created_out_without_in")

