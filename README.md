# Group H Strategies

An interactive Streamlit companion to Group H’s investor prospectus for 2270 Financial Modelling. Move the trading-cost slider to see how much of our strategy’s return survives trading friction. Compare the growth of one dollar, drawdowns and risk-adjusted performance with two monthly rebalanced benchmarks.

## Run locally

Use Python **3.12**. From the repository root:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

In Windows PowerShell, use `py -3.12 -m venv .venv` and `.\.venv\Scripts\Activate.ps1` for the first two commands. Open the local URL printed by Streamlit. The app includes its historical inputs, fonts and artwork. It needs no data download or API credentials at runtime.

## Publish on GitHub and Streamlit Community Cloud

1. Create an empty GitHub repository for the assignment. Upload the **contents** of this project so that `app.py`, `model.py`, `requirements.txt`, `.streamlit/config.toml`, `data/`, `static/`, `assets/` and `tests/` are in their original locations. The hidden `.streamlit` directory configures the app theme.
2. To publish from the included local Git repository, run the following from this directory, replacing `YOUR-ACCOUNT/YOUR-REPO` with the actual repository path. If starting from the ZIP, run `git init -b main`, `git add .`, and `git commit -m "Add Trend Study app"` first. Uploading through GitHub’s website is also sufficient if the complete directory structure is retained.

   ```sh
   git remote add origin https://github.com/YOUR-ACCOUNT/YOUR-REPO.git
   git push -u origin main
   ```

3. Sign in to [Streamlit Community Cloud](https://share.streamlit.io/). Select **Create app**, choose the existing-app option, then select your repository, branch `main`, and entrypoint `app.py`. Set Python **3.12** under **Advanced settings** and deploy.
4. Open the hosted app, set trading costs to **50 bps**, and check that strategy wealth reads **$2.38**. Share the resulting `.streamlit.app` URL and the GitHub repository URL with the marker. If either is private, grant the marker access.

[Official deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)

## How to read the comparison

The default is the prospectus’s **before-costs** result. The slider covers 0–100 basis points per unit of capital switched, in 1 bp increments. Setting it to 10 bps charges 0.10% per switch. At the 50 bp stress setting the annualised log return drops to 4.36%, while the maximum drawdown rises to 12.31%.

| Notebook result | Growth of $1 | Annualised log return | Sharpe | Maximum drawdown |
| --- | ---: | ---: | ---: | ---: |
| Trend, 0 bps | $2.86 | 5.28% | 0.56 | 11.16% |
| Trend, 10 bps | $2.76 | 5.10% | 0.53 | 11.39% |
| Trend, 50 bps | $2.38 | 4.36% | 0.42 | 12.31% |
| Equal weight | $3.18 | 5.82% | 0.34 | 43.49% |
| 60/40 SPY/IEF | $4.67 | 7.73% | 0.66 | 29.46% |

## Reproducing the model

The bundled `data/monthly.csv` records 249 months from February 2006 to October 2026. It was retrieved on 27 November 2026. Each first-of-month date labels that month's adjusted closing price. The source query follows notebook §2: Yahoo Finance via `yfinance.download` with tickers SPY, EFA, IEF, VNQ and DBC, start `2006-02-01`, end `2026-11-01` (exclusive), interval `1mo`, and `auto_adjust=True`. The sixth column is FRED’s [TB3MS series](https://fred.stlouisfed.org/series/TB3MS), an annual rate expressed in percent. The snapshot fixes the submission sample and avoids changes from later vendor revisions.

- **Signals and returns (§§3–5).** An ETF is active if its adjusted price exceeds its ten-month simple moving average, including the signal month. Each sleeve earns the following month’s ETF simple return when active and the monthly effective cash return implied by the preceding TB3MS quote otherwise. Each portfolio weights its sleeves’ simple returns, then takes the log of one plus the result. Both benchmarks use this same aggregation rule.
- **Costs (§11).** Month-end turnover equals the mean absolute change in the five binary signals from the previous month. Net strategy log return equals gross log return less that month’s turnover times cost in decimal units. The model includes signal trades only. Both benchmarks earn their gross returns at every cost setting.
- **Wealth and risk (§§6–8).** Wealth starts at one at the end of November 2006. It compounds by exponentiating cumulative log returns for the 239 months from December 2006. Drawdown equals one minus wealth divided by its running peak. Average log return scales by 12 and sample volatility by √12. The Sharpe ratio uses monthly excess returns over the lagged T-bill rate in both numerator and denominator. The comparison includes nominal CAGR and relative measures against equal weight. For the November 2006–October 2026 wealth period it also shows real CAGR using the annualised log inflation implied by notebook Table 1a (2.589834%).

`model.py` contains the calculations. `app.py` renders the controls, chart and comparison. To check the displayed precision against the notebook’s Tables 1a and 2:

```sh
python -m unittest discover -s tests -v
```

## Visual assets

The five-panel illustration was generated for this app. Geist and Instrument Serif are distributed under the SIL Open Font License. Both license files are included in `static/`.

## Explore alternative assumptions

- **Moving average.** Choose 3–12 monthly closes. By default the first return follows the selected window’s first signal. Enable **Use the same dates for every moving average** to compare windows on February 2007–October 2026, as in notebook Table A4. The saved price snapshot places DBC marginally above its October 2012 eight-month average. In that window the app shows 5.35% annualised log return and 6.75% volatility, compared with 5.33% and 6.74% in Table A4. Each run evaluates both benchmarks on precisely the strategy’s dates.
- **Asset weights.** Enter percentages for SPY, EFA, IEF, VNQ and DBC under **Asset weights and drawdown rule**, then select **Apply weights**. Weights must total 100%. Set a sleeve to zero to exclude a fund. Signal turnover and portfolio simple returns use the applied weights. The portfolio cards show the current sleeve sizes. The equal-weight and 60/40 benchmarks retain their original weights.
- **Drawdown trigger.** Zero switches the rule off. A positive threshold enables an app-specific scenario. At each close, observe a reference copy of our strategy with the selected settings, net of ordinary signal costs, from the beginning of the selected sample. When its wealth is at least the selected percentage below its running peak (initial wealth $1 included), target T-bills for all sleeves for the following month. Resume the current ETF signals once the reference drawdown is below the threshold. The guarded strategy pays the selected fee on actual changes in effective positions, including exits and re-entries. Its reported maximum drawdown is the realised loss on its own net wealth path and may exceed the trigger.
- **Reset to prospectus** restores 10 months, five 20% sleeves, zero costs, the original sample and the disabled drawdown rule.
