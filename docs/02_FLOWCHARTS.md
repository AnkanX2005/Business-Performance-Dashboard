# 2. Flowcharts (Mermaid - renders on GitHub, VS Code, mermaid.live)

## A. End-to-end pipeline
```mermaid
flowchart TD
    A[Raw CSVs: orders, products, customers, regions] --> B[clean.py: parse dates and prices, fix regions, drop bad rows, compute revenue/cost/profit]
    B --> C[data/processed CSVs + quality_report.json]
    C --> D[warehouse.py: upsert dimensions]
    D --> E[load_fact_incremental: only new orders, watermark + OR IGNORE]
    E --> F[(SQLite warehouse: fact_sales + dim_date/region/product/customer)]
    F --> G[refresh_aggregates: rebuild affected months in agg_monthly]
    G --> H[security.apply_rls: per-user temp views]
    H --> I[kpis.py runs sql/queries/*.sql]
    I --> J[dashboard.py: 5 tabs]
    I --> K[insights.py: written so-what]
    K --> L[insights/SO_WHAT.md + So-what tab]
    M[refresh.py / cron / GitHub Actions] -. triggers .-> B
```

## B. Star schema
```mermaid
erDiagram
    fact_sales }o--|| dim_date : date_key
    fact_sales }o--|| dim_product : product_key
    fact_sales }o--|| dim_region : region_key
    fact_sales }o--|| dim_customer : customer_key
    dim_customer }o--|| dim_region : region_key
    fact_sales { text order_id PK
      real revenue
      real cost
      real gross_profit
      int quantity }
```

## C. Incremental refresh logic
```mermaid
flowchart TD
    S[New cleaned rows] --> Q{watermark exists?}
    Q -- no --> F1[load all rows, rebuild all months]
    Q -- yes --> F2[keep rows from watermark minus 3 days]
    F2 --> I[INSERT OR IGNORE by order_id]
    F1 --> I
    I --> W[advance watermark]
    W --> R[delete + rebuild agg_monthly for months from cutoff]
```

## D. Row-level security
```mermaid
flowchart LR
    U[User picks identity] --> P[security.apply_rls]
    P -->|allowed regions| V[TEMP VIEWS v_agg_monthly, v_sales_detail]
    V --> Q[All dashboard queries read views only]
    T[(Base tables)] -. never queried directly .-> Q
```

## E. Analysis logic: from question to answer
```mermaid
flowchart LR
    Q1[Is revenue dropping?] --> M[monthly_trend.sql: MoM, YoY]
    Q2[Which region/category?] --> BR[revenue_bridge.sql]
    Q3[Which product?] --> PB[product_bridge.sql]
    Q4[Volume or price?] --> BR
    Q5[Margin / customers?] --> M
    Q5 --> CM[customers_monthly.sql]
    M --> SW[So-what summary]
    BR --> SW
    PB --> SW
```
