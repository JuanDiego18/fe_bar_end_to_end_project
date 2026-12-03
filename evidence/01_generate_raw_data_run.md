# Run evidence: e6de6fee-4665-473b-a545-14e8447ec444
- Job run: https://adb-7405607318188866.6.azuredatabricks.net/?o=7405607318188866#job/753159572203804/run/243941489527860
- Result: SUCCESS · started 1796253085063 (epoch ms) · duration 422 s
- Exported from the actual job run (code and outputs as text).

# 01 · Generate raw source feeds (synthetic)
**Harvest Lane Markets** is a fictional regional grocery chain (40 stores, top 300 SKUs).
This notebook simulates two years of store operations and lands them in the raw volume the
way the chain's source systems would export them:

| Feed | Source system (simulated) | Format | Landing path |
|---|---|---|---|
| POS sales | Store POS, daily extract | CSV per day | `raw/pos_sales/` |
| Inventory snapshots | Store inventory system, end of day | JSON per day | `raw/inventory/` |
| Deliveries | Supplier ASN / receiving | CSV per day | `raw/deliveries/` |
| Promotions | Merchandising calendar (incl. planned) | CSV | `raw/promotions/` |
| Stores, products, suppliers | Master data | CSV | `raw/master/` |

Realistic data issues are injected on purpose (duplicates, missing snapshots, negative counts,
in-transit deliveries) so the Lakeflow pipeline has real quality rules to enforce.
`raw/_simulation_truth/` keeps the true (unobservable) demand, used **only** to validate the
lost-sales estimate. All data is synthetic.

## Cell 2
```python
dbutils.widgets.text("catalog", "juandiego_dev")
dbutils.widgets.text("schema", "harvest_lane")
dbutils.widgets.text("start_date", "2024-12-01")
dbutils.widgets.text("end_date", "2026-11-30")
CATALOG, SCHEMA = dbutils.widgets.get("catalog"), dbutils.widgets.get("schema")
START, END = dbutils.widgets.get("start_date"), dbutils.widgets.get("end_date")
RAW = f"/Volumes/{CATALOG}/{SCHEMA}/raw"
print(RAW, START, END)
```
Output:
```
/Volumes/juandiego_dev/harvest_lane/raw 2024-12-01 2026-11-30
```

## Cell 3
```python
import os, time, shutil
import numpy as np, pandas as pd
from harvest_lane.simulator import build_master, build_promotions, simulate

t0 = time.time()
stores, products, suppliers = build_master()
promos = build_promotions(products, START, END)
meta, demand, sales, lost, inv, shrink, promo_disc, dlv = simulate(stores, products, suppliers, promos, START, END)
dates, st, pr = meta["dates"], meta["st"], meta["pr"]
print(f"simulated {inv.shape[1]:,} store-SKU series x {inv.shape[0]} days in {time.time()-t0:.0f}s")
```
Output:
```
simulated 12,000 store-SKU series x 730 days in 19s
```

## Cell 4
```python
# clean landing zone so the generator is re-runnable
for sub in ["master", "promotions", "pos_sales", "inventory", "deliveries", "_simulation_truth"]:
    shutil.rmtree(f"{RAW}/{sub}", ignore_errors=True)
    os.makedirs(f"{RAW}/{sub}", exist_ok=True)

stores.drop(columns=["order_day_offset"]).to_csv(f"{RAW}/master/stores.csv", index=False)
products.drop(columns=["base_velocity"]).to_csv(f"{RAW}/master/products.csv", index=False)
suppliers.to_csv(f"{RAW}/master/suppliers.csv", index=False)
promos.to_csv(f"{RAW}/promotions/promotions.csv", index=False)
print(len(stores), "stores |", len(products), "products |", len(suppliers), "suppliers |", len(promos), "promotion rows")
```
Output:
```
40 stores | 300 products | 12 suppliers | 9325 promotion rows
```

## Cell 5
```python
rng = np.random.default_rng(2026)
store_ids = stores["store_id"].values[st]
skus = products["sku"].values[pr]
price = products["unit_price"].values[pr]
outage_store = stores["store_id"].iloc[7]
outage_days = set(rng.choice(len(dates), 3, replace=False))  # inventory system outage at one store

stats = {"pos_rows": 0, "pos_dupes": 0, "inv_rows": 0, "inv_negative": 0, "inv_missing": 0}
for t, d in enumerate(dates):
    ds = d.strftime("%Y-%m-%d")
    # POS: only SKUs that sold appear in the extract (zero-sale days are absent rows)
    m = sales[t] > 0
    pos = pd.DataFrame({"business_date": ds, "store_id": store_ids[m], "sku": skus[m],
                        "units_sold": sales[t][m],
                        "net_sales": np.round(sales[t][m] * price[m] * (1 - promo_disc[t][m]), 2)})
    if rng.random() < 0.15:  # occasional re-sent rows
        dup = pos.sample(frac=0.01, random_state=t)
        pos = pd.concat([pos, dup]); stats["pos_dupes"] += len(dup)
    os.makedirs(f"{RAW}/pos_sales/{ds}", exist_ok=True)
    pos.to_csv(f"{RAW}/pos_sales/{ds}/pos_{d:%Y%m%d}.csv", index=False)
    stats["pos_rows"] += len(pos)

    # inventory snapshot (end of day on-hand units)
    oh = inv[t].astype(np.int64).copy()
    keep = ~((store_ids == outage_store) & (t in outage_days))
    bad = rng.random(len(oh)) < 0.0008
    oh[bad] = -rng.integers(1, 20, bad.sum())
    snap = pd.DataFrame({"snapshot_date": ds, "store_id": store_ids[keep], "sku": skus[keep], "on_hand_units": oh[keep]})
    os.makedirs(f"{RAW}/inventory/{ds}", exist_ok=True)
    snap.to_json(f"{RAW}/inventory/{ds}/inventory_{d:%Y%m%d}.json", orient="records", lines=True)
    stats["inv_rows"] += len(snap); stats["inv_negative"] += int(bad[keep].sum()); stats["inv_missing"] += int((~keep).sum())
print(stats, f"{time.time()-t0:.0f}s")
```
Output:
```
{'pos_rows': 8056220, 'pos_dupes': 12795, 'inv_rows': 8759100, 'inv_negative': 6963, 'inv_missing': 900} 280s
```

## Cell 6
```python
# deliveries: one file per order date; in-transit orders have no received date / qty yet
dl = dlv.copy()
dl["store_id"] = store_ids[dl["series"]]
dl["sku"] = skus[dl["series"]]
dl["supplier_id"] = products["supplier_id"].values[pr[dl["series"]]]
dl["po_id"] = [f"PO{i:08d}" for i in range(1, len(dl) + 1)]
end_ts = pd.Timestamp(END)
in_transit = dl["delivered_date"] > end_ts
dl.loc[in_transit, ["qty_received"]] = np.nan
dl["delivered_date"] = dl["delivered_date"].where(~in_transit)
for col in ["order_date", "expected_date", "delivered_date"]:
    dl[col] = dl[col].dt.strftime("%Y-%m-%d")
dl = dl[["po_id", "store_id", "sku", "supplier_id", "order_date", "expected_date", "delivered_date", "qty_ordered", "qty_received"]]
for od, g in dl.groupby("order_date"):
    os.makedirs(f"{RAW}/deliveries/{od}", exist_ok=True)
    g.to_csv(f"{RAW}/deliveries/{od}/deliveries_{od.replace('-', '')}.csv", index=False)
print(f"{len(dl):,} purchase orders | in transit at {END}: {int(in_transit.sum()):,} | {time.time()-t0:.0f}s")
```
Output:
```
2,197,387 purchase orders | in transit at 2026-11-30: 10,180 | 403s
```

## Cell 7
```python
# simulation truth (NOT a source system): true demand incl. demand lost to stockouts.
truth = pd.DataFrame({"date": np.repeat(dates.strftime("%Y-%m-%d").values, len(st)),
                      "store_id": np.tile(store_ids, len(dates)), "sku": np.tile(skus, len(dates)),
                      "true_demand": demand.ravel(), "lost_units": lost.ravel(), "shrink_units": shrink.ravel()})
truth.to_parquet(f"{RAW}/_simulation_truth/true_demand.parquet", index=False)

so = inv == 0
promo_mask = promo_disc[: len(dates)] > 0
rev, lost_rev = float((sales * price).sum()), float((lost * price).sum())
summary = {
    "store_sku_series": int(inv.shape[1]), "days": int(inv.shape[0]),
    "stockout_rate": round(float(so.mean()), 4),
    "stockout_rate_promo_days": round(float(so[promo_mask].mean()), 4),
    "stockout_rate_non_promo_days": round(float(so[~promo_mask].mean()), 4),
    "revenue_usd": round(rev), "lost_sales_usd_true": round(lost_rev),
    "lost_sales_share": round(lost_rev / (rev + lost_rev), 4),
    "late_delivery_share": round(float((dlv.delivered_date > dlv.expected_date).mean()), 4),
    "short_shipment_share": round(float((dlv.qty_received < dlv.qty_ordered).mean()), 4),
    "runtime_s": round(time.time() - t0),
}
print(summary)
dbutils.notebook.exit(str(summary))
```
Output:
```
{'store_sku_series': 12000, 'days': 730, 'stockout_rate': 0.0502, 'stockout_rate_promo_days': 0.1615, 'stockout_rate_non_promo_days': 0.0416, 'revenue_usd': 238870675, 'lost_sales_usd_true': 9562612, 'lost_sales_share': 0.0385, 'late_delivery_share': 0.1421, 'short_shipment_share': 0.0477, 'runtime_s': 406}
```
