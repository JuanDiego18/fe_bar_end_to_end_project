# Run evidence: 1b7ac9fd-d7b7-4a6e-9d22-176a2d536fa8
- Job run: https://adb-7405607318188866.6.azuredatabricks.net/?o=7405607318188866#job/753522837212395/run/597988876109134
- Result: SUCCESS · started 1796256775775 (epoch ms) · duration 174 s
- Exported from the actual job run (code and outputs as text).

# 03 · Train the 7-day stockout-risk model
**Question the model answers:** *Will this store × SKU run out of stock in the next 7 days?*

* **Data:** `gold_stockout_features` (built by the Lakeflow pipeline), one row per store × SKU × day.
* **Split:** by time, not at random. Train on Feb 2025 → Aug 2026, test on Sep → Nov 2026
  (a random split would let the model peek at the future).
* **Model:** gradient-boosted trees (scikit-learn `HistGradientBoostingClassifier`): strong on
  tabular data, handles missing inventory snapshots natively, no extra libraries to serve.
* **Business evaluation:** the replenishment team can act on a limited number of alerts per day.
  We compare how many upcoming stockouts and lost-sales dollars the model's top alerts catch versus
  today's rule of thumb (*act when days of supply is lowest*).
* **Output:** model logged with MLflow and registered in Unity Catalog with the `champion` alias.

## Cell 2
```python
dbutils.widgets.text("catalog", "juandiego_dev")
dbutils.widgets.text("schema", "harvest_lane")
CATALOG, SCHEMA = dbutils.widgets.get("catalog"), dbutils.widgets.get("schema")
FQ = f"{CATALOG}.{SCHEMA}"
MODEL_NAME = f"{FQ}.stockout_risk_model"

import mlflow, numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score, average_precision_score
mlflow.set_registry_uri("databricks-uc")
user = spark.sql("SELECT current_user()").first()[0]
mlflow.set_experiment(f"/Users/{user}/harvest_lane_stockout_risk")

NUMERIC = ["on_hand_units", "avg_units_7d", "avg_units_28d", "days_of_supply", "sales_trend_7v28",
           "stockout_days_28d", "is_stockout_today", "is_promo_today", "promo_discount_today",
           "promo_next_7d_discount", "days_to_next_promo", "open_po_units_due_7d", "coverage_ratio_7d",
           "supplier_on_time_rate_90d", "supplier_fill_rate_90d", "contracted_lead_time_days",
           "shelf_life_days", "case_pack", "unit_price", "size_factor", "day_of_week"]
CATEGORICAL = ["category", "store_format", "region"]
FEATURES = NUMERIC + CATEGORICAL
```

## Cell 3
```python
# Sample 25% of store-SKU-days to keep training fast; the test window is kept in full.
df = spark.sql(f"""
  SELECT f.*, d.expected_daily_units
  FROM {FQ}.gold_stockout_features f
  JOIN {FQ}.gold_store_sku_daily d USING (date, store_id, sku)
  WHERE f.label_stockout_next_7d IS NOT NULL AND f.date >= '2025-02-01'
    AND (f.date >= '2026-09-01' OR rand(7) < 0.25)
""").toPandas()
df["is_perishable"] = df["is_perishable"].astype(int)
for c in CATEGORICAL:
    df[c] = df[c].astype("category")
train, test = df[df.date < pd.Timestamp("2026-09-01").date()], df[df.date >= pd.Timestamp("2026-09-01").date()]
print(f"train rows {len(train):,} (positive rate {train.label_stockout_next_7d.mean():.1%}) | "
      f"test rows {len(test):,} (positive rate {test.label_stockout_next_7d.mean():.1%})")
```
Output:
```
train rows 1,730,854 (positive rate 19.7%) | test rows 1,008,000 (positive rate 19.8%)
```

## Cell 4
```python
class StockoutRiskModel(mlflow.pyfunc.PythonModel):
    """Returns P(stockout in next 7 days). Casts categoricals so the served model accepts plain JSON."""
    def __init__(self, clf, categories):
        self.clf, self.categories = clf, categories
    def _prep(self, X):
        X = X[FEATURES].copy()
        for c in CATEGORICAL:
            X[c] = pd.Categorical(X[c], categories=self.categories[c])
        for c in NUMERIC:
            X[c] = pd.to_numeric(X[c], errors="coerce")
        return X
    def predict(self, context, model_input):
        return pd.DataFrame({"stockout_risk": self.clf.predict_proba(self._prep(model_input))[:, 1]})

params = dict(max_iter=400, learning_rate=0.06, max_leaf_nodes=48, min_samples_leaf=200,
              l2_regularization=1.0, early_stopping=True, validation_fraction=0.1, random_state=7)
# Business-logic guardrails (monotonic constraints): more stock on hand or on order can never RAISE the
# predicted risk, and a deeper upcoming promotion can never LOWER it. Without these the model partly learned
# "open order => trouble" (stores order when stock is low), which made the app's what-if counter-intuitive.
MONOTONIC = {"on_hand_units": -1, "days_of_supply": -1, "open_po_units_due_7d": -1, "coverage_ratio_7d": -1,
             "promo_next_7d_discount": 1}

with mlflow.start_run(run_name="hgb_stockout_7d") as run:
    clf = HistGradientBoostingClassifier(categorical_features="from_dtype", monotonic_cst=MONOTONIC, **params)
    clf.fit(train[FEATURES], train.label_stockout_next_7d)
    p = clf.predict_proba(test[FEATURES])[:, 1]
    y = test.label_stockout_next_7d.values
    auc, ap = roc_auc_score(y, p), average_precision_score(y, p)

    # Business evaluation: each day the team reviews the top-K alerts chain-wide.
    t = test.assign(model_score=p,
                    rule_score=-test.days_of_supply.fillna(0))           # status quo: lowest days of supply first
    # dollars at stake: expected units over the next 7 days x price (only where a stockout actually happened)
    t["dollars_at_stake"] = t.expected_daily_units.fillna(t.avg_units_28d) * 7 * t.unit_price * t.label_stockout_next_7d
    rows = []
    for k in [200, 500, 1000]:
        for name in ["model_score", "rule_score"]:
            top = t.sort_values(["date", name], ascending=[True, False]).groupby("date").head(k)
            rows.append({"alerts_per_day": k, "ranking": "Stockout-risk model" if name == "model_score" else "Rule of thumb (lowest days of supply)",
                         "precision": top.label_stockout_next_7d.mean(),
                         "stockouts_caught_pct": top.label_stockout_next_7d.sum() / t.label_stockout_next_7d.sum(),
                         "dollars_at_stake_caught_pct": top.dollars_at_stake.sum() / t.dollars_at_stake.sum()})
    biz = pd.DataFrame(rows)
    mlflow.log_params({**params, "monotonic_constraints": str(MONOTONIC)})
    mlflow.log_metrics({"test_roc_auc": auc, "test_avg_precision": ap,
                        **{f"capture_at_{r.alerts_per_day}_{'model' if 'model' in r.ranking else 'rule'}": r.stockouts_caught_pct for r in biz.itertuples()}})
    mlflow.log_table(biz, "business_evaluation.json")

    categories = {c: list(train[c].cat.categories) for c in CATEGORICAL}
    example = test[FEATURES].head(5).astype({c: str for c in CATEGORICAL})
    info = mlflow.pyfunc.log_model(
        artifact_path="model", python_model=StockoutRiskModel(clf, categories),
        input_example=example, registered_model_name=MODEL_NAME,
        pip_requirements=[f"scikit-learn=={__import__('sklearn').__version__}", f"pandas=={pd.__version__}", f"numpy=={np.__version__}"])

print(f"test ROC AUC {auc:.3f} | average precision {ap:.3f} (positive rate {y.mean():.3f})")
print(biz.to_string(index=False, float_format=lambda v: f"{v:.1%}"))
```
Output:
```
test ROC AUC 0.840 | average precision 0.609 (positive rate 0.198)
 alerts_per_day                               ranking  precision  stockouts_caught_pct  dollars_at_stake_caught_pct
            200                   Stockout-risk model      91.8%                  7.7%                         9.2%
            200 Rule of thumb (lowest days of supply)      57.1%                  4.8%                         4.9%
            500                   Stockout-risk model      83.1%                 17.5%                        20.3%
            500 Rule of thumb (lowest days of supply)      57.2%                 12.0%                        12.4%
           1000                   Stockout-risk model      73.1%                 30.8%                        34.0%
           1000 Rule of thumb (lowest days of supply)      56.4%                 23.7%                        25.5%
```

## Cell 5
```python
from mlflow import MlflowClient
client = MlflowClient()
version = max(int(v.version) for v in client.search_model_versions(f"name='{MODEL_NAME}'"))
client.set_registered_model_alias(MODEL_NAME, "champion", version)
client.update_registered_model(MODEL_NAME, description="P(stockout in next 7 days) per store x SKU. Trained on gold_stockout_features; time-based split; see business_evaluation.json in the run.")
print(f"registered {MODEL_NAME} v{version} as @champion (run {run.info.run_id})")
dbutils.notebook.exit(f"auc={auc:.4f};ap={ap:.4f};version={version}")
```
Output:
```
auc=0.8399;ap=0.6086;version=2
```
