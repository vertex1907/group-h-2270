from base64 import b64encode
from html import escape
from pathlib import Path
from unicodedata import normalize

import plotly.graph_objects as go
import streamlit as st

from model import PORTFOLIOS, TICKERS, backtest, load_inputs


st.set_page_config(page_title="Group H Strategies", layout="wide")
ROOT = Path(__file__).parent
COLOURS = ["#d8f7b8", "#86aac9", "#d3afa0"]
ASSETS = ["US equities", "International equities", "US Treasuries", "US real estate", "Commodities"]


@st.cache_data(show_spinner=False)
def inputs():
    return load_inputs()


@st.cache_data(show_spinner=False)
def team_section():
    members = []
    for portrait in sorted((ROOT / "assets" / "team").glob("*.jpg")):
        name = escape(normalize("NFC", portrait.stem))
        photo = b64encode(portrait.read_bytes()).decode("ascii")
        members.append(
            f'<figure><img src="data:image/jpeg;base64,{photo}" alt="" width="160" height="160">'
            f'<figcaption>{name}</figcaption></figure>'
        )
    return (
        '<section class="team" aria-label="Group H team members">'
        f'<div class="team-grid">{"".join(members)}</div></section>'
    ) if members else ""


def portfolio_header(weights, *, animate_logo):
    cards = "".join(
        f'<article class="asset" style="--pos:{i * 25}%;--weight:{weight}" '
        f'title="{name} ({ticker}) · {weight}%" aria-label="{name}, {ticker}, {weight}%">'
        f'<span class="weight">{weight}%</span>'
        f'<div class="caption"><span class="fund">{ticker}</span>'
        f'<span class="name">{name}</span></div></article>'
        for i, (ticker, name, weight) in enumerate(zip(TICKERS, ASSETS, weights)) if weight
    )
    return f"""
    <nav class="mast" aria-label="Page navigation">
      <a class="group-mark" href="#portfolio" target="_self">Group H</a>
      <div class="nav-end"><a href="#portfolio-construction" target="_self">Method</a><a class="pill" href="#backtest" target="_self">Explore backtest</a></div>
    </nav>
    <section class="hero" id="portfolio">
      <div class="hero-copy">
      <img class="nova-mark{' nova-enter' if animate_logo else ''}" src="data:image/png;base64,{b64encode((ROOT / 'assets' / 'nova.png').read_bytes()).decode('ascii')}"
           alt="NOVA School of Business &amp; Economics">
      <h1>Group H Strategies</h1>
      </div>
      {team_section()}
      <h2 class="strategy-heading"><em>Our Strategy</em></h2>
      <div class="rail" tabindex="0" aria-label="ETF sleeve allocations">{cards}</div>
    </section>"""


def performance_chart(test, view):
    growth = view == "Growth of $1"
    data = test.wealth if growth else test.drawdown
    figure = go.Figure()
    # SVG traces paint in insertion order. Draw the strategy above both benchmarks.
    traces = list(zip(PORTFOLIOS, COLOURS))
    for name, colour in traces[1:] + traces[:1]:
        figure.add_scatter(
            x=data.index, y=data[name], mode="lines", name=name,
            line=dict(color=colour, width=3.2 if name == PORTFOLIOS[0] else 1.8),
            hovertemplate=name + " · " + ("%{y:$,.2f}" if growth else "%{y:.2%}") + "<extra></extra>",
        )
    figure.update_layout(
        height=355, margin=dict(t=8, r=8, b=36, l=0), showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Geist, sans-serif", size=13, color="#bdc1b7"),
        hovermode="x unified", hoverlabel=dict(bgcolor="#1d211d", font_color="#f4f5ef"),
        xaxis=dict(showgrid=False, automargin=True, tickformat="%Y", hoverformat="%b %Y", nticks=7, fixedrange=True),
        yaxis=dict(showgrid=False, zeroline=False, nticks=9, fixedrange=True,
                   tickformat="$,.2f" if growth else ".0%", automargin=True,
                   autorange=True if growth else "reversed"),
    )
    keys = "".join(
        f'<span><i class="keyline" style="border-color:{c}"></i>{label}</span>'
        for label, c in zip(PORTFOLIOS, COLOURS)
    )
    st.html(f'<div class="chart-key">{keys}</div>')
    st.plotly_chart(figure, width="stretch", theme=None, config={"displayModeBar": False,
                                                                "scrollZoom": False})


@st.fragment
def chart_views(test):
    view = st.radio("Chart view", ["Growth of $1", "Drawdown"], horizontal=True, label_visibility="collapsed")
    st.html('<div class="chart-note">' + (
        f"Value of one dollar invested at the end of {test.wealth.index[0]:%B %Y}."
        if view == "Growth of $1" else 'Percentage below the previous month-end peak. Deeper falls appear lower.'
    ) + '</div>')
    performance_chart(test, view)


def comparison(test):
    rows = []
    measures = [
        ("Growth of $1", "${:.2f}"), ("Annualised log return", "{:.2%}"),
        ("Compound annual growth rate", "{:.2%}"),
        ("Annualised volatility", "{:.2%}"), ("Sharpe ratio", "{:.2f}"),
        ("Maximum drawdown", "{:.2%}"),
        ("Real compound annual growth rate", "{:.2%}"),
        ("Beta vs equal weight", "{:.2f}"),
        ("Annualised alpha vs equal weight", "{:.2%}"),
        ("Information ratio vs equal weight", "{:.2f}"),
        ("Tracking error vs equal weight", "{:.2%}"),
    ]
    for metric, fmt in measures:
        if metric not in test.summary:
            continue
        values = [fmt.format(v) if v == v else "—" for v in test.summary[metric]]
        cells = "".join(f"<td>{value}</td>" for value in values)
        rows.append(f"<tr><th scope='row'>{metric}</th>{cells}</tr>")
    # Miniatures share both axes so their slopes and ending heights are comparable.
    low, high = test.wealth.min().min(), test.wealth.max().max()
    headers = []
    for name, colour in zip(PORTFOLIOS, COLOURS):
        series = test.wealth[name]
        points = " ".join(
            f"{i / (len(series) - 1) * 158 + 1:.2f},{36 - (v - low) / (high - low) * 34:.2f}"
            for i, v in enumerate(series)
        )
        headers.append(f'''<th scope="col"><span class="series-name">{name}</span>
            <svg class="mini-chart" viewBox="0 0 160 38" preserveAspectRatio="none" aria-hidden="true">
            <polyline points="{points}" fill="none" stroke="{colour}" stroke-width="1.6"
            stroke-linejoin="round" vector-effect="non-scaling-stroke" pathLength="1"/></svg></th>''')
    render_table = st.components.v2.component(
        "benchmark_comparison", html='<section class="comparison-panel"></section>',
        js=(ROOT / "assets" / "reveal.js").read_text(),
    )
    markup = f"""<h3 id="comparison-title">Benchmark comparison</h3>
    <div class="table-wrap"><table class="compare" aria-labelledby="comparison-title">
    <thead><tr><th scope="col">Measure</th>{''.join(headers)}</tr></thead>
    <tbody>{''.join(rows)}</tbody></table></div>"""
    render_table(key="benchmark_comparison", data=markup, isolate_styles=False)


DEFAULT_WEIGHTS = (20,) * len(TICKERS)


def apply_weights():
    draft = tuple(int(st.session_state[f"weight_{ticker}"]) for ticker in TICKERS)
    if sum(draft) != 100:
        st.session_state.weight_error = (
            f"These weights total {sum(draft)}%. Set the total to 100% and apply again. "
            "The results still use the last applied weights."
        )
        return
    st.session_state.applied_weights = draft
    st.session_state.weight_error = ""


def reset_assumptions():
    st.session_state.update(window=10, cost=0, trigger=0, common_sample=False,
                            applied_weights=DEFAULT_WEIGHTS, weight_error="")
    for ticker in TICKERS:
        st.session_state[f"weight_{ticker}"] = 20


@st.cache_data(show_spinner=False)
def app_styles(css):
    for filename, mime in (("five-assets.jpg", "image/jpeg"), ("Geist.ttf", "font/ttf"),
                           ("InstrumentSerif-Italic.ttf", "font/ttf")):
        encoded = b64encode((ROOT / "static" / filename).read_bytes()).decode("ascii")
        css = css.replace(f"app/static/{filename}", f"data:{mime};base64,{encoded}")
    return css


st.html("<style>" + app_styles((ROOT / "assets" / "style.css").read_text()) + "</style>")
if "applied_weights" not in st.session_state:
    reset_assumptions()

# Run the backtest from the stored widget values before drawing the page.
# Drawing the hero and heading in place, instead of filling st.empty()
# placeholders later, keeps the page height stable on every rerun,
# so the browser no longer jumps back to the top.
weights = st.session_state.applied_weights
test = backtest(inputs(), st.session_state.cost, window=st.session_state.window,
                weights=[w / 100 for w in weights],
                drawdown_trigger=st.session_state.trigger / 100,
                common_sample=st.session_state.common_sample)
dates = test.returns.index
st.html(portfolio_header(weights, animate_logo=not st.session_state.get("logo_shown", False)))
st.session_state.logo_shown = True
st.html(f"""<section id="backtest" class="section-head">
<div><div class="section-tag">Historical performance</div><h2>The backtest</h2></div>
<div class="dates">{dates[0]:%B %Y} – {dates[-1]:%B %Y}<br>{len(dates)} monthly returns</div></section>""")
with st.container(key="controls"):
    left, right = st.columns(2, gap="large")
    with left:
        window = st.slider("Moving average", 3, 12, format="%d months", key="window",
                           help="Number of month-end prices in each ETF’s simple moving average. The prospectus uses 10.")
    with right:
        cost = st.slider("Trading cost per switch", 0, 100, format="%d bps", key="cost",
                         help="10 bps is the prospectus base cost, 50 bps its higher-cost case. The fee applies to the amount switched.")
    with st.expander("Asset weights and drawdown rule"):
        with st.form("allocation"):
            st.markdown("**ETF sleeve weights**")
            cols = st.columns(len(TICKERS))
            for col, ticker, asset in zip(cols, TICKERS, ASSETS):
                col.number_input(f"{ticker} (%)", 0, 100, step=1, key=f"weight_{ticker}", help=asset)
            st.form_submit_button("Apply weights", on_click=apply_weights,
                                  help="Enter five percentages adding to 100, then apply the allocation.")
        if st.session_state.get("weight_error"):
            st.warning(st.session_state.weight_error)
        trigger = st.slider("Drawdown trigger (0% = off)", 0, 40, format="%d%%", key="trigger")
        st.caption("Optional scenario rule. When the same strategy without the guard closes at or beyond "
                   "this loss from its peak, all sleeves hold T-bills next month. ETF signals resume "
                   "after the reference drawdown falls below the trigger. Losses can exceed the threshold.")
    common_sample = st.checkbox("Use the same dates for every moving average", key="common_sample",
                                help="Starts in February 2007, after the longest (12-month) warm-up. This matches notebook Table A4.")
    st.button("Reset to prospectus", on_click=reset_assumptions, key="reset_assumptions")
if trigger:
    st.caption(f"The {trigger}% drawdown rule allocated the whole strategy to T-bills for "
               f"{int(test.guard_months.sum())} of {len(dates)} return months.")
if "Compound annual growth rate" not in test.summary:
    st.warning("This deployment is using an earlier model. Its results may differ from the revised prospectus. "
               "Update the repository’s root model.py and reboot the app.")
strategy = test.summary.loc["Our strategy"]
metrics = [
    ("Growth of $1", f"${strategy['Growth of $1']:.2f}"),
    ("Annualised log return", f"{strategy['Annualised log return']:.2%}"),
    ("Maximum drawdown", f"−{strategy['Maximum drawdown']:.2%}"),
]
st.html('<div class="readings" aria-label="Our strategy results">' + "".join(
    f'<div class="reading"><div class="label">{name}</div><div class="value">{value}</div></div>'
    for name, value in metrics) + '</div>')
with st.container(key="performance"):
    chart_views(test)
    comparison(test)
st.html("""
<section id="portfolio-construction" class="method">
<h2>Portfolio construction</h2>
<div class="method-grid">
<div><h3>The investor</h3><p>The prospectus considers a dollar-based investor five to ten years from retirement who aims to beat inflation and limit peak-to-trough losses to around 20%.</p></div>
<div><h3>The monthly rule</h3><p>The prospectus assigns 20% to each sleeve and uses a ten-month simple moving average. The backtest uses your selected weights and window. A close above that average earns the ETF return next month. Otherwise, the sleeve earns the prior month’s three-month T-bill rate.</p></div>
<div><h3>The comparison</h3><p>Equal weight holds all five funds at 20% each. The 60/40 portfolio holds 60% SPY and 40% IEF. All three portfolios rebalance monthly.</p></div></div></section>""")
with st.expander("Calculation notes and data"):
    st.markdown(f"""
The model weights monthly ETF and cash **simple returns**, then takes the log of one plus the portfolio return, as in notebook §5. Wealth starts at $1 and compounds as the exponential of cumulative log returns. Annualised return is 12 times mean monthly log return. Annualised volatility uses the sample standard deviation times √12.

The Sharpe ratio uses the mean and sample standard deviation of monthly returns in excess of T-bills, annualised by √12. Drawdown measures the loss from the highest previous wealth value, including the initial $1.

At each month-end, each fund entering or leaving the portfolio contributes its selected sleeve weight to turnover. Notebook §11 subtracts the selected cost times that turnover from the strategy’s log return for that month. When the drawdown rule is enabled, switches into and out of the guard also incur trading costs. The guard monitors a separate copy of our strategy after its ordinary signal costs. Both benchmarks keep their prospectus allocations and carry zero switch costs.

The bundled snapshot holds 249 monthly adjusted ETF closes from Yahoo Finance and the FRED TB3MS rate from February 2006 through October 2026. In this scenario, the first investment is at the end of {test.wealth.index[0]:%B %Y}. Returns are in USD. For the prospectus dates, real compound growth adjusts for the notebook’s endpoint CPI inflation (2.59% annualised log inflation). Other sample periods show nominal results only.
""")
st.html('<footer class="foot">Group H &nbsp; / &nbsp; 2270 Financial Modelling &nbsp; / &nbsp; 2026–27</footer>')
