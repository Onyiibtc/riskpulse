"""
RiskPulse — FastAPI entrypoint
Deploy this on Railway or Render (NOT Vercel — .vercel.app domains
are rejected by the current OKX.AI review environment).
"""

from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel
from typing import Optional
from risk_score import compute_risk_score

app = FastAPI(title="RiskPulse", version="0.1.0")


class RiskScoreRequest(BaseModel):
    wallet_address: str
    chain: str
    tokens: Optional[list[str]] = None


@app.get("/health")
def health():
    """Simple liveness check — useful for the OKX.AI listing review."""
    return {"status": "ok"}


@app.post("/v1/risk-score")
def risk_score_endpoint(
    payload: RiskScoreRequest,
    x_payment: Optional[str] = Header(default=None, alias="X-PAYMENT"),
):
    # --- x402 payment gate ---
    # No payment proof yet -> tell the caller how to pay (per x402 spec)
    if not x_payment:
        raise HTTPException(
            status_code=402,
            detail={
                "price": "0.02",
                "currency": "USDC",
                "chain": "xlayer",
                "message": "Payment required. Retry with X-PAYMENT header.",
            },
        )

    # TODO: verify x_payment against XLayer via OKX Payment SDK before
    # proceeding. Reject with 402 again if verification fails.

    try:
        result = compute_risk_score(
            wallet_address=payload.wallet_address,
            chain=payload.chain,
            tokens=payload.tokens,
        )
    except NotImplementedError as e:
        # fetch_* stubs in risk_score.py haven't been wired to real data yet
        raise HTTPException(status_code=500, detail=str(e))

    return result.to_dict()
