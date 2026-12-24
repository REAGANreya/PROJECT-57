# PROJECT 57: Data Dictionary

Describes `wfp_food_prices_uga.csv` as found in the repository. Only fields present in the file are listed in section 2. Fields that the project proposes to create later are listed separately in section 6 and are marked as not existing in the dataset.

Project scope **[CONFIRMED]**: food commodities only (processed and unprocessed). Rows with `category = non-food` are outside the modelling scope but remain in the raw file, which is never edited. Counts in sections 1 to 3 describe the whole file unless marked "in scope". In scope: 24,169 rows, 16 commodities, 360 series (348 Retail, 12 Wholesale), all 43 markets **[VERIFIED]**.

Labels: **[VERIFIED]** recomputed from the file. **[NOT DOCUMENTED]** the repository does not say; the meaning is not confirmed by a project source. **[RECOMMENDED]** project proposal.

## 1. File

| Property | Value |
|---|---|
| File | `wfp_food_prices_uga.csv` (repository root, unchanged) |
| SHA-256 | `d61552b3e9f5c65435386733a1fdd0c2061923842547e0b2d98f377f60b7bc10` |
| Rows, columns | 31,940 rows, 16 columns **[VERIFIED]** |
| Header | One header row. The second line is data (there is no extra tag row). **[VERIFIED]** |
| Line endings | CRLF **[VERIFIED]** |
| Date range | 2006-01-15 to 2026-07-15, 247 distinct dates, every calendar month in the span present **[VERIFIED]** |
| Source, retrieval date, licence | **[NOT DOCUMENTED]**. The file name and `priceflag`/`pricetype` conventions suggest the World Food Programme (WFP) food price data, but this is an inference. Owner to confirm. |
| Missing values | None (no empty or NA cells) **[VERIFIED]** |
| Day of month | Always 15 in all 31,940 rows **[VERIFIED]**. The data holds one value per series per month and says nothing about differences between days. **[NOT DOCUMENTED]** whether the value is a single observation or a monthly average. |
| Exact duplicate rows | None **[VERIFIED]** |
| Duplicates on (date, market_id, commodity_id, pricetype, unit) | None **[VERIFIED]** |

## 2. Columns

Distinct counts for `date`, `admin1`, `admin2`, `market`, `market_id`, `latitude`, `longitude`, `category`, `commodity`, `commodity_id`, `unit`, `priceflag`, `pricetype`, `currency`, `price` and `usdprice` come from the notebook's `nunique()` output and were rechecked where noted.

| # | Column | Type | Distinct | Description and verified facts | Role in the project |
|---|---|---|---|---|---|
| 1 | `date` | text `YYYY-MM-DD` | 247 | Observation month. Always the 15th. Stored as text in the CSV. | Time index. Source of all temporal features. Basis of the farmer's date (input 7), which is chosen by the farmer and is not a column in the dataset. Day of month is always 15 in the data and is not a model feature. |
| 2 | `admin1` | text | 37 | Administrative level 1. In this dataset the values are Ugandan districts (for example Kampala, Lira, Arua). The notebook calls it "district". Each market belongs to exactly one `admin1`. | Farmer input 1 (District). Also an identity feature. |
| 3 | `admin2` | text | 40 | Administrative level 2 (called "county" in the notebook). Three districts have two values: Arua (Terego, Arua Municipality), Nakapiripirit (Kadani, Pian), Hoima (Buhaguzi, Bugahya). | Not a farmer input. Redundant with market. |
| 4 | `market` | text | 43 | Market name. 13 names end with "(refugee settlement)". Each name maps to one `market_id`, one latitude and one longitude. | Farmer input 2 (Market). Also an identity feature. |
| 5 | `market_id` | integer | 43 | Market identifier, range 257 to 7957. One-to-one with `market`. | Series key. |
| 6 | `latitude` | decimal | 41 | Range -1.25 to 3.57. Fewer distinct values than markets, so some markets share coordinates. | Optional location feature. |
| 7 | `longitude` | decimal | 41 | Range 29.99 to 34.83. As above. | Optional location feature. |
| 8 | `category` | text | 8 | Product category. Values: cereals and tubers, pulses and nuts, vegetables and fruits, oil and fats, meat/fish/eggs (`meat, fish and eggs`), milk and dairy, miscellaneous food, non-food. Each commodity has exactly one category. | Farmer input 3 (Category). Also an identity feature. |
| 9 | `commodity` | text | 38 | Commodity name. See section 3. | Farmer input 4 (Commodity). Also an identity feature. |
| 10 | `commodity_id` | integer | 38 | Range 50 to 1006. One-to-one with `commodity`. | Series key. |
| 11 | `unit` | text | 5 | Unit of measure of `price`. Values: KG (23,169 rows), Unit (4,628), L (3,225), Packet (650), Pair (268). Each commodity has exactly one unit, so unit is constant within a series. | Farmer input 5 (Unit), read from the dataset automatically. Part of the series definition. |
| 12 | `priceflag` | text | 1 | Only value: `actual` (all rows). Its definition is **[NOT DOCUMENTED]**. | None (constant). |
| 13 | `pricetype` | text | 2 | `Retail` (30,492 rows) or `Wholesale` (1,448 rows). Wholesale appears only in Busia, Owino, Lira and Masindi. Rice is Wholesale only. | Farmer input 6 (Price type). Part of series key. Retail and Wholesale are never mixed. |
| 14 | `currency` | text | 1 | Only value: `UGX` (all rows). | Displayed with outputs. Not a feature. |
| 15 | `price` | decimal | 5,923 | Nominal price in UGX per `unit`. Range 2 to 66,608. No zero or negative values. | **Target.** |
| 16 | `usdprice` | decimal | 802 | Price in US dollars, apparently `price` converted at a monthly exchange rate. The implied rate (price divided by usdprice) ranges about 1,544 to 4,030 UGX per USD, median about 3,667. The conversion method is **[NOT DOCUMENTED]**. Range 0.00057 to 18.15. | **Excluded from all model inputs** (leakage). |

## 3. Commodities by category [VERIFIED]

| Category | Commodities (unit) |
|---|---|
| cereals and tubers | Cassava (fresh), Cassava flour, Maize, Maize (white), Maize flour, Millet, Millet flour, Rice, Sorghum (all KG) |
| pulses and nuts | Beans (KG) |
| vegetables and fruits | Leafy vegetables, Plantains (KG) |
| oil and fats | Oil (vegetable) (L) |
| meat, fish and eggs | Fish (dry) (KG) |
| milk and dairy | Milk (fresh) (L) |
| miscellaneous food | Salt (KG) |
| non-food (22 commodities) | Basin, Batteries, Charcoal, Exercise Book (48 pages), Firewood, Hoe, Jerrycan (20L), Jerrycan (5L), Laundry soap, Mug (plastic), Nails, Panga, Pen, Pencil, Plate (plastic), Pole, Rope, Sanitary pads, Serving spoon, Torch, Underwear, Wooden mingle |

Units for non-food items include KG (Charcoal, Firewood, Laundry soap, Nails), Unit, Pair and Packet.

## 4. Coverage that affects use (whole file, unless marked in scope)

- **Markets and districts [VERIFIED]:** 43 markets in 37 `admin1` districts. Districts with more than one market: Kaabong (Kaabong, Karenga), Nakapiripirit (Nabilatuk, Namalu), Arua (Arua, Imvepi, Rhino Camp), Hoima (Hoima, Kyangwali), Isingiro (Nakivale, Oruchinga).
- **Price type [VERIFIED]:** The four markets with Wholesale records also have Retail records. For 856 (date, market, commodity) combinations both exist in the same month.
- **Series [VERIFIED]:** 646 series on (market, commodity, pricetype). 438 have at least 24 monthly observations. About 31% of months are missing within series spans.
- **Time [VERIFIED]:** Row counts rise from 45 (2006) and 309 (2010) to 2,925 (2021) and about 5,000 per year in 2023 to 2025. 2026 has 1,965 rows. Several markets stop reporting before the end of the file.
- **Refugee settlements [VERIFIED]:** 13 markets, 16,592 rows (52%), all starting 2020-12, with 33 commodities each.
- **In scope (food):** 360 series. 337 have at least 24 observations, 311 at least 36, 242 at least 48, 207 at least 60. 134 series have a record in 2026-07 (the last month), 225 within 6 months, 306 within 12 months, 54 ended more than 12 months earlier.
- **Same-month history (in scope):** 75.9% of observations have an actual value 12 months earlier in the same series, 56.5% have 12 and 24 months earlier, 39.6% have 12, 24 and 36 months earlier.
- The district and market lists in any application must be generated from this file, not from an outside list of Uganda.

## 5. Known data quality issues [VERIFIED]

224 food records are flagged as suspicious (a price more than doubling or halving against the previous month, or more than five times above or below its series median). Each was reviewed with evidence from its own series and from other markets in the same month (notebook 02, section 2; `src/project57/anomalies.py`; full table in `reports/flagged_records_review.csv`). **No record was deleted, replaced or corrected.** No record can be called confirmed because the original WFP reports are not available.

| Verdict | Records | Meaning |
|---|---|---|
| `strongly_suspected_error` | 4 | Extreme, a one-off, and unlike other markets in the same month |
| `possible_error` | 49 | A one-off and large, but other markets cannot confirm or deny it (mostly refugee-settlement leafy vegetables and fresh cassava, 41 of 49) |
| `uncertain` | 23 | Evidence is inconclusive |
| `plausible_movement` | 148 | The price stayed at its new level, or other markets moved the same way |

The four strongly suspected errors: `Maize (white)`, Gulu, 2021-06, 2 UGX/KG (neighbours about 1,160, other markets 600 to 1,319); `Cassava (fresh)`, Palabek, 2022-12, 100 UGX/KG (neighbours about 910); `Milk (fresh)`, Imvepi, 2024-01, 7,700 UGX/L (neighbours about 1,400); `Leafy vegetables`, Palorinya, 2026-05, 26,111 UGX/KG (neighbours about 1,960).

| Other issue | Detail | Status |
|---|---|---|
| Possibly erroneous but unverified | For example `Beans` wholesale, Lira, 2022-02: 143.82 UGX/KG between 1,515.65 and 1,884.46 (about one tenth of its neighbours; no other markets to compare) | `possible_error`. Needs the source |
| Repeated prices | About 21% of consecutive observations in a series have the same price as the previous one | Possible carry-forward or rounding. Not confirmed |
| Similar commodity names | `Maize` (to 2022-05, 5 markets) and `Maize (white)` (from 2011-04, 42 markets) | **[CONFIRMED]** Kept as separate commodities and never merged. Their individual price patterns are preserved. They may be grouped only for evaluation folds, so that one cannot reveal the other |

The effect of these records on model performance was measured, not assumed (notebooks 03 and 04, `docs/ML_EXPERIMENT_RESULTS.md`).

## 6. Farmer-facing inputs versus internal model features

**[CONFIRMED]** They are kept separate. Farmer inputs are the seven selections below. Internal features are engineered by the pipeline and are never entered by the farmer. Details: `docs/PROJECT_REQUIREMENTS.md` section 5 and `docs/TECHNICAL_IMPLEMENTATION_ROADMAP.md` section 4.

| Farmer input | Source column | Also used internally as |
|---|---|---|
| 1 District | `admin1` | Identity feature |
| 2 Market | `market` / `market_id` | Series key, identity feature |
| 3 Category | `category` | Identity feature |
| 4 Commodity | `commodity` / `commodity_id` | Series key, identity feature |
| 5 Unit (automatic) | `unit` | Series definition (not an input the model can mix) |
| 6 Price type | `pricetype` | Series key |
| 7 Date | Not in the dataset. Any calendar date chosen by the farmer with a date picker (historical, current, or up to six months after the current date) | Converted to a target month. Source of calendar features (month, quarter, season) and of the distance from the latest data |

## 7. Fields proposed for later stages (not in the dataset)

These do not exist in the CSV. The pipeline would create them. **[RECOMMENDED]**

| Proposed field | Definition |
|---|---|
| `series_id` | Identifier for (market_id, commodity_id, pricetype). |
| `month` | `date` as a calendar month period. |
| `is_refugee_settlement` | True if the market name contains "(refugee settlement)". |
| `anomaly_flag`, `anomaly_reason`, `anomaly_status` | Stored in a separate anomaly table, not in the raw file. |
| `origin`, `target_month`, `lead_k` | Information limit month, target month, and months between them (evaluated for 1 to 24 months as far as samples allow). |
| `staleness_s`, `last_actual_month` | Months and date of the series' latest actual observation relative to the data cutoff. |
| `is_forecast` | Marks model-generated values so they are never treated as actual observations. |
| `lag_*`, `roll_*`, `chg_*`, `vol_*` | Past-only lag, rolling, change and volatility features. |
| `same_month_prev_year_*`, `seasonal_profile_*` | Same-calendar-month history and seasonal profile, computed from data at or before the origin. |
| `reliability_label` | Validated, Low reliability, Not validated at this distance, Not offered (see requirements section 7.2). |

Features that use `usdprice`, or `price / usdprice`, are not permitted.

## 8. Not in the dataset

The file has no weather, rainfall, fuel, exchange rate series, harvest calendar, production volumes, transport costs, inflation index, supply or demand indicators, or market-level metadata beyond the columns above. **[CONFIRMED]** No external dataset is required, and none is assumed to exist. The model is built from the WFP dataset alone. Such data could only be considered later as an optional extension, with a verified source and licence. Nothing may be assumed or invented.
