"""
RiskPulse — On-chain Portfolio Risk Scoring Logic
Core computation module for the OKX.AI A2MCP endpoint (/v1/risk-score).

This module is intentionally dependency-light so it can be dropped into
any Python web framework (FastAPI/Flask) behind your x402 payment gate.
Replace the `fetch_*` stub functions with real calls to your data
providers (CoinGecko, DeFiLlama, on-chain RPC, etc).
"""

from dataclasses import dataclass
from typing import Optional
import math


# ---------------------------------------------------------------------------
# Data fetching stubs — wire these up to real APIs before going live
# ---------------------------------------------------------------------------

def fetch_wallet_holdings(wallet_address: str, chain: str) -> dict:
    """
    Returns holdings as {token_symbol: usd_value}.
    Replace with a real call to an indexer (e.g. Covalent, Moralis, or
    chain-native RPC + price lookups).
    """
    raise NotImplementedError("Wire this up to your chain indexer of choice")


def fetch_token_volatility(token_symbol: str) -> float:
    """
    Returns 30-day annualized volatility (0.0 - 3.0+ typical range for crypto).
    Replace with CoinGecko /coins/{id}/market_chart or similar.
    """
    raise NotImplementedError("Wire this up to a price history API")


def fetch_pool_liquidity_usd(token_symbol: str, chain: str) -> float:
    """
    Returns total USD liquidity across DEX pools for this token on chain.
    Replace with DeFiLlama or a DEX subgraph query.
    """
    raise NotImplementedError("Wire this up to a liquidity data source")


def fetch_contract_flags(token_symbol: str, chain: str) -> list[str]:
    """
    Returns a list of risk flag strings, e.g. ["unverified_source",
    "mint_authority_active", "no_liquidity_lock"].
    Replace with a contract-scanning service or your own heuristics.
    """
    return []


# ---------------------------------------------------------------------------
# Scoring components
# ---------------------------------------------------------------------------

def volatility_score(holdings: dict[str, float]) -> float:
    """
    Weighted average volatility across holdings, normalized to 0-100.
    Higher = riskier.
    """
    total_value = sum(holdings.values())
    if total_value == 0:
        return 0.0

    weighted_vol = 0.0
    for symbol, usd_value in holdings.items():
        vol = fetch_token_volatility(symbol)
        weight = usd_value / total_value
        weighted_vol += vol * weight

    # Normalize: assume vol of 2.0 (200% annualized) ≈ max score of 100
    return min(100.0, (weighted_vol / 2.0) * 100)


def concentration_score(holdings: dict[str, float]) -> float:
    """
    Herfindahl-Hirschman Index (HHI) based concentration score.
    HHI ranges 0 (perfectly diversified) to 1 (single asset).
    Scaled to 0-100.
    """
    total_value = sum(holdings.values())
    if total_value == 0:
        return 0.0

    hhi = sum((v / total_value) ** 2 for v in holdings.values())
    return round(hhi * 100, 2)


def liquidity_score(holdings: dict[str, float], chain: str) -> float:
    """
    Inverse liquidity score: thin liquidity relative to position size = higher risk.
    Scaled 0-100.
    """
    total_value = sum(holdings.values())
    if total_value == 0:
        return 0.0

    weighted_risk = 0.0
    for symbol, usd_value in holdings.items():
        pool_liquidity = fetch_pool_liquidity_usd(symbol, chain)
        weight = usd_value / total_value

        if pool_liquidity <= 0:
            token_risk = 100.0
        else:
            # Position-to-liquidity ratio; >5% of pool = high risk
            ratio = usd_value / pool_liquidity
            token_risk = min(100.0, ratio * 2000)  # 5% ratio -> ~100 score

        weighted_risk += token_risk * weight

    return round(weighted_risk, 2)


def contract_risk_flags(holdings: dict[str, float], chain: str) -> list[str]:
    flags = []
    for symbol in holdings:
        flags.extend(fetch_contract_flags(symbol, chain))
    return sorted(set(flags))


# ---------------------------------------------------------------------------
# Composite score
# ---------------------------------------------------------------------------

@dataclass
class RiskResult:
    wallet_address: str
    risk_score: float
    volatility: float
    concentration: float
    liquidity: float
    contract_flags: list[str]

    def summary(self) -> str:
        if self.risk_score >= 75:
            level = "High risk"
        elif self.risk_score >= 45:
            level = "Moderate risk"
        else:
            level = "Low risk"

        drivers = []
        if self.volatility >= 60:
            drivers.append("high volatility exposure")
        if self.concentration >= 40:
            drivers.append("concentrated holdings")
        if self.liquidity >= 60:
            drivers.append("thin liquidity")
        if self.contract_flags:
            drivers.append("flagged contract risk")

        driver_text = f" — driven by {', '.join(drivers)}" if drivers else ""
        return f"{level}{driver_text}"

    def to_dict(self) -> dict:
        return {
            "wallet_address": self.wallet_address,
            "risk_score": round(self.risk_score, 1),
            "breakdown": {
                "volatility": round(self.volatility, 1),
                "concentration": round(self.concentration, 1),
                "liquidity": round(self.liquidity, 1),
                "contract_flags": self.contract_flags,
            },
            "summary": self.summary(),
        }


def compute_risk_score(
    wallet_address: str,
    chain: str,
    tokens: Optional[list[str]] = None,
    weights: tuple[float, float, float] = (0.4, 0.3, 0.3),
) -> RiskResult:
    """
    Main entry point. Computes composite risk score for a wallet.

    weights: (volatility_weight, concentration_weight, liquidity_weight)
             must sum to 1.0
    """
    assert math.isclose(sum(weights), 1.0), "weights must sum to 1.0"

    holdings = fetch_wallet_holdings(wallet_address, chain)

    # Allow overriding to a specific token subset (per API spec)
    if tokens:
        holdings = {k: v for k, v in holdings.items() if k in tokens}

    vol = volatility_score(holdings)
    conc = concentration_score(holdings)
    liq = liquidity_score(holdings, chain)
    flags = contract_risk_flags(holdings, chain)

    w_vol, w_conc, w_liq = weights
    composite = (vol * w_vol) + (conc * w_conc) + (liq * w_liq)

    return RiskResult(
        wallet_address=wallet_address,
        risk_score=composite,
        volatility=vol,
        concentration=conc,
        liquidity=liq,
        contract_flags=flags,
    )


# ---------------------------------------------------------------------------
# Example FastAPI wiring (uncomment and adapt once fetch_* functions are real)
# ---------------------------------------------------------------------------
#
# from fastapi import FastAPI
# app = FastAPI()
#
# @app.post("/v1/risk-score")
# def risk_score_endpoint(wallet_address: str, chain: str, tokens: list[str] = None):
#     # NOTE: x402 payment verification middleware should run BEFORE this handler
#     result = compute_risk_score(wallet_address, chain, tokens)
#     return result.to_dict()
