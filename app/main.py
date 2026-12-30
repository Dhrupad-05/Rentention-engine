import sys
from pathlib import Path
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.frontend.dashboard import dashboard

st.set_page_config(page_title="Retention planner", layout="wide")


@st.cache_data
def load(modified_ns: int):
    return pd.read_parquet(ROOT / "artifacts/scores.parquet")


scores_path = ROOT / "artifacts/scores.parquet"
dashboard(load(scores_path.stat().st_mtime_ns))
