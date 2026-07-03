import streamlit as st
import yfinance as yf
import sqlite3
import pandas as pd
from datetime import datetime
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "evaluations.db")

st.set_page_config(page_title="Pre-trade checklist", layout="centered")

CATS = [
    {"id": "fund", "label": "Fundamental catalyst", "hint": "CFA conviction", "weight": 0.10},
    {"id": "macro", "label": "Macro environment", "hint": "VIX, credit spreads, Fear and Greed", "weight": 0.10},
    {"id": "smc", "label": "SMC technical setup", "hint": "Order blocks, BOS, FVGs, liquidity", "weight": 0.25},
    {"id": "minervini", "label": "Minervini VCP setup", "hint": "Volatility contraction pattern quality", "weight": 0.10},
    {"id": "volume", "label": "Volume and momentum", "hint": "Short interest, insider trades, volume vs 20-day avg", "weight": 0.15},
]

STAR_SCORE = {"No setup": 0, "2 star": 5, "3 star": 7.5, "4 star": 10}


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS evaluations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker TEXT,
            saved_at TEXT,
            score REAL,
            verdict TEXT,
            rr REAL,
            entry REAL,
            stop REAL,
            target REAL,
            stars TEXT,
            shariah TEXT
        )
        """
    )
    conn.commit()
    conn.close()


def save_evaluation(record):
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """INSERT INTO evaluations
        (ticker, saved_at, score, verdict, rr, entry, stop, target, stars, shariah)
        VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (
            record["ticker"], record["saved_at"], record["score"], record["verdict"],
            record["rr"], record["entry"], record["stop"], record["target"],
            record["stars"], record["shariah"],
        ),
    )
    conn.commit()
    conn.close()


def load_evaluations():
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT * FROM evaluations ORDER BY saved_at DESC", conn)
    conn.close()
    return df


def delete_evaluation(eval_id):
    conn = sqlite3.connect(DB_PATH)
    conn.execute("DELETE FROM evaluations WHERE id = ?", (eval_id,))
    conn.commit()
    conn.close()


@st.cache_data(ttl=300)
def fetch_technicals(ticker):
    t = yf.Ticker(ticker)
    hist = t.history(period="1y")
    if hist.empty:
        return None
    info = t.info
    last = hist["Close"].iloc[-1]
    day_low = hist["Low"].iloc[-1]
    day_high = hist["High"].iloc[-1]
    ma5 = hist["Close"].tail(5).mean()
    ma50 = hist["Close"].tail(50).mean()
    ma200 = hist["Close"].tail(200).mean()
    wk52_high = hist["High"].max()
    wk52_low = hist["Low"].min()
    avg_vol = hist["Volume"].tail(20).mean()
    last_vol = hist["Volume"].iloc[-1]

    short_pct = info.get("shortPercentOfFloat")
    total_debt = info.get("totalDebt")
    market_cap = info.get("marketCap")
    total_cash = info.get("totalCash")
    sector = info.get("sector")
    industry = info.get("industry")

    debt_ratio = (total_debt / market_cap) if (total_debt and market_cap) else None
    cash_ratio = (total_cash / market_cap) if (total_cash and market_cap) else None

    return {
        "last": last, "day_low": day_low, "day_high": day_high,
        "ma5": ma5, "ma50": ma50, "ma200": ma200,
        "wk52_high": wk52_high, "wk52_low": wk52_low,
        "avg_vol": avg_vol, "last_vol": last_vol,
        "short_pct": short_pct, "debt_ratio": debt_ratio, "cash_ratio": cash_ratio,
        "sector": sector, "industry": industry,
    }


def rr_score(rr):
    if rr is None or rr <= 0:
        return 0
    if rr >= 3:
        return 10
    if rr >= 2:
        return 7
    if rr >= 1.5:
        return 4
    return 0


init_db()

st.title("Pre-trade checklist")
st.caption("7-part weighted scoring, with live price and technical-level lookup.")

st.subheader("Ticker lookup")
col_a, col_b = st.columns([3, 1])
with col_a:
    ticker = st.text_input("Ticker", placeholder="e.g. MRVL", label_visibility="collapsed").strip().upper()
with col_b:
    fetch = st.button("Fetch data", use_container_width=True)

tech = None
if fetch and ticker:
    with st.spinner(f"Fetching {ticker}..."):
        tech = fetch_technicals(ticker)
    if tech is None:
        st.error(f"No data found for {ticker}. Check the symbol and try again.")
    else:
        st.session_state["tech"] = tech
        st.session_state["tech_ticker"] = ticker

tech = st.session_state.get("tech") if st.session_state.get("tech_ticker") == ticker else None

if tech:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Last", f"${tech['last']:.2f}")
    c2.metric("5-day MA", f"${tech['ma5']:.2f}")
    c3.metric("200-day MA", f"${tech['ma200']:.2f}")
    short_display = f"{tech['short_pct']*100:.2f}%" if tech["short_pct"] else "n/a"
    c4.metric("Short % float", short_display)

    with st.expander("More technical levels"):
        st.write(f"Today's range: ${tech['day_low']:.2f} – ${tech['day_high']:.2f}")
        st.write(f"50-day MA: ${tech['ma50']:.2f}")
        st.write(f"52-week range: ${tech['wk52_low']:.2f} – ${tech['wk52_high']:.2f}")
        st.write(f"Volume vs 20-day avg: {tech['last_vol']:,.0f} vs {tech['avg_vol']:,.0f}")
        st.write(f"Sector / industry: {tech['sector'] or 'n/a'} / {tech['industry'] or 'n/a'}")

st.divider()

st.subheader("Shariah compliance")
st.caption("Hard gate — a fail overrides the score below.")

suggested_compliant = None
if tech and tech["debt_ratio"] is not None and tech["cash_ratio"] is not None:
    debt_pass = tech["debt_ratio"] < 0.33
    cash_pass = tech["cash_ratio"] < 0.33
    suggested_compliant = debt_pass and cash_pass
    st.write(
        f"Debt/market cap: {tech['debt_ratio']*100:.1f}% "
        f"({'within' if debt_pass else 'above'} 33% threshold)  ·  "
        f"Cash+securities/market cap: {tech['cash_ratio']*100:.1f}% "
        f"({'within' if cash_pass else 'above'} 33% threshold)"
    )
    st.info(
        "This is a financial-ratio approximation only — it does not screen business "
        "activity (interest-based finance, alcohol, gambling, adult entertainment, etc). "
        "Cross-check against Zoya or Musaffa before relying on this."
    )
else:
    st.caption("Fetch a ticker above for a suggested read, or set manually below.")

default_index = 0 if (suggested_compliant is None or suggested_compliant) else 1
shariah = st.radio(
    "Compliance status", ["Compliant", "Not compliant"],
    index=default_index, horizontal=True, label_visibility="collapsed",
)

st.divider()

st.subheader("Position sizing and R:R")
st.caption("Weight 20% — auto-scored, needs 2:1 minimum to pass.")

p1, p2, p3, p4 = st.columns(4)
portfolio_value = p1.number_input("Portfolio value", value=100000.0, step=1000.0)
default_entry = float(tech["last"]) if tech else 0.0
entry = p2.number_input("Entry", value=default_entry, step=0.01, format="%.2f")
stop = p3.number_input("Stop", value=0.0, step=0.01, format="%.2f")
target = p4.number_input("Target", value=0.0, step=0.01, format="%.2f")

rr = None
if entry and stop and target and entry != stop:
    risk = abs(entry - stop)
    reward = abs(target - entry)
    rr = reward / risk

if rr is not None:
    status = "pass" if rr >= 2 else "fail"
    st.metric("R:R ratio", f"{rr:.2f}:1  ({status})")
else:
    st.metric("R:R ratio", "—")

st.divider()

st.subheader("Qullamaggie setup")
st.caption("Star rating sets the score directly. Weight 10%.")
stars = st.radio("Star rating", list(STAR_SCORE.keys()), horizontal=True, label_visibility="collapsed")

st.divider()

slider_scores = {}
for cat in CATS:
    st.markdown(f"**{cat['label']}** — {cat['hint']}  ·  weight {int(cat['weight']*100)}%")
    slider_scores[cat["id"]] = st.slider(
        cat["label"], 0.0, 10.0, 5.0, 0.5, label_visibility="collapsed", key=f"slide_{cat['id']}"
    )

st.divider()

pos_score = rr_score(rr) if rr is not None else 5
weighted = sum(slider_scores[c["id"]] * c["weight"] for c in CATS)
weighted += pos_score * 0.20
weighted += STAR_SCORE[stars] * 0.10

st.subheader("Composite score")
st.metric("Score", f"{weighted:.1f} / 10")
st.progress(min(weighted / 10, 1.0))

if shariah == "Not compliant":
    st.error("Not Shariah compliant — do not trade")
    verdict = "Not compliant"
elif weighted >= 8:
    st.success("Strong buy")
    verdict = "Strong buy"
elif weighted >= 6:
    st.warning("Conditional — tighten the setup before sizing in")
    verdict = "Conditional"
else:
    st.error("Pass — skip this trade")
    verdict = "Pass"

if st.button("Save evaluation", use_container_width=True):
    if not ticker:
        st.warning("Enter a ticker before saving.")
    else:
        save_evaluation({
            "ticker": ticker,
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "score": round(weighted, 1),
            "verdict": verdict,
            "rr": round(rr, 2) if rr is not None else None,
            "entry": entry or None,
            "stop": stop or None,
            "target": target or None,
            "stars": stars,
            "shariah": shariah,
        })
        st.success(f"Saved {ticker}.")

st.divider()

st.subheader("Saved evaluations")
df = load_evaluations()
if df.empty:
    st.caption("No saved evaluations yet.")
else:
    for _, row in df.iterrows():
        c1, c2, c3 = st.columns([3, 5, 1])
        c1.write(f"**{row['ticker']}**  \n{row['saved_at'][:16].replace('T', ' ')}")
        c2.write(f"Score {row['score']:.1f} · {row['verdict']} · R:R {row['rr'] if row['rr'] else '—'}")
        if c3.button("Delete", key=f"del_{row['id']}"):
            delete_evaluation(row["id"])
            st.rerun()
