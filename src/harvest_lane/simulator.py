"""Synthetic data simulator for Harvest Lane Markets (fictional regional grocery chain).

Simulates store x SKU daily demand, sales, inventory and replenishment so that the raw
feeds contain the real mechanics behind grocery stockouts:
  * demand seasonality (day of week, holidays, summer for beverages/frozen)
  * promotion lift that the store reorder policy does NOT plan for
  * a naive "average of the last 14 days" reorder policy, which under-forecasts after a
    stockout because POS only sees sales, not true demand (censored demand)
  * supplier lead-time variability, late deliveries and short shipments
  * spoilage on perishable categories
Everything is synthetic. No customer data is used.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

CATEGORIES = {
    # name: (share of SKUs, base units/day, price range, margin range, shelf life days, perishable)
    "Fresh Produce": (0.16, 9.0, (0.8, 4.5), (0.30, 0.45), 6, True),
    "Dairy":         (0.12, 7.0, (1.5, 6.0), (0.22, 0.32), 14, True),
    "Bakery":        (0.08, 5.0, (2.0, 6.5), (0.35, 0.50), 4, True),
    "Meat & Seafood": (0.08, 3.5, (4.0, 18.0), (0.20, 0.30), 5, True),
    "Frozen":        (0.10, 3.0, (2.5, 9.0), (0.25, 0.35), 180, False),
    "Beverages":     (0.14, 6.0, (1.0, 8.0), (0.25, 0.40), 270, False),
    "Dry Grocery":   (0.22, 4.0, (1.0, 7.0), (0.25, 0.38), 365, False),
    "Household":     (0.10, 1.8, (2.0, 14.0), (0.30, 0.45), 730, False),
}
REGIONS = ["North", "South", "East", "West"]
HOLIDAYS = {  # date -> demand multiplier window centred on the day
    "2024-12-24": 1.6, "2024-12-31": 1.35, "2025-02-09": 1.3, "2025-05-26": 1.25, "2025-07-04": 1.4,
    "2025-09-01": 1.2, "2025-11-27": 1.8, "2025-12-24": 1.6, "2025-12-31": 1.35, "2026-02-08": 1.3,
    "2026-05-25": 1.25, "2026-07-04": 1.4, "2026-09-07": 1.2, "2026-11-26": 1.8, "2026-12-24": 1.6,
}


def build_master(n_stores=40, n_skus=300, n_suppliers=12, seed=7):
    rng = np.random.default_rng(seed)
    stores = pd.DataFrame({
        "store_id": [f"S{i:03d}" for i in range(1, n_stores + 1)],
        "region": rng.choice(REGIONS, n_stores),
        "format": rng.choice(["Urban", "Suburban", "Neighborhood"], n_stores, p=[0.3, 0.5, 0.2]),
    })
    stores["size_factor"] = np.round(stores["format"].map({"Urban": 1.25, "Suburban": 1.0, "Neighborhood": 0.7})
                                     * rng.lognormal(0, 0.15, n_stores), 3)
    stores["store_name"] = [f"Harvest Lane #{i} ({r})" for i, r in zip(range(1, n_stores + 1), stores["region"])]
    stores["order_day_offset"] = rng.integers(0, 3, n_stores)

    suppliers = pd.DataFrame({
        "supplier_id": [f"V{i:02d}" for i in range(1, n_suppliers + 1)],
        "supplier_name": [f"Supplier {chr(64 + i)} Distribution" for i in range(1, n_suppliers + 1)],
        "lead_time_days": rng.integers(2, 6, n_suppliers),
        "on_time_rate": np.round(rng.uniform(0.72, 0.97, n_suppliers), 3),
        "fill_rate": np.round(rng.uniform(0.90, 0.99, n_suppliers), 3),
        "review_period_days": rng.choice([2, 3, 4], n_suppliers),
    })

    cats = list(CATEGORIES)
    shares = np.array([CATEGORIES[c][0] for c in cats])
    sku_cat = rng.choice(cats, n_skus, p=shares / shares.sum())
    rows = []
    for i, c in enumerate(sku_cat, start=1):
        _, base, (p0, p1), (m0, m1), shelf, perish = CATEGORIES[c]
        price = round(float(rng.uniform(p0, p1)), 2)
        margin = float(rng.uniform(m0, m1))
        rows.append({
            "sku": f"P{i:04d}", "product_name": f"{c} item {i:04d}", "category": c,
            "unit_price": price, "unit_cost": round(price * (1 - margin), 2),
            "shelf_life_days": shelf, "is_perishable": perish,
            "case_pack": int(rng.choice([6, 12, 24]) if not perish else rng.choice([4, 6, 12])),
            "base_velocity": round(float(base * rng.lognormal(0, 0.55)), 3),
            "supplier_id": suppliers["supplier_id"].iloc[int(rng.integers(0, n_suppliers))],
        })
    products = pd.DataFrame(rows)
    return stores, products, suppliers


def build_promotions(products, start, end, future_days=14, seed=11):
    """~6 one-week promotions per SKU per year, by region; includes promos planned after `end`."""
    rng = np.random.default_rng(seed)
    days = pd.date_range(start, pd.Timestamp(end) + pd.Timedelta(days=future_days))
    rows, pid = [], 1
    for sku in products["sku"]:
        n = rng.poisson(len(days) / 365 * 6)
        for _ in range(n):
            s = days[int(rng.integers(0, len(days) - 7))]
            regions = REGIONS if rng.random() < 0.4 else list(rng.choice(REGIONS, int(rng.integers(1, 3)), replace=False))
            disc = round(float(rng.choice([0.10, 0.15, 0.20, 0.25, 0.30, 0.35])), 2)
            for r in regions:
                rows.append({"promo_id": f"PR{pid:06d}", "sku": sku, "region": r,
                             "start_date": s.date(), "end_date": (s + pd.Timedelta(days=6)).date(),
                             "discount_pct": disc, "promo_type": rng.choice(["Circular", "TPR", "BOGO-lite"])})
            pid += 1
    return pd.DataFrame(rows)


def simulate(stores, products, suppliers, promos, start="2024-12-01", end="2026-11-30", seed=42):
    rng = np.random.default_rng(seed)
    dates = pd.date_range(start, end)
    T = len(dates)
    S, P = len(stores), len(products)
    N = S * P
    st = np.repeat(np.arange(S), P)
    pr = np.tile(np.arange(P), S)

    sup = suppliers.set_index("supplier_id")
    p_sup = products["supplier_id"].values
    lead_mean = sup.loc[p_sup, "lead_time_days"].values[pr]
    on_time = sup.loc[p_sup, "on_time_rate"].values[pr]
    fill = sup.loc[p_sup, "fill_rate"].values[pr]
    review = sup.loc[p_sup, "review_period_days"].values[pr]
    offset = stores["order_day_offset"].values[st]
    case = products["case_pack"].values[pr]
    perish = products["is_perishable"].values[pr]
    shelf = products["shelf_life_days"].values[pr]
    cat = products["category"].values[pr]
    region = stores["region"].values[st]

    base = (products["base_velocity"].values[pr] * stores["size_factor"].values[st]
            * rng.lognormal(0, 0.25, N))

    # promotion lift matrix: T x N (dense is fine at this size)
    promo_disc = np.zeros((T, N), dtype=np.float32)
    sku_index = {s: i for i, s in enumerate(products["sku"])}
    reg_stores = {r: np.where(stores["region"].values == r)[0] for r in REGIONS}
    for row in promos.itertuples():
        a = (pd.Timestamp(row.start_date) - dates[0]).days
        b = (pd.Timestamp(row.end_date) - dates[0]).days
        if b < 0 or a >= T:
            continue
        a, b = max(a, 0), min(b, T - 1)
        cols = reg_stores[row.region] * P + sku_index[row.sku]
        promo_disc[a:b + 1, cols] = np.maximum(promo_disc[a:b + 1, cols], row.discount_pct)

    dow_mult = np.array([0.92, 0.88, 0.90, 0.97, 1.08, 1.22, 1.13])  # Mon..Sun
    hol = np.ones(T)
    for d, m in HOLIDAYS.items():
        k = (pd.Timestamp(d) - dates[0]).days
        for off, w in [(-2, 0.55), (-1, 0.85), (0, 1.0), (1, 0.3)]:
            if 0 <= k + off < T:
                hol[k + off] = max(hol[k + off], 1 + (m - 1) * w)
    doy = dates.dayofyear.values
    summer = 1 + 0.25 * np.clip(np.sin((doy - 100) / 365 * 2 * np.pi), 0, None)
    summer_cats = np.isin(cat, ["Beverages", "Frozen"])

    on_hand = np.round(base * 8).astype(np.int64)
    arrivals = np.zeros((T + 30, N), dtype=np.int64)
    on_order = np.zeros(N, dtype=np.int64)
    hist = np.zeros((14, N))  # rolling observed sales (what the store sees)
    out_sales, out_lost, out_inv, out_demand = (np.zeros((T, N), dtype=np.int32) for _ in range(4))
    out_shrink = np.zeros((T, N), dtype=np.int32)
    deliveries = []
    shrink_rate = np.where(perish, 0.30 / shelf, 0.0003)

    for t in range(T):
        lift = 1 + promo_disc[t] * rng.uniform(2.2, 3.4, N)
        seas = dow_mult[dates[t].dayofweek] * hol[t] * np.where(summer_cats, summer[t], 1.0)
        demand = rng.poisson(base * seas * lift * rng.lognormal(0, 0.12, N))
        arrived = arrivals[t]
        on_hand += arrived
        on_order -= arrived
        sales = np.minimum(demand, on_hand)
        on_hand -= sales
        shrink = rng.binomial(on_hand, shrink_rate)
        on_hand -= shrink
        out_sales[t], out_lost[t], out_inv[t], out_demand[t], out_shrink[t] = sales, demand - sales, on_hand, demand, shrink
        hist[t % 14] = sales

        # store reorder policy (the status quo the build improves on)
        order_now = ((t + offset) % review) == 0
        if order_now.any():
            fc = hist.mean(axis=0) if t >= 13 else base
            target = fc * (lead_mean + review) * 1.05 + fc * 1.6   # cycle stock + ~1.6 days safety stock
            need = target - on_hand - on_order
            qty = np.where(order_now & (need > 0), np.ceil(np.maximum(need, 0) / case) * case, 0).astype(np.int64)
            idx = np.nonzero(qty)[0]
            if len(idx):
                lt = lead_mean[idx].copy()
                late = rng.random(len(idx)) > on_time[idx]
                lt = np.maximum(1, lt + late * rng.integers(1, 5, len(idx)))
                short = rng.random(len(idx)) > fill[idx]
                rec = np.where(short, np.floor(qty[idx] * rng.uniform(0.4, 0.85, len(idx))), qty[idx]).astype(np.int64)
                arr_t = t + lt
                ok = arr_t < T + 30
                np.add.at(arrivals, (arr_t[ok], idx[ok]), rec[ok])
                on_order[idx] += qty[idx]
                # short-shipped units are never coming: remove from on_order when the truck arrives
                np.add.at(arrivals, (arr_t[ok], idx[ok]), 0)
                on_order[idx] -= (qty[idx] - rec)
                deliveries.append(pd.DataFrame({
                    "series": idx, "order_date": dates[t], "expected_date": dates[t] + pd.to_timedelta(lead_mean[idx], "D"),
                    "delivered_date": [dates[t] + pd.Timedelta(days=int(x)) for x in lt],
                    "qty_ordered": qty[idx], "qty_received": rec}))

    meta = dict(dates=dates, st=st, pr=pr)
    return meta, out_demand, out_sales, out_lost, out_inv, out_shrink, promo_disc, pd.concat(deliveries, ignore_index=True)


if __name__ == "__main__":
    import time
    t0 = time.time()
    stores, products, suppliers = build_master()
    promos = build_promotions(products, "2024-12-01", "2026-11-30")
    meta, dem, sal, lost, inv, shr, pdisc, dlv = simulate(stores, products, suppliers, promos)
    so = (inv == 0)
    print(f"series={inv.shape[1]:,} days={inv.shape[0]} secs={time.time()-t0:.0f}")
    print(f"stockout store-sku-days: {so.mean():.1%} | lost units share of demand: {lost.sum()/dem.sum():.1%}")
    promo_mask = pdisc[: inv.shape[0]] > 0
    print(f"stockout rate on promo days: {so[promo_mask].mean():.1%} vs non-promo {so[~promo_mask].mean():.1%}")
    price = products['unit_price'].values[meta['pr']]
    rev = (sal * price).sum(); lost_rev = (lost * price).sum()
    print(f"revenue ${rev/1e6:.1f}M | lost sales ${lost_rev/1e6:.1f}M ({lost_rev/(rev+lost_rev):.1%})")
    cats = products['category'].values[meta['pr']]
    for c in sorted(set(cats)):
        m = cats == c
        print(f"  {c:15s} stockout {so[:, m].mean():.1%}  lost {lost[:, m].sum()/dem[:, m].sum():.1%}")
    print(f"deliveries {len(dlv):,}  late share {(dlv.delivered_date > dlv.expected_date).mean():.1%}  short share {(dlv.qty_received < dlv.qty_ordered).mean():.1%}")
