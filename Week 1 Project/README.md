# Week 1 — Ad Campaign Performance Analyzer

A Streamlit + pandas + Plotly dashboard built on the Kaggle ad-campaign dataset in `Week_1_Project_Data_Files/`.

## Run
```bash
python3 -m venv .venv && .venv/bin/pip install streamlit pandas plotly
.venv/bin/streamlit run app.py
```

## Views
| Tab | What it shows |
|---|---|
| **Overview** | A banner highlighting the most successful campaign (best ROI among campaigns with conversions; it updates with the filters), KPI tiles (spend $, clicks, conversions, ROI %, impressions, CTR %, conversion rate %, CPA $) and a weekly spend-vs-conversions chart with two axes |
| **Platform Comparison** | Bar charts by channel and by ad format, with a metric switcher, plus a table of every metric per channel |
| **Campaign Details** | The top campaign marked with 🏆, and a searchable, sortable table of each campaign's metrics, with CSV download |
| **Time Series** | Any metric by day, week or month, optionally split by channel, goal or audience, plus a heatmap of conversion rate by day and time of day |

**Global filters** in the sidebar: date range, channel, audience (target gender · age group), and campaign goal. All four tabs read from the same filtered dataframe, so they always agree.

## How the dataset was mapped to the brief (assumptions)
The brief assumes columns that this dataset doesn't have:

| Brief needs | What the dataset has | How I handled it |
|---|---|---|
| Spend | Only `campaigns.total_budget` | Each campaign's budget is split evenly across its impressions (an effective CPM). Every filtered slice gets its share of spend. |
| Conversions | `event_type = Purchase` | Counted as conversions. Clicks are `Click` events and impressions are `Impression` events. |
| ROI | No revenue column | ROI = (purchases × *assumed revenue per purchase* − spend) / spend. The revenue value can be set in the sidebar (default $150). |
| Campaign goal | No goal column | Taken from the campaign name suffix: Launch, Q3, Summer, Winter. |
| Audience | `ads.target_gender`, `ads.target_age_group` | Combined into one "Audience" label. |
| Pinterest, Twitter | **Only Facebook and Instagram exist in the data** | Both still appear in the channel filter. The app says clearly that they have no data. It does not invent numbers. |

## Checks done (automated with `streamlit.testing.AppTest`)
- Default load: no exceptions. Totals: $2.38M spend, 339,812 impressions, 40,079 clicks, 2,031 conversions. These match the raw CSV counts.
- Channel = Pinterest only → the "No data matches the current filters" warning appears and the views stop cleanly.
- Channel = Instagram + Twitter → KPIs update, and the Platform tab notes that Twitter has no records.
- Campaign search with no matches → a clear warning.
- Time-series split by Channel or Audience → renders with no errors.
- Every metric label shows its unit: ($), (%) or a count.

## Prompt log
1. *"You are an ad campaign performance analyzer… build four views… global filters…"* (the brief) plus a description of the four CSVs.
2. I first looked at the data: checked the headers, row counts, `event_type` values, platform values and date ranges. This showed the gaps listed above.
3. I built `app.py` in one pass. Shared helpers (`load`, `summarize`) keep the metric math in one place.
4. I tested with a headless `AppTest` script that covers the default load, empty filters, missing channels, empty search and series splits.

## Bugs and iterations
- **Missing channels:** the brief names 4 platforms, but the data has only 2. I first considered filtering only on platforms that exist. I chose to keep all 4 and show explicit "no data" messages, so the marketer isn't misled.
- **Divide-by-zero (prevented in advance):** ratio metrics on groups with zero clicks, impressions or spend would come out as `inf`. Each ratio now divides only when its denominator is > 0, and shows "—" otherwise.
- **Date picker mid-selection:** `st.date_input` returns a 1-tuple while the user is still picking a range. That broke the filter, so now the app falls back to the full range and shows a hint.
- **Streamlit deprecation:** `use_container_width` was replaced with `width="stretch"`.
- **Plotly warning ("keyword arguments have been deprecated… use config"):** in Streamlit 1.50, `st.plotly_chart` has no `width` option, so the `width="stretch"` added in the previous fix was treated as a deprecated extra argument. Removed it from the 5 chart calls; charts still fill the container by default. `st.dataframe` keeps `width="stretch"`, which it supports.
- **ROI is negative at the default revenue value** (−87% at $150 per purchase). This is expected: spend ≈ $2.38M and there are 2,031 purchases, so CPA ≈ $1,173. Break-even is a revenue value of about $1,175 per purchase. This is the main finding to discuss with a marketer: budgets far exceed what the conversion volume supports.

## Metric glossary
Also shown in the app's **Glossary** tab, and as hover tooltips on the Overview KPI tiles.

| Metric | Definition | Type |
|---|---|---|
| Spend ($) | Campaign budget allocated to the selected events: impressions × (campaign budget ÷ campaign impressions) | Derived (assumption) |
| Impressions | Times an ad was shown (`Impression` events) | Raw count |
| Clicks | Clicks on an ad (`Click` events) | Raw count |
| Conversions | Purchases (`Purchase` events) | Raw count |
| Engagements | Likes + Comments + Shares | Raw count |
| Revenue ($) | Conversions × assumed revenue per purchase (sidebar input) | Derived (assumption) |
| CTR (%) | Clicks ÷ Impressions × 100 | Ratio |
| Conv. rate (%) | Conversions ÷ Clicks × 100 | Ratio |
| CPC ($) | Spend ÷ Clicks | Ratio |
| CPA ($) | Spend ÷ Conversions | Ratio |
| ROI (%) | (Revenue − Spend) ÷ Spend × 100 | Derived (assumption) |

Other terms: **Channel** = ad platform. **Audience** = target gender · target age group. **Campaign goal** = campaign name suffix. **Ad format** = Carousel, Image, Stories or Video.
