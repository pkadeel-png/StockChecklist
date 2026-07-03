# Pre-trade checklist — Streamlit app

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

Opens at http://localhost:8501. Saved evaluations are stored in `evaluations.db`
(SQLite) next to `app.py`, so they persist between sessions on your machine.

## What's automated vs manual

- **Price and technical levels** — pulled live from Yahoo Finance via `yfinance`:
  last price, 5/50/200-day moving averages, 52-week range, volume vs 20-day
  average, short % of float.
- **Shariah compliance** — a suggested read based on debt/market-cap and
  cash+securities/market-cap ratios (the standard AAOIFI-style financial
  screen). It does **not** check business activity (interest-based finance,
  alcohol, gambling, adult entertainment, etc.), which needs a proper screen
  like Zoya or Musaffa. Treat the suggestion as a starting point, not a final
  answer, and confirm before trading.
- **Fundamental catalyst, macro environment, SMC setup, Minervini VCP,
  Qullamaggie stars, volume/momentum quality** — still your own scored input,
  since these require judgment a data feed can't make for you.

## Deploying so it's reachable outside your machine

Free option: push this folder to a GitHub repo and deploy on
[Streamlit Community Cloud](https://streamlit.io/cloud) — free, but the app
and its code are public unless you're on a paid plan. If you'd rather keep it
private, running it locally (as above) or on a private server is the
alternative.

## Notes

- `yfinance` pulls from Yahoo Finance, which is unofficial and free — data can
  lag or occasionally be missing fields (e.g. short interest isn't always
  populated). It's fine for a quick pre-trade check, not for anything
  requiring guaranteed accuracy.
- Weights: SMC 25%, position sizing/R:R 20%, volume 15%, fundamental catalyst
  10%, macro 10%, Qullamaggie stars 10%, Minervini VCP 10%. Shariah compliance
  is a gate, not a weighted input.
