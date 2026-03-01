from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

NUM_MIN, NUM_MAX, PICK_COUNT = 1, 45, 6
ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data" / "lotto_history_sample.csv"
OUT_DIR = ROOT / "outputs"
HISTORY_PATH = OUT_DIR / "saved_sets.jsonl"
EVENTS_PATH = OUT_DIR / "events.jsonl"


MOBILE_CSS = """
<style>
@media (max-width: 768px) {
  .block-container {padding-top: 1rem; padding-left: 0.8rem; padding-right: 0.8rem;}
  h1 {font-size: 1.6rem !important;}
  h2 {font-size: 1.3rem !important;}
  .stMetricValue {font-size: 1.2rem !important;}
  .stButton button {width: 100%;}
}
</style>
"""


def log_event(name: str, **props):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "event": name,
        "props": props,
    }
    with EVENTS_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    cols = {c.lower().strip(): c for c in df.columns}
    required = ["n1", "n2", "n3", "n4", "n5", "n6"]
    if not all(k in cols for k in required):
        raise ValueError("CSV must include columns: n1..n6")
    mapped = {k: cols[k] for k in required}
    out = df[[mapped[k] for k in required]].copy()
    out.columns = required
    return out


def validate_history(df: pd.DataFrame) -> pd.DataFrame:
    num_cols = [f"n{i}" for i in range(1, 7)]
    for c in num_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=num_cols).copy()
    for c in num_cols:
        df = df[(df[c] >= NUM_MIN) & (df[c] <= NUM_MAX)]
    df = df[df[num_cols].nunique(axis=1) == 6]
    return df.reset_index(drop=True)


def flat_numbers(df: pd.DataFrame) -> pd.Series:
    return pd.Series(df[[f"n{i}" for i in range(1, 7)]].values.ravel())


def weighted_sample(weights: np.ndarray, rng: np.random.Generator) -> list[int]:
    nums = np.arange(NUM_MIN, NUM_MAX + 1)
    p = weights / weights.sum()
    picked = rng.choice(nums, size=PICK_COUNT, replace=False, p=p)
    return sorted(picked.tolist())


def random_pick(rng: np.random.Generator) -> list[int]:
    return sorted(rng.choice(np.arange(NUM_MIN, NUM_MAX + 1), size=PICK_COUNT, replace=False).tolist())


def calc_weights(df: pd.DataFrame, recent_n: int = 30, alpha_recent: float = 0.6) -> np.ndarray:
    all_flat = flat_numbers(df)
    all_cnt = all_flat.value_counts().reindex(range(NUM_MIN, NUM_MAX + 1), fill_value=0).astype(float)

    recent_df = df.tail(max(1, min(len(df), recent_n)))
    rec_flat = flat_numbers(recent_df)
    rec_cnt = rec_flat.value_counts().reindex(range(NUM_MIN, NUM_MAX + 1), fill_value=0).astype(float)

    all_w = (all_cnt + 1.0) / (all_cnt.sum() + len(all_cnt))
    rec_w = (rec_cnt + 1.0) / (rec_cnt.sum() + len(rec_cnt))
    w = (1 - alpha_recent) * all_w + alpha_recent * rec_w
    return w.values


def condition_ok(nums: list[int], odd_min: int, odd_max: int, sum_min: int, sum_max: int, max_consec_pairs: int) -> bool:
    odd_cnt = sum(n % 2 for n in nums)
    s = sum(nums)
    consec_pairs = sum(1 for i in range(len(nums) - 1) if nums[i + 1] - nums[i] == 1)
    return odd_min <= odd_cnt <= odd_max and sum_min <= s <= sum_max and consec_pairs <= max_consec_pairs


def constrained_pick(
    generator,
    odd_min: int,
    odd_max: int,
    sum_min: int,
    sum_max: int,
    max_consec_pairs: int,
    max_tries: int = 3000,
):
    for _ in range(max_tries):
        nums = generator()
        if condition_ok(nums, odd_min, odd_max, sum_min, sum_max, max_consec_pairs):
            return nums
    return None


def match_count(pick: list[int], draw: list[int]) -> int:
    return len(set(pick) & set(draw))


def run_backtest(df: pd.DataFrame, mode: str, train_ratio: float, random_seed: int = 42):
    if len(df) < 20:
        return None

    split = max(10, int(len(df) * train_ratio))
    train, test = df.iloc[:split].copy(), df.iloc[split:].copy()
    rng = np.random.default_rng(random_seed)

    num_cols = [f"n{i}" for i in range(1, 7)]
    w = calc_weights(train)

    results = []
    for _, row in test.iterrows():
        draw = [int(row[c]) for c in num_cols]
        if mode == "완전 랜덤":
            pick = random_pick(rng)
        else:
            pick = weighted_sample(w, rng)
        results.append(match_count(pick, draw))

    ser = pd.Series(results)
    return {
        "test_rounds": len(test),
        "avg_match": ser.mean(),
        "dist": ser.value_counts().sort_index().to_dict(),
    }


def save_sets(mode: str, sets: list[list[int]], seed: int) -> str:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    share_id = uuid4().hex[:10]
    payload = {
        "share_id": share_id,
        "ts": datetime.now().isoformat(timespec="seconds"),
        "mode": mode,
        "seed": int(seed),
        "sets": sets,
    }
    with HISTORY_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")
    return share_id


def find_share(share_id: str):
    if not HISTORY_PATH.exists():
        return None
    for ln in reversed(HISTORY_PATH.read_text(encoding="utf-8", errors="ignore").splitlines()):
        if not ln.strip():
            continue
        try:
            row = json.loads(ln)
        except Exception:
            continue
        if str(row.get("share_id")) == str(share_id):
            return row
    return None


def read_latest_saved():
    if not HISTORY_PATH.exists():
        return None
    lines = [ln for ln in HISTORY_PATH.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip()]
    if not lines:
        return None
    try:
        return json.loads(lines[-1])
    except Exception:
        return None


def build_share_text(mode: str, picks: list[list[int]]) -> str:
    lines = [f"🎟️ 로또 추천 ({mode})"]
    for i, p in enumerate(picks, 1):
        lines.append(f"{i}세트: {', '.join(map(str, p))}")
    lines.append("※ 오락/참고용")
    return "\n".join(lines)


def show_landing(df: pd.DataFrame):
    st.title("🎟️ Lotto Lab MVP")
    st.caption("번호 추천 + 통계 + 백테스트를 한 번에 보는 테스트용 웹앱")

    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric("지원 모드", "3개")
    with c2:
        st.metric("데이터 회차", f"{len(df)}")
    with c3:
        st.metric("번호 범위", "1~45")

    st.markdown(
        """
### 핵심 기능
- 완전 랜덤 / 통계 가중 / 사용자 조건 추천
- 번호 빈도/합계 분포 시각화
- 간단 백테스트(오락용)
- 추천 세트 저장/공유/CSV 다운로드

### 사용 안내
1. 사이드바에서 모드/조건 설정
2. 추천 세트 생성
3. 공유 텍스트 복사 또는 CSV 다운로드
"""
    )


def main():
    st.set_page_config(page_title="Lotto MVP", layout="wide")
    st.markdown(MOBILE_CSS, unsafe_allow_html=True)

    qp = st.query_params
    if "pv" not in st.session_state:
        log_event("page_view", share_id=str(qp.get("share", "")))
        st.session_state["pv"] = True

    uploaded = st.file_uploader("로또 이력 CSV 업로드 (n1..n6 필수)", type=["csv"])
    if uploaded is None:
        df_raw = pd.read_csv(DATA_PATH)
        st.info("샘플 데이터 사용 중. CSV 업로드 시 교체됩니다.")
    else:
        df_raw = pd.read_csv(uploaded)
        log_event("upload_csv")

    try:
        df = validate_history(normalize_columns(df_raw))
    except Exception as e:
        st.error(f"데이터 오류: {e}")
        return

    if len(df) < 5:
        st.warning("유효 데이터가 너무 적습니다. 최소 5회차 이상 필요")
        return

    tab_landing, tab_generator, tab_stats, tab_backtest, tab_share = st.tabs(["랜딩", "추천기", "통계", "백테스트", "공유 페이지"])

    with tab_landing:
        show_landing(df)

    with st.sidebar:
        st.header("추천 설정")
        mode = st.selectbox("추천 모드", ["완전 랜덤", "통계 가중 랜덤", "사용자 조건 랜덤"])
        set_count = st.slider("생성 세트 수", 1, 10, 5)
        recent_n = st.slider("최근 회차 반영(가중 모드)", 10, 200, 30, 5)
        alpha_recent = st.slider("최근 가중치", 0.0, 1.0, 0.6, 0.05)
        seed = st.number_input("랜덤 시드", min_value=0, value=42, step=1)

        st.subheader("사용자 조건 랜덤")
        odd_min, odd_max = st.slider("홀수 개수", 0, 6, (2, 4))
        sum_min, sum_max = st.slider("번호 합계", 21, 255, (100, 170))
        max_consec_pairs = st.slider("연속번호 최대 쌍", 0, 5, 1)

    rng = np.random.default_rng(int(seed))
    picks: list[list[int]] = []
    weights = calc_weights(df, recent_n=recent_n, alpha_recent=alpha_recent)

    for _ in range(set_count):
        if mode == "완전 랜덤":
            p = random_pick(rng)
        elif mode == "통계 가중 랜덤":
            p = weighted_sample(weights, rng)
        else:
            gen = lambda: weighted_sample(weights, rng)
            p = constrained_pick(gen, odd_min, odd_max, sum_min, sum_max, max_consec_pairs)
            if p is None:
                st.warning("조건이 너무 빡빡해 생성 실패. 조건을 완화하세요.")
                break
        picks.append(p)

    with tab_generator:
        st.subheader("추천 번호")
        if picks:
            out_df = pd.DataFrame({"set": range(1, len(picks) + 1), "numbers": [", ".join(map(str, p)) for p in picks]})
            st.dataframe(out_df, use_container_width=True)
            log_event("generate_sets", mode=mode, sets=len(picks))

            col1, col2, col3 = st.columns(3)
            with col1:
                if st.button("추천 세트 저장"):
                    share_id = save_sets(mode, picks, int(seed))
                    log_event("save_sets", mode=mode, sets=len(picks), share_id=share_id)
                    st.success(f"저장 완료: {HISTORY_PATH}")
                    st.code(f"?share={share_id}")
            with col2:
                share_text = build_share_text(mode, picks)
                st.text_area("공유용 텍스트", value=share_text, height=180)
            with col3:
                csv_bytes = out_df.to_csv(index=False).encode("utf-8-sig")
                if st.download_button("CSV 다운로드", data=csv_bytes, file_name="lotto_recommendations.csv", mime="text/csv"):
                    log_event("download_csv", mode=mode, sets=len(picks))
        else:
            st.info("생성된 추천 세트가 없습니다.")

    with tab_stats:
        left, right = st.columns(2)
        with left:
            st.subheader("번호 빈도")
            cnt = flat_numbers(df).value_counts().reindex(range(NUM_MIN, NUM_MAX + 1), fill_value=0)
            fig = px.bar(x=cnt.index, y=cnt.values, labels={"x": "번호", "y": "출현 횟수"})
            st.plotly_chart(fig, use_container_width=True)

        with right:
            st.subheader("합계 분포")
            sums = df[[f"n{i}" for i in range(1, 7)]].sum(axis=1)
            fig2 = px.histogram(sums, nbins=12, labels={"value": "합계"})
            st.plotly_chart(fig2, use_container_width=True)

    with tab_backtest:
        st.subheader("간단 백테스트 (오락용)")
        bt_mode = st.selectbox("백테스트 모드", ["완전 랜덤", "통계 가중 랜덤"], index=1)
        train_ratio = st.slider("학습 구간 비율", 0.5, 0.9, 0.7, 0.05)
        if st.button("백테스트 실행"):
            bt = run_backtest(df, bt_mode, train_ratio, int(seed))
            log_event("run_backtest", mode=bt_mode, train_ratio=train_ratio)
            if bt is None:
                st.warning("백테스트 데이터가 부족합니다(최소 20회차 권장).")
            else:
                st.write(f"테스트 회차: {bt['test_rounds']}")
                st.write(f"평균 일치 개수: {bt['avg_match']:.3f}")
                dist_df = pd.DataFrame({"match_count": list(bt['dist'].keys()), "rounds": list(bt['dist'].values())})
                st.bar_chart(dist_df.set_index("match_count"))

    with tab_share:
        st.subheader("오늘의 추천 공유")
        share_id = str(st.query_params.get("share", "")).strip()
        row = find_share(share_id) if share_id else read_latest_saved()
        if row:
            st.write(f"공유 ID: {row.get('share_id','(latest)')}")
            st.write(f"생성시각: {row.get('ts')}")
            st.write(f"모드: {row.get('mode')}")
            share_df = pd.DataFrame({
                "set": range(1, len(row.get("sets", [])) + 1),
                "numbers": [", ".join(map(str, s)) for s in row.get("sets", [])],
            })
            st.dataframe(share_df, use_container_width=True)
            st.text_area("공유 텍스트", value=build_share_text(str(row.get("mode")), row.get("sets", [])), height=180)
        else:
            st.info("아직 저장된 추천이 없습니다. 추천기 탭에서 먼저 저장해 주세요.")


if __name__ == "__main__":
    main()
