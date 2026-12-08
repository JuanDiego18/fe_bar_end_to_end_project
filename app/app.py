"""Harvest Lane Markets - Replenishment Copilot (Databricks App).

Surfaces today's stockout risks to replenishment managers:
  * reads prioritized recommendations from Lakebase (synced from the gold Delta table)
  * explains each risk with the AI rationale and lets the manager run a what-if against the served model
  * writes Approve / Adjust / Reject decisions back to Lakebase (operational write-back)
  * lets anyone ask questions in plain English through the Genie space
"""
import os
import uuid
from datetime import datetime, timezone

import pandas as pd
import psycopg
import streamlit as st
from databricks.sdk import WorkspaceClient

st.set_page_config(page_title="Harvest Lane · Replenishment Copilot", page_icon="🛒", layout="wide")
w = WorkspaceClient()
SCHEMA = os.environ.get("LAKEBASE_SCHEMA", "harvest_lane")
TABLE = os.environ.get("LAKEBASE_TABLE", "replenishment_recommendations_synced")
ENDPOINT = os.environ.get("SERVING_ENDPOINT")
GENIE_SPACE = os.environ.get("GENIE_SPACE_ID")
MODEL_FEATURES = ["on_hand_units", "avg_units_7d", "avg_units_28d", "days_of_supply", "sales_trend_7v28",
                  "stockout_days_28d", "is_stockout_today", "is_promo_today", "promo_discount_today",
                  "promo_next_7d_discount", "days_to_next_promo", "open_po_units_due_7d", "coverage_ratio_7d",
                  "supplier_on_time_rate_90d", "supplier_fill_rate_90d", "contracted_lead_time_days",
                  "shelf_life_days", "case_pack", "unit_price", "size_factor", "day_of_week",
                  "category", "store_format", "region"]


# ---------------------------------------------------------------- Lakebase (Postgres)
def pg():
    """Short-lived connection to Lakebase using the app's OAuth identity (no stored passwords)."""
    return psycopg.connect(host=os.environ["PGHOST"], port=os.environ.get("PGPORT", "5432"),
                           dbname=os.environ["PGDATABASE"], user=os.environ["PGUSER"],
                           password=w.config.oauth_token().access_token, sslmode="require")


def ensure_decisions_table():
    with pg() as c:
        c.execute("CREATE SCHEMA IF NOT EXISTS app")
        c.execute("""CREATE TABLE IF NOT EXISTS app.order_decisions (
            decision_id UUID PRIMARY KEY, recommendation_id TEXT NOT NULL, score_date DATE, store_id TEXT, sku TEXT,
            decision TEXT NOT NULL CHECK (decision IN ('APPROVED','ADJUSTED','REJECTED')),
            recommended_order_units INT, final_order_units INT, ai_action TEXT, stockout_risk DOUBLE PRECISION,
            whatif_risk_after_order DOUBLE PRECISION, note TEXT, decided_by TEXT, decided_at TIMESTAMPTZ NOT NULL)""")


@st.cache_data(ttl=120)
def load_recommendations() -> pd.DataFrame:
    with pg() as c:
        return pd.read_sql(f'SELECT * FROM "{SCHEMA}"."{TABLE}" ORDER BY priority_score DESC', c)


def load_decisions() -> pd.DataFrame:
    with pg() as c:
        return pd.read_sql("SELECT decision_id::text AS decision_id, recommendation_id, score_date, store_id, sku, decision, recommended_order_units, final_order_units, ai_action, stockout_risk, whatif_risk_after_order, note, decided_by, decided_at FROM app.order_decisions ORDER BY decided_at DESC LIMIT 500", c)


def save_decision(rec, decision, final_units, whatif_risk, note):
    user = st.context.headers.get("X-Forwarded-Email", "unknown")
    with pg() as c:
        c.execute("""INSERT INTO app.order_decisions VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                  (str(uuid.uuid4()), rec["recommendation_id"], rec["score_date"], rec["store_id"], rec["sku"], decision,
                   int(rec["recommended_order_units"]), int(final_units), rec["ai_action"], float(rec["stockout_risk"]),
                   whatif_risk, note, user, datetime.now(timezone.utc)))


# ---------------------------------------------------------------- Model serving (what-if)
def risk_with_order(rec, extra_units: int) -> float:
    """Re-score the store x SKU as if `extra_units` were already on order (arriving within the week)."""
    row = {f: (None if pd.isna(rec[f]) else rec[f]) for f in MODEL_FEATURES}
    row["open_po_units_due_7d"] = float(rec["open_po_units_due_7d"] or 0) + extra_units
    weekly = float(rec["avg_units_7d"] or 0) * 7
    row["coverage_ratio_7d"] = ((rec["on_hand_units"] or 0) + row["open_po_units_due_7d"]) / weekly if weekly else None
    for k, v in row.items():
        if hasattr(v, "item"):
            row[k] = v.item()
    resp = w.serving_endpoints.query(name=ENDPOINT, dataframe_records=[row])
    pred = resp.predictions[0]
    return float(pred["stockout_risk"] if isinstance(pred, dict) else pred)


# ---------------------------------------------------------------- Genie
def ask_genie(question: str):
    conv = st.session_state.get("genie_conversation")
    if conv:
        msg = w.genie.create_message_and_wait(GENIE_SPACE, conv, question)
    else:
        msg = w.genie.start_conversation_and_wait(GENIE_SPACE, question)
        st.session_state["genie_conversation"] = msg.conversation_id
    answer, table, sql = None, None, None
    for att in msg.attachments or []:
        if att.text:
            answer = att.text.content
        if att.query:
            sql = att.query.query
            answer = answer or att.query.description
            res = w.genie.get_message_attachment_query_result(GENIE_SPACE, msg.conversation_id, msg.id, att.attachment_id)
            sr = res.statement_response
            cols = [c.name for c in sr.manifest.schema.columns]
            table = pd.DataFrame(sr.result.data_array or [], columns=cols)
    return answer, table, sql


# ---------------------------------------------------------------- UI
st.title("🛒 Harvest Lane · Replenishment Copilot")
st.caption("Prevent stockouts before they hit the shelf: AI-prioritized risks for the next 7 days, explained, "
           "with one-click order decisions.")

try:
    ensure_decisions_table()
    recs = load_recommendations()
except Exception as e:  # surface config problems clearly in the UI
    st.error(f"Could not read recommendations from Lakebase: {e}")
    st.stop()

tab_risk, tab_genie, tab_log = st.tabs(["Today's risks", "Ask Genie", "Decision log"])

with tab_risk:
    f1, f2, f3 = st.columns(3)
    region = f1.multiselect("Region", sorted(recs.region.unique()))
    category = f2.multiselect("Category", sorted(recs.category.unique()))
    tier = f3.multiselect("Risk tier", ["High", "Medium"], default=["High"])
    view = recs[(recs.region.isin(region) if region else True) & (recs.category.isin(category) if category else True)
                & (recs.risk_tier.isin(tier) if tier else True)]

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Store-SKUs at risk (7 days)", f"{len(view):,}")
    k2.metric("Sales at risk", f"${view.sales_at_risk_usd.sum():,.0f}")
    k3.metric("Driven by an upcoming promo", f"{(view.promo_next_7d_discount > 0).mean():.0%}" if len(view) else "-")
    k4.metric("Score date", str(recs.score_date.max()))

    show = view[["store_name", "product_name", "category", "stockout_risk", "on_hand_units", "days_of_supply",
                 "promo_next_7d_discount", "recommended_order_units", "sales_at_risk_usd", "ai_action"]].rename(columns={
        "store_name": "Store", "product_name": "Product", "category": "Category", "stockout_risk": "Risk",
        "on_hand_units": "On hand", "days_of_supply": "Days of supply", "promo_next_7d_discount": "Promo ahead",
        "recommended_order_units": "Rec. order", "sales_at_risk_usd": "Sales at risk $", "ai_action": "AI action"})
    # risk and promo discount are stored as fractions (0.98 = 98%); show them as percentages
    show["Risk"] = show["Risk"] * 100
    show["Promo ahead"] = show["Promo ahead"].fillna(0) * 100
    sel = st.dataframe(show, use_container_width=True, hide_index=True, on_select="rerun", selection_mode="single-row",
                       column_config={"Risk": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=100),
                                      "Days of supply": st.column_config.NumberColumn(format="%.1f"),
                                      "Promo ahead": st.column_config.NumberColumn(format="%.0f%%"),
                                      "Sales at risk $": st.column_config.NumberColumn(format="$%.0f")})
    rows = sel.selection.rows if sel else []
    if rows:
        rec = view.iloc[rows[0]]
        st.subheader(f"{rec.product_name} · {rec.store_name}")
        a, b = st.columns([3, 2])
        with a:
            st.markdown(f"**AI recommendation: `{rec.ai_action}`**  \n{rec.ai_rationale}")
            st.caption(f"Model v{rec.model_version} · stockout risk {rec.stockout_risk:.0%} · {rec.ai_model}")
            st.write(f"On hand **{rec.on_hand_units}** · selling **{rec.avg_units_7d:.1f}/day** · open POs due "
                     f"**{rec.open_po_units_due_7d}** · supplier on-time **{rec.supplier_on_time_rate_90d:.0%}** · "
                     f"expected demand next 7 days **{rec.expected_demand_7d:.0f}**")
        with b:
            qty = st.number_input("Order units", min_value=0, step=int(rec.case_pack),
                                  value=int(rec.recommended_order_units), key=f"qty_{rec.recommendation_id}")
            if st.button("What-if: risk after this order", key=f"wi_{rec.recommendation_id}"):
                st.session_state[f"wi_val_{rec.recommendation_id}"] = risk_with_order(rec, qty)
            wi = st.session_state.get(f"wi_val_{rec.recommendation_id}")
            if wi is not None:
                st.metric("Risk after order (live model)", f"{wi:.0%}", delta=f"{(wi - rec.stockout_risk) * 100:.0f} pts",
                          delta_color="inverse")
            note = st.text_input("Note (optional)", key=f"note_{rec.recommendation_id}")
            c1, c2, c3 = st.columns(3)
            decision = None
            if c1.button("✅ Approve", key=f"ap_{rec.recommendation_id}"):
                decision = "APPROVED" if qty == rec.recommended_order_units else "ADJUSTED"
            if c2.button("✏️ Adjust", key=f"ad_{rec.recommendation_id}"):
                decision = "ADJUSTED"
            if c3.button("❌ Reject", key=f"rj_{rec.recommendation_id}"):
                decision, qty = "REJECTED", 0
            if decision:
                save_decision(rec, decision, qty, wi, note)
                st.success(f"{decision.title()} · {qty} units saved to Lakebase")

with tab_genie:
    st.caption("Ask about stockouts, on-shelf availability, lost sales, promotions and supplier performance.")
    for q in ["Which 10 stores had the most lost sales from stockouts last month?",
              "What was on-shelf availability by category in November 2026?",
              "Which suppliers have the worst on-time rate in the last 90 days?"]:
        st.markdown(f"- *{q}*")
    question = st.chat_input("Ask Genie a question")
    if question and GENIE_SPACE:
        with st.spinner("Genie is thinking..."):
            answer, table, sql = ask_genie(question)
        st.chat_message("user").write(question)
        with st.chat_message("assistant"):
            st.write(answer or "Done.")
            if table is not None:
                st.dataframe(table, use_container_width=True, hide_index=True)
            if sql:
                with st.expander("SQL generated by Genie"):
                    st.code(sql, language="sql")

with tab_log:
    st.caption("Order decisions written by managers in this app (stored in Lakebase).")
    st.dataframe(load_decisions(), use_container_width=True, hide_index=True)
