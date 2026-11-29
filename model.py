"""Monthly trend strategy, following Group H notebook sections 3–9 and 11–12."""
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

TICKERS = ["SPY", "EFA", "IEF", "VNQ", "DBC"]
PORTFOLIOS = ["Our strategy", "Equal weight", "60/40"]
SNAPSHOT = Path(__file__).parent / "data" / "monthly.csv"


@dataclass
class Backtest:
    returns: pd.DataFrame
    wealth: pd.DataFrame
    drawdown: pd.DataFrame
    summary: pd.DataFrame
    turnover: pd.Series
    guard_months: pd.Series


def load_inputs() -> pd.DataFrame:
    data = pd.read_csv(SNAPSHOT, index_col="month", parse_dates=True)
    months = pd.date_range("2006-02-01", "2026-10-01", freq="MS")
    if not data.index.equals(months):
        raise ValueError("The data snapshot must contain every month from Feb 2006 to Oct 2026.")
    if not np.isfinite(data[TICKERS + ["TB3MS"]]).all().all() or (data[TICKERS] <= 0).any().any():
        raise ValueError("Invalid adjusted price or T-bill rate in the data snapshot.")
    return data


def backtest(data: pd.DataFrame, cost_bps: int = 0, *, window: int = 10,
             weights=(0.2,) * 5, drawdown_trigger: float = 0.0,
             common_sample: bool = False) -> Backtest:
    """Simulate lagged ETF positions. A positive trigger enables the optional cash rule."""
    if not 0 <= cost_bps <= 100:
        raise ValueError("Trading cost must be between 0 and 100 basis points.")
    if not isinstance(window, (int, np.integer)) or not 3 <= window <= 12:
        raise ValueError("Choose a moving average from 3 to 12 months.")
    weights = np.asarray(weights, dtype=float)
    if (weights.shape != (len(TICKERS),) or not np.isfinite(weights).all()
            or (weights < 0).any() or not np.isclose(weights.sum(), 1, rtol=0, atol=1e-9)):
        raise ValueError("The five nonnegative sleeve weights must sum to 100%.")
    if not 0 <= drawdown_trigger < 1:
        raise ValueError("The drawdown trigger must be a fraction between zero and one.")

    prices = data[TICKERS]
    asset_returns = prices.pct_change(fill_method=None)
    rf = (np.log1p(data["TB3MS"] / 100) / 12).shift(1)
    cash_simple = np.expm1(rf)
    average = prices.rolling(window).mean()
    first_signal = 11 if common_sample else window - 1
    signals = (prices > average).astype(float).iloc[first_signal:]
    months = signals.index[1:]
    fee = cost_bps / 10_000

    def strategy_path(positions):
        held = positions.shift(1).loc[months]
        sleeves = held * asset_returns.loc[months] + (1 - held).mul(cash_simple.loc[months], axis=0)
        switches = positions.diff().abs().loc[months] @ weights
        return np.log1p(sleeves @ weights) - switches * fee, switches

    strategy, turnover = strategy_path(signals)
    guard_months = pd.Series(False, index=months)
    if drawdown_trigger:
        # Observe the independent, unguarded strategy at the close. Its next-month
        # exposure can resume even while the guarded portfolio holds only bills.
        reference = np.exp(strategy.cumsum())
        peak = reference.cummax().clip(lower=1.0)
        off_at_close = (1 - reference / peak >= drawdown_trigger).reindex(signals.index, fill_value=False)
        effective = signals.mul((~off_at_close).astype(float), axis=0)
        strategy, turnover = strategy_path(effective)
        guard_months = off_at_close.shift(1, fill_value=False).loc[months]

    returns = pd.DataFrame({
        "Our strategy": strategy,
        "Equal weight": np.log1p(asset_returns.loc[months].mean(axis=1)),
        "60/40": np.log1p((0.6 * asset_returns.SPY + 0.4 * asset_returns.IEF).loc[months]),
    })
    anchor = pd.DataFrame(0.0, index=signals.index[:1], columns=PORTFOLIOS)
    wealth = np.exp(pd.concat([anchor, returns]).cumsum())
    drawdown = 1 - wealth / wealth.cummax()
    excess = returns.sub(rf.loc[months], axis=0)
    summary = pd.DataFrame({
        "Growth of $1": wealth.iloc[-1],
        "Annualised log return": returns.mean() * 12,
        "Annualised volatility": returns.std() * np.sqrt(12),
        "Sharpe ratio": excess.mean() / excess.std() * np.sqrt(12),
        "Maximum drawdown": drawdown.max(),
    })
    summary["Compound annual growth rate"] = np.expm1(summary["Annualised log return"])
    benchmark = excess["Equal weight"]
    if benchmark.var() > 0:
        beta = excess.apply(lambda series: series.cov(benchmark)) / benchmark.var()
        summary["Beta vs equal weight"] = beta
        summary["Annualised alpha vs equal weight"] = 12 * (excess.mean() - beta * benchmark.mean())
    active = returns.sub(returns["Equal weight"], axis=0)
    tracking = active.std() * np.sqrt(12)
    summary["Tracking error vs equal weight"] = tracking
    summary["Information ratio vs equal weight"] = 12 * active.mean() / tracking.where(tracking > 0)
    # The notebook reports endpoint CPI inflation for this exact investment period.
    if wealth.index[0] == pd.Timestamp("2006-11-01") and months[-1] == pd.Timestamp("2026-10-01"):
        annual_log_inflation = 0.02589834
        summary["Real compound annual growth rate"] = np.expm1(
            summary["Annualised log return"] - annual_log_inflation
        )
    return Backtest(returns, wealth, drawdown, summary, turnover, guard_months)
