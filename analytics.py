from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st
import plotly.express as px

ROOT = Path(__file__).resolve().parent
EVENTS_PATH = ROOT / "outputs" / "events.jsonl"


def load_events() -> pd.DataFrame:
    if not EVENTS_PATH.exists():
        return pd.DataFrame(columns=["ts", "event", "props"])
    rows = []
    for ln in EVENTS_PATH.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not ln.strip():
            continue
        try:
            rows.append(json.loads(ln))
        except Exception:
            continue
    if not rows:
        return pd.DataFrame(columns=["ts", "event", "props"])
    df = pd.DataFrame(rows)
    df["ts"] = pd.to_datetime(df["ts"], errors="coerce")
    df["date"] = df["ts"].dt.date.astype(str)
    return df


def main():
    st.set_page_config(page_title="Lotto MVP Analytics", layout="wide")
    st.title("📊 Lotto MVP Analytics")
    st.caption("events.jsonl 기반 간단 반응 분석")

    df = load_events()
    if df.empty:
        st.info("이벤트 로그가 없습니다. 앱 사용 후 다시 확인하세요.")
        return

    total = len(df)
    views = int((df["event"] == "page_view").sum())
    saves = int((df["event"] == "save_sets").sum())
    downloads = int((df["event"] == "download_csv").sum())

    save_rate = (saves / views * 100) if views else 0.0
    download_rate = (downloads / views * 100) if views else 0.0

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Events", total)
    c2.metric("Page Views", views)
    c3.metric("Saves", saves)
    c4.metric("Save Conversion", f"{save_rate:.1f}%")
    c5.metric("Download Rate", f"{download_rate:.1f}%")

    st.subheader("일자별 이벤트 추이")
    daily = df.groupby(["date", "event"]).size().reset_index(name="count")
    fig = px.line(daily, x="date", y="count", color="event", markers=True)
    st.plotly_chart(fig, use_container_width=True)

    st.subheader("이벤트 분포")
    dist = df["event"].value_counts().reset_index()
    dist.columns = ["event", "count"]
    fig2 = px.bar(dist, x="event", y="count")
    st.plotly_chart(fig2, use_container_width=True)

    st.subheader("원본 로그 미리보기")
    st.dataframe(df.sort_values("ts", ascending=False).head(100), use_container_width=True)


if __name__ == "__main__":
    main()
