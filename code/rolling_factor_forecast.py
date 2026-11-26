"""
Rolling adjustment-factor forecast with a chronological (walk-forward) test.

Problem: a weekly labor schedule overstates or understates the hours a department
actually works, and the error drifts with the season. This compares the raw schedule
against a schedule scaled by the recent actual-to-scheduled ratio.

Data: one row per department per day with scheduled hours and actual hours.
Internal data is not included; any CSV with these columns will run.
"""
import numpy as np
import pandas as pd

LAG_DAYS = 7      # only use history the planner would have when the schedule is built
WINDOW = 28       # rolling window for the attendance ratio
TOLERANCE = 0.05  # operational target: plan within +/-5% of actual

def rolling_factor_forecast(df: pd.DataFrame) -> pd.DataFrame:
    """df columns: date, dept, scheduled_hours, actual_hours."""
    df = df.sort_values(["dept", "date"]).copy()
    df["ratio"] = df["actual_hours"] / df["scheduled_hours"]
    # Shift BEFORE rolling so today's forecast never sees today's (or the last week's) outcome.
    df["factor"] = (
        df.groupby("dept")["ratio"]
          .transform(lambda s: s.shift(LAG_DAYS).rolling(WINDOW, min_periods=14).mean())
    )
    df["forecast"] = df["scheduled_hours"] * df["factor"]
    return df

def evaluate(df: pd.DataFrame, test_start: str) -> pd.DataFrame:
    """Score the schedule and the rolling forecast on the held-out period only."""
    test = df[df["date"] >= test_start].dropna(subset=["forecast"])
    rows = []
    for dept, t in test.groupby("dept"):
        for name, pred in [("Schedule only", t["scheduled_hours"]),
                           ("Rolling factor", t["forecast"])]:
            pct_err = (t["actual_hours"] - pred).abs() / t["actual_hours"]
            rows.append({
                "dept": dept,
                "method": name,
                "mae_pct": round(pct_err.mean() * 100, 1),
                "days_within_5pct": round((pct_err <= TOLERANCE).mean() * 100, 1),
            })
    return pd.DataFrame(rows)

if __name__ == "__main__":
    data = pd.read_csv("daily_department_hours.csv", parse_dates=["date"])
    scored = evaluate(rolling_factor_forecast(data), test_start="2026-08-01")
    print(scored.to_string(index=False))
