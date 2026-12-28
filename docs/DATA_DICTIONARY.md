# Data dictionary

Describes `data/raw/wfp_food_prices_uga.csv`, the only dataset of the project (WFP food prices for Uganda). The file is read only and never modified. Its SHA-256 is `d61552b3e9f5c65435386733a1fdd0c2061923842547e0b2d98f377f60b7bc10` and a test checks it.

## File summary

| Item | Value |
|---|---|
| Rows | 31,940 (24,169 food, 7,771 non-food) |
| Columns | 16 |
| Period | 2006-01-15 to 2026-07-15 (247 months) |
| Markets / districts | 43 markets in 37 `admin1` districts |
| Commodities | 38 in the file; 16 are food and are used |
| Missing values | none |
| Price flag | always `actual` |
| Currency | always UGX |

## Columns

| Column | Type | Distinct | Meaning | Use in this project |
|---|---|---|---|---|
| `date` | date | 247 | Observation month, always the 15th | Monthly time index. The data has one price per month, so estimates are monthly |
| `admin1` | text | 37 | District (for example Kampala, Lira, Arua) | District filter in the dashboard |
| `admin2` | text | 40 | Level below the district | Not used |
| `market` | text | 43 | Market name. Names ending in "(refugee settlement)" are refugee settlements | Feature and dashboard filter |
| `market_id` | integer | 43 | One-to-one with `market` | Series identifier |
| `latitude`, `longitude` | decimal | 41 each | Market location | Features |
| `category` | text | 8 | Commodity category. `non-food` is excluded | Dashboard filter. Food filter |
| `commodity` | text | 38 | Commodity name | Feature |
| `commodity_id` | integer | 38 | One-to-one with `commodity` | Series identifier |
| `unit` | text | 5 | Unit of the price: KG or L for the food commodities | Shown in the dashboard. Units are never mixed |
| `priceflag` | text | 1 | Always `actual` | Not used |
| `pricetype` | text | 2 | `Retail` or `Wholesale` | Feature. Series identifier |
| `currency` | text | 1 | Always UGX | Not used |
| `price` | decimal | 5,923 | Price in UGX per `unit` | **Target** and basis of every feature |
| `usdprice` | decimal | 802 | The price converted to US dollars | **Not used** (derived from the UGX price) |

Columns added in code (never written to the CSV): `month` (calendar month), `month_number`, `is_refugee_settlement` (market name contains "(refugee settlement)"), and the flags `jump_flag`, `level_flag`, `suspicious`.

## Food commodities (16)

All are priced per KG except Milk (fresh) and Oil (vegetable), which are per litre. Each commodity is separate: **Maize** and **Maize (white)** are different commodities and are never merged.

| Category | Commodity (food records) |
|---|---|
| cereals and tubers | Cassava (fresh) 804, Cassava flour 2,185, Maize 729, Maize (white) 2,892, Maize flour 2,999, Millet 1,689, Millet flour 746, Rice 195, Sorghum 2,743 |
| meat, fish and eggs | Fish (dry) 802 |
| milk and dairy | Milk (fresh) 774 |
| miscellaneous food | Salt 803 |
| oil and fats | Oil (vegetable) 2,451 |
| pulses and nuts | Beans 3,158 |
| vegetables and fruits | Leafy vegetables 809, Plantains 390 |

Non-food commodities (22, for example Charcoal, Firewood, Hoe, Pen) are excluded.

## Series

A **series** is one commodity in one market for one price type. Retail (22,721 food records) and Wholesale (1,448) are separate series. Not every market sells every commodity and records are not present for every month. Missing months stay missing; nothing is interpolated.

## Quality findings

- All checks in `project57.data.check_data` pass: no missing values, one record per month and series, all prices positive, one unit and one category per commodity, market and commodity names match their ids one to one.
- Prices are nominal UGX. Long-run inflation is visible in the series.
- 224 food records are flagged for review (a price more than double or half the previous month, or more than 5 times above or below the series median). They are kept. The review and its verdicts are in notebook 02 and `data/processed/flagged_records_review.csv`.
- The most extreme record is Gulu, Maize (white), June 2021, at UGX 2 per KG, while neighbouring months and the other markets are far higher. It is flagged, kept in the data, and its effect on the models is measured in notebooks 03 and 04.
