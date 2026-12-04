# Mandi Price Intelligence — Plan

Daily cotton / soybean / tur prices for mandis around Wardha (Vidarbha): collect → store → clean → forecast 1–2 weeks ahead → dashboard → Telegram "sell or hold" alert → run daily.

## Decisions (and why)

| Date | Decision | Why |
|---|---|---|
| 2026-12-04 | Main source: data.gov.in **"Variety-wise Daily Market Prices Data of Commodity"** (resource `35985678-0d79-46b4-9ed6-6f13308a1d24`) | Official API, has an `Arrival_Date` filter, so it serves both history (backfill) and daily updates. Updated daily (last update seen 03/12/2026). |
| 2026-12-04 | Not using "Current Daily Price…" (`9ef84268-…`) as the main source | Holds only today's snapshot, so no history. |
| 2026-12-04 | Not scraping the Agmarknet 2.0 portal | Relaunched Nov 2025 with no documented public API; scraping a website is fragile. Use it only to spot-check numbers by hand. |
| 2026-12-04 | Python 3.12 in `.venv` | Prophet/LightGBM wheels often lag on the newest Python (3.14). |
| 2026-12-04 | Project lives at `C:\dev\mandi-price-intelligence` | A long folder path broke pip on Windows (260-char limit, see BUILD_LOG). Short paths avoid it. |
| 2026-12-04 | Fetch the whole of Wardha district first, not just our 3 crops | Learn which mandis and commodity spellings actually exist before filtering. |

## Source facts (from the API docs page)

- Filters: `filters[State]`, `filters[District]`, `filters[Commodity]`, `filters[Arrival_Date]`; paging with `offset` + `limit`; `format=json|csv|xml`.
- Key: personal key from data.gov.in → My Account. The public sample key returns at most 10 records.
- No official rate limit published: page politely (1 s between calls) and measure.
- Prices are ₹ per quintal (100 kg). Mandis don't report on Sundays and holidays.
- Commodity names are messy already: `Arhar (Tur/Red Gram)(Whole)` and `Arhar(Tur/Red Gram)(Whole)` both exist; soybean is `Soyabean`.
- Licence: Government Open Data License – India.

## Open questions

- How far back does the API's history go for Wardha? (The dataset was published 02/06/2024; older history may or may not be included.)
- Which Wardha-district mandis report cotton / soybean / tur, and how regularly?
- Do we need a CEDA (Ashoka) bulk backfill for 2000+ history? Conditions: non-commercial use only, credit to CEDA required. Decide at the storage step.
- Storage: SQLite vs DuckDB. Decide at the storage step.

## Done

- [x] Researched data sources and API limits
- [x] Project folder, Python 3.12 venv, git repo, `.gitignore`, `.env.example`
- [x] `src/fetch_one_day.py`: fetches one day for Wardha district and saves the raw JSON

## Next

1. Tejas: get a data.gov.in API key, put it in `.env`, set git name/email.
2. Run `fetch_one_day.py` for a recent weekday and look at the data together (columns, mandis, commodity names, units).
3. Find out how far back history goes (query older dates).
4. Choose storage (SQLite vs DuckDB) and design the table.
