# Business Performance Dashboard

**Problem:** managers can't see *why* revenue is dropping or *which products and regions* drive it.
**This project:** a small but complete analytics pipeline (raw CSV → clean → star-schema warehouse → KPIs → dashboard → written "so what").

## Quick start
```bash
pip install -r requirements.txt
python -m bpd.pipeline --generate --full-refresh   # build data + warehouse (about 4 seconds)
PYTHONPATH=. streamlit run app/dashboard.py        # open the dashboard
pytest -q                                          # 4 tests
```
(`make pipeline`, `make dashboard`, `make test` do the same.)

## Folder structure
```
business-performance-dashboard/
├── README.md                 <- you are here
├── requirements.txt          <- libraries to install
├── Makefile                  <- shortcuts: make pipeline / dashboard / test
├── bpd/                      <- the Python package (all logic)
│   ├── config.py             <- every path, constant, and user permission
│   ├── generate_data.py      <- step 0: makes messy raw CSVs (with a hidden story)
│   ├── clean.py              <- step 1: pandas cleaning + quality report
│   ├── warehouse.py          <- step 2: star schema, incremental load, aggregates
│   ├── security.py           <- row-level security via per-user temp views
│   ├── kpis.py               <- step 3: runs KPI SQL, period maths
│   ├── insights.py           <- step 5: writes the "so what" summary
│   ├── pipeline.py           <- orchestrates steps 1-3 + insights
│   └── refresh.py            <- scheduler (once / every N minutes)
├── sql/
│   ├── 01_schema.sql         <- tables (fact, dimensions, aggregate, ETL logs)
│   ├── 02_agg_monthly.sql    <- builds the pre-aggregated table
│   └── queries/              <- KPI queries the dashboard calls by name
├── app/dashboard.py          <- step 4: Streamlit dashboard (5 tabs)
├── tests/                    <- pytest: cleaning, incremental load, bridge maths, security
├── data/raw | data/processed <- messy inputs | cleaned outputs + quality_report.json
├── warehouse/bpd.sqlite      <- the database (created by the pipeline)
├── insights/SO_WHAT.md       <- auto-written summary (company-wide)
├── docs/                     <- full explanations, flowcharts, review log, scaling notes
└── .github/workflows/refresh.yml  <- nightly scheduled refresh example
```

## The hidden story (what the dashboard should reveal)
Overall revenue looks healthy (about +4 % vs last year), but **East / Electronics fell ~70 %** from July 2026 (lost volume *and* heavy discounting) and **Central / Fashion fell ~30 %**. A top-level number hides this; the region × category drill-down exposes it.

## Read next
1. `docs/01_WHY_AND_HOW.md` - why each choice was made
2. `docs/02_FLOWCHARTS.md` - diagrams
3. `docs/03_DEEP_DIVE.md` - every module, import and function explained for beginners
4. `docs/04_QUESTIONS_AND_KPIS.md`, `docs/05_REVIEW_AND_ITERATION.md`, `docs/06_SCALING.md`

> Data is synthetic. To use real data, replace the four files in `data/raw/` (same columns) and skip `--generate`.
