"""Ad Campaign Performance Analyzer — Streamlit dashboard.

Run:  .venv/bin/streamlit run app.py
"""
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

DATA = Path(__file__).parent / "Week_1_Project_Data_Files"
PLATFORMS = ["Facebook", "Instagram", "Pinterest", "Twitter"]

st.set_page_config(page_title="Ad Campaign Analyzer", page_icon="📊", layout="wide")


# ---------------------------------------------------------------- data
@st.cache_data(show_spinner="Loading campaign data…")
def load():
    ev = pd.read_csv(DATA / "ad_events.csv", parse_dates=["timestamp"])
    ads = pd.read_csv(DATA / "ads.csv")
    camp = pd.read_csv(DATA / "campaigns.csv", parse_dates=["start_date", "end_date"])

    # Campaign "goal" is not a column in the dataset; the campaign name suffix
    # (Launch / Q3 / Summer / Winter) is the only strategic label, so we use it.
    camp["campaign_goal"] = camp["name"].str.replace(r"^Campaign_\d+_", "", regex=True)

    df = ev.merge(ads, on="ad_id", how="left").merge(camp, on="campaign_id", how="left")
    df["date"] = df["timestamp"].dt.normalize()
    df["audience"] = df["target_gender"] + " · " + df["target_age_group"]

    # Spend is not logged per event. We spread each campaign's total_budget
    # evenly over its impressions (an effective CPM), so any filtered slice
    # gets a proportional share of spend.
    imp = df["event_type"].eq("Impression")
    imp_per_camp = df[imp].groupby("campaign_id").size()
    cost_per_imp = camp.set_index("campaign_id")["total_budget"] / imp_per_camp
    df["spend"] = 0.0
    df.loc[imp, "spend"] = df.loc[imp, "campaign_id"].map(cost_per_imp).fillna(0)

    for e, col in [("Impression", "impressions"), ("Click", "clicks"), ("Purchase", "conversions")]:
        df[col] = df["event_type"].eq(e).astype(int)
    df["engagements"] = df["event_type"].isin(["Like", "Comment", "Share"]).astype(int)
    return df


def summarize(g, aov):
    s = g[["spend", "impressions", "clicks", "conversions", "engagements"]].sum()
    if isinstance(s, pd.Series):
        s = s.to_frame().T
    s = s.copy()
    s["revenue"] = s["conversions"] * aov
    s["ctr"] = s["clicks"] / s["impressions"].where(s["impressions"] > 0) * 100
    s["cvr"] = s["conversions"] / s["clicks"].where(s["clicks"] > 0) * 100
    s["cpc"] = s["spend"] / s["clicks"].where(s["clicks"] > 0)
    s["cpa"] = s["spend"] / s["conversions"].where(s["conversions"] > 0)
    s["roi"] = (s["revenue"] - s["spend"]) / s["spend"].where(s["spend"] > 0) * 100
    return s


df = load()

# ---------------------------------------------------------------- filters
st.sidebar.header("Filters")
dmin, dmax = df["date"].min().date(), df["date"].max().date()
dr = st.sidebar.date_input("Date range", (dmin, dmax), min_value=dmin, max_value=dmax)
if not isinstance(dr, (tuple, list)) or len(dr) != 2:
    st.sidebar.info("Pick an end date to apply the range.")
    dr = (dmin, dmax)

aov = st.sidebar.number_input("Assumed revenue per purchase ($)", 1.0, 10000.0, 150.0, 10.0,
                              help="The dataset has no revenue; ROI uses this value × purchases.")

def multi(label, col, options=None):
    opts = options or sorted(df[col].dropna().unique())
    return st.sidebar.multiselect(label, opts, default=opts)

channels = multi("Channel", "ad_platform", PLATFORMS)
audiences = multi("Audience (target gender · age)", "audience")
goals = multi("Campaign goal", "campaign_goal")

missing = [p for p in PLATFORMS if p not in df["ad_platform"].unique()]
if missing:
    st.sidebar.caption(f"⚠️ No data in this dataset for: {', '.join(missing)}.")

f = df[
    df["date"].between(pd.Timestamp(dr[0]), pd.Timestamp(dr[1]))
    & df["ad_platform"].isin(channels)
    & df["audience"].isin(audiences)
    & df["campaign_goal"].isin(goals)
]

st.title("📊 Ad Campaign Performance Analyzer")
st.caption(f"{dr[0]:%b %d, %Y} – {dr[1]:%b %d, %Y} · {len(f):,} events · "
           "Spend is allocated from campaign budgets per impression; ROI assumes "
           f"${aov:,.0f} revenue per purchase.")

if f.empty:
    st.warning("**No data matches the current filters.** Try widening the date range or "
               "selecting more channels, audiences, or campaign goals. "
               + (f"(Note: {', '.join(missing)} have no records in this dataset.)" if missing else ""))
    st.stop()

FMT = {"spend": "${:,.0f}", "revenue": "${:,.0f}", "impressions": "{:,.0f}", "clicks": "{:,.0f}",
       "conversions": "{:,.0f}", "engagements": "{:,.0f}", "ctr": "{:.2f}%", "cvr": "{:.2f}%",
       "cpc": "${:,.2f}", "cpa": "${:,.2f}", "roi": "{:+.1f}%"}
LABELS = {"spend": "Spend ($)", "revenue": "Revenue ($)", "impressions": "Impressions",
          "clicks": "Clicks", "conversions": "Conversions", "engagements": "Engagements",
          "ctr": "CTR (%)", "cvr": "Conv. rate (%)", "cpc": "CPC ($)", "cpa": "CPA ($)", "roi": "ROI (%)"}

GLOSSARY = {
    "spend": ("Spend ($)", "Campaign budget allocated to the selected events. Each campaign's total_budget is split evenly across its impressions, so Spend = impressions × (campaign budget ÷ campaign impressions).", "Derived (assumption)"),
    "impressions": ("Impressions", "Number of times an ad was shown (event_type = Impression).", "Raw count"),
    "clicks": ("Clicks", "Number of clicks on an ad (event_type = Click).", "Raw count"),
    "conversions": ("Conversions", "Number of purchases (event_type = Purchase).", "Raw count"),
    "engagements": ("Engagements", "Likes + Comments + Shares.", "Raw count"),
    "revenue": ("Revenue ($)", "Conversions × assumed revenue per purchase (set in the sidebar). The dataset has no revenue column.", "Derived (assumption)"),
    "ctr": ("CTR (%)", "Click-through rate = Clicks ÷ Impressions × 100. How often people who see an ad click it.", "Ratio"),
    "cvr": ("Conv. rate (%)", "Conversion rate = Conversions ÷ Clicks × 100. How often a click turns into a purchase.", "Ratio"),
    "cpc": ("CPC ($)", "Cost per click = Spend ÷ Clicks.", "Ratio"),
    "cpa": ("CPA ($)", "Cost per acquisition = Spend ÷ Conversions. What one purchase costs.", "Ratio"),
    "roi": ("ROI (%)", "Return on investment = (Revenue − Spend) ÷ Spend × 100. Above 0% means the campaign made more than it cost.", "Derived (assumption)"),
}

def fmt(k, v):
    return "—" if pd.isna(v) else FMT[k].format(v)

tab1, tab2, tab3, tab4, tab5 = st.tabs(["Overview", "Platform Comparison", "Campaign Details", "Time Series", "Glossary"])

# ---------------------------------------------------------------- overview
camps = summarize(f.groupby(["campaign_id", "name", "campaign_goal"]), aov).reset_index()
ranked = camps[camps["conversions"] > 0].sort_values(["roi", "conversions"], ascending=False)
best = ranked.iloc[0] if not ranked.empty else None

with tab1:
    if best is not None:
        st.success(
            f"🏆 **Most successful campaign: {best['name']}** ({best['campaign_goal']}) — "
            f"best ROI of {len(ranked)} campaigns with conversions under the current filters.  \n"
            f"ROI **{fmt('roi', best['roi'])}** · Conversions **{fmt('conversions', best['conversions'])}** · "
            f"Spend **{fmt('spend', best['spend'])}** · CPA **{fmt('cpa', best['cpa'])}** · "
            f"Conv. rate **{fmt('cvr', best['cvr'])}**")
        st.caption("Ranked by ROI. Because revenue = purchases × a fixed value, this is also the campaign "
                   "with the most purchases per dollar spent, so the winner doesn't depend on the "
                   "revenue-per-purchase setting.")
    else:
        st.info("No campaign has any conversions under the current filters, so there is no top campaign to highlight.")
    t = summarize(f, aov).iloc[0]
    cols = st.columns(4)
    for c, k in zip(cols * 2, ["spend", "clicks", "conversions", "roi", "impressions", "ctr", "cvr", "cpa"]):
        c.metric(LABELS[k], fmt(k, t[k]), help=GLOSSARY[k][1])

    st.subheader("Spend vs. conversions by week")
    wk = summarize(f.groupby(pd.Grouper(key="date", freq="W-MON")), aov).reset_index()
    wk = wk[wk["impressions"] > 0]
    fig = px.bar(wk, x="date", y="spend", labels={"date": "Week", "spend": "Spend ($)"})
    fig.add_scatter(x=wk["date"], y=wk["conversions"], name="Conversions (count)",
                    yaxis="y2", mode="lines+markers")
    fig.update_layout(yaxis=dict(title="Spend ($)", tickprefix="$"),
                      yaxis2=dict(title="Conversions (count)", overlaying="y", side="right"),
                      legend=dict(orientation="h", y=1.1), hovermode="x unified")
    fig.data[0].name = "Spend ($)"; fig.data[0].showlegend = True
    st.plotly_chart(fig)

# ---------------------------------------------------------------- platforms
with tab2:
    p = summarize(f.groupby("ad_platform"), aov).reindex([c for c in channels]).reset_index()
    p = p.rename(columns={"index": "ad_platform"})
    nodata = p[p["impressions"].fillna(0) == 0]["ad_platform"].tolist()
    if nodata:
        st.info(f"No records for **{', '.join(nodata)}** in the current selection — shown as empty.")
    p = p.fillna({"spend": 0, "impressions": 0, "clicks": 0, "conversions": 0})
    metric = st.radio("Compare by", ["spend", "clicks", "conversions", "roi", "ctr", "cvr", "cpa"],
                      format_func=LABELS.get, horizontal=True)
    c1, c2 = st.columns(2)
    c1.plotly_chart(px.bar(p, x="ad_platform", y=metric, color="ad_platform", text_auto=".3s",
                           labels={"ad_platform": "Channel", metric: LABELS[metric]},
                           title=f"{LABELS[metric]} by channel").update_layout(showlegend=False))
    pt = summarize(f.groupby(["ad_platform", "ad_type"]), aov).reset_index()
    c2.plotly_chart(px.bar(pt, x="ad_type", y=metric, color="ad_platform", barmode="group",
                           labels={"ad_type": "Ad format", metric: LABELS[metric], "ad_platform": "Channel"},
                           title=f"{LABELS[metric]} by ad format"))
    show = p.set_index("ad_platform")[list(FMT)].rename(columns=LABELS)
    st.dataframe(show.style.format({LABELS[k]: v for k, v in FMT.items()}, na_rep="—"),
                 width="stretch")

# ---------------------------------------------------------------- campaigns
with tab3:
    q = st.text_input("🔍 Search campaigns", placeholder="e.g. Winter, Campaign_12")
    c = camps.copy()
    if best is not None:
        c.loc[c["campaign_id"] == best["campaign_id"], "name"] = "🏆 " + best["name"]
    if q:
        c = c[c["name"].str.contains(q, case=False, regex=False)
              | c["campaign_goal"].str.contains(q, case=False, regex=False)]
    if c.empty:
        st.warning(f"No campaigns match “{q}” under the current filters.")
    else:
        c = c.sort_values("roi", ascending=False)
        st.caption(f"{len(c)} campaigns · sorted by ROI · 🏆 marks the most successful campaign · click a header to re-sort")
        st.dataframe(
            c.drop(columns="campaign_id"), hide_index=True, width="stretch",
            column_config={
                "name": "Campaign", "campaign_goal": "Goal",
                **{k: st.column_config.NumberColumn(LABELS[k], format=FMT[k].replace("{:", "%").replace("}", "").replace(",", ""))
                   for k in FMT}})
        st.download_button("Download CSV", c.to_csv(index=False), "campaigns.csv", "text/csv")

# ---------------------------------------------------------------- time series
with tab4:
    a, b, cc = st.columns(3)
    m = a.selectbox("Metric", list(FMT), index=2, format_func=LABELS.get)
    gran = b.selectbox("Granularity", ["Day", "Week", "Month"], index=1)
    split = cc.selectbox("Split by", ["None", "Channel", "Campaign goal", "Audience"])
    freq = {"Day": "D", "Week": "W-MON", "Month": "MS"}[gran]
    keys = [pd.Grouper(key="date", freq=freq)]
    col = {"Channel": "ad_platform", "Campaign goal": "campaign_goal", "Audience": "audience"}.get(split)
    if col:
        keys.append(col)
    ts = summarize(f.groupby(keys), aov).reset_index()
    ts = ts[ts["impressions"] > 0]
    st.plotly_chart(px.line(ts, x="date", y=m, color=col, markers=True,
                            labels={"date": gran, m: LABELS[m], col or "": split}))

    st.subheader("When do users convert?")
    order_d = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    order_t = ["Morning", "Afternoon", "Evening", "Night"]
    h = f.groupby(["day_of_week", "time_of_day"])[["conversions", "clicks"]].sum().reset_index()
    h["cvr"] = h["conversions"] / h["clicks"].where(h["clicks"] > 0) * 100
    hm = h.pivot(index="time_of_day", columns="day_of_week", values="cvr").reindex(index=order_t, columns=order_d)
    st.plotly_chart(px.imshow(hm, text_auto=".1f", aspect="auto", color_continuous_scale="Blues",
                              labels={"color": "Conv. rate (%)", "x": "Day", "y": "Time of day"}))

# ---------------------------------------------------------------- glossary
with tab5:
    st.subheader("Metric glossary")
    st.caption("How each metric is calculated. \"Derived (assumption)\" metrics depend on choices "
               "made because the dataset has no spend or revenue columns.")
    st.dataframe(pd.DataFrame(GLOSSARY.values(), columns=["Metric", "Definition", "Type"]),
                 hide_index=True, width="stretch")
    st.markdown("**Other terms**\n"
                "- **Channel**: the ad platform (Facebook, Instagram; Pinterest and Twitter have no data).\n"
                "- **Audience**: the ad's target gender · target age group.\n"
                "- **Campaign goal**: taken from the campaign name suffix (Launch, Q3, Summer, Winter).\n"
                "- **Ad format**: Carousel, Image, Stories or Video.")
