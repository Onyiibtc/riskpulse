# RiskPulse — Deploy Guide (non-Vercel)

This package is ready to deploy on **Railway** or **Render**. Both give you a
working public URL without a `.vercel.app` domain.

## Files
- `main.py` — FastAPI app, exposes `POST /v1/risk-score` and `GET /health`
- `risk_score.py` — scoring logic (fetch_* stubs still need wiring to real data)
- `requirements.txt` — dependencies
- `Procfile` — process start command (used by both Railway and Render)

## Deploy on Railway (fastest, ~3 min)
1. Push this folder to a GitHub repo
2. Go to railway.app → New Project → Deploy from GitHub repo
3. Railway auto-detects Python + the Procfile, no config needed
4. Once deployed, your URL looks like `https://riskpulse-production.up.railway.app`
5. (Optional) Settings → Networking → add a custom domain

## Deploy on Render (also fast, free tier available)
1. Push this folder to a GitHub repo
2. Go to render.com → New → Web Service → connect the repo
3. Build command: `pip install -r requirements.txt`
4. Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
5. Your URL looks like `https://riskpulse.onrender.com`

## Before going live
- [ ] Wire the 4 `fetch_*` stub functions in `risk_score.py` to real data sources
- [ ] Add real x402 payment verification in `main.py` (currently checks for header presence only, not validity)
- [ ] Test `GET /health` returns `{"status": "ok"}` from your live URL
- [ ] Test `POST /v1/risk-score` returns a `402` when called without `X-PAYMENT`
- [ ] Once live, plug the URL into the OKX.AI registration prompt (see updated prompt)
