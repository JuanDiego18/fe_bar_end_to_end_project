---
title: "Stop stockouts before they hit the shelf"
subtitle: "Harvest Lane Markets · Replenishment Copilot on Databricks"
---

# Slide 1 · Stop stockouts before they hit the shelf

**Harvest Lane Markets · Replenishment Copilot**

- **≈ $0.75M a year in recovered sales** on our top 300 SKUs (≈ $0.24M gross profit)
- **On-shelf availability 95.0% → ≈ 95.9%**
- **73% of alerts are real stockouts** (vs 56% today): 38% fewer wasted checks for store teams

*For: VP Supply Chain (sponsor) · Replenishment Manager (owner). Synthetic data, fictional chain.*

---

# Slide 2 · The problem: empty shelves when it matters most

| Last 12 months, top 300 SKUs, 40 stores | |
|---|---|
| Net sales | $116.6M |
| On-shelf availability | 95.0% (shelf empty on 1 in 20 store-SKU days) |
| **Estimated lost sales** | **$3.65M** (3.0% of demand) and this estimate is conservative |
| Stockout rate on promotion days | **16%** vs 4% on regular days |
| **Promotion days** | **7% of days, 27.5% of the losses** |

We pay for the promotion, drive the customer to the store, and the product is not there.

---

# Slide 3 · Where it hurts

| Category | OSA | Est. lost sales / year |
|---|---|---|
| Fresh Produce | 92.7% | $943K |
| Meat & Seafood | 89.9% | $631K |
| Dairy | 94.7% | $582K |
| Beverages | 96.9% | $501K |
| Dry Grocery | 96.6% | $409K |
| Bakery | 90.9% | $276K |

Fresh is where availability is worst and customers notice first.

---

# Slide 4 · Why it happens today

1. **Orders ignore what is coming.** Stores reorder from the last 14 days of sales: promotions next week are invisible.
2. **The data hides lost demand.** After a stockout, sales look low, so the next order is smaller: the problem feeds itself.
3. **Supplier risk shows up too late.** 14% of deliveries arrive late, 5% are short-shipped.
4. **No priority list.** Managers work from "lowest days of supply", right only 56% of the time.

---

# Slide 5 · The Replenishment Copilot: a 10-minute morning routine

1. **See** every store × SKU likely to run out in the next 7 days, ranked by sales at risk.
2. **Understand** why, in plain language: *"the open order won't cover promotion demand starting tomorrow, and this supplier is on time only 80% of the time: expedite."*
3. **Test** the decision: "if I order 408 units, what is my risk?" answered live by the model.
4. **Act** in one click: Approve, Adjust or Reject. Every decision is recorded.
5. **Ask** anything in plain English: "Which stores lost the most sales last month?"

Today: 1,037 high-risk store-SKUs, $46.5K of sales at risk in the next 7 days.

---

# Slide 6 · It beats today's process with the same team

Held-out test period (Sep–Nov 2026), alerts reviewed per day across the chain:

| Alerts / day | | Alerts that are real | Upcoming stockouts caught | Sales at stake caught |
|---|---|---|---|---|
| 500 | **Copilot** | **83%** | **17.5%** | **20.5%** |
| 500 | Today's rule | 57% | 12.1% | 12.4% |
| 1,000 | **Copilot** | **73%** | **30.8%** | **34.1%** |
| 1,000 | Today's rule | 56% | 23.7% | 25.5% |

Same people, same time: **more of the right stockouts, fewer wasted checks.**

---

# Slide 7 · The value

| Value driver | Estimate |
|---|---|
| **Recovered sales** | **≈ $0.75M / year** ($3.65M × 34.1% caught × 60% prevented) |
| **Gross profit** | ≈ $0.24M / year (32.5% margin) |
| **On-shelf availability** | 95.0% → ≈ 95.9% (18.5% fewer stockout days) |
| **Store labor** | 38% fewer wasted alert checks |
| **Incremental vs. a rule-based alert list** | + $0.19M / year |

**For the VP Supply Chain:** recovered revenue, better promotion ROI, availability you can report weekly.
**For the Replenishment Manager:** one prioritized list, reasons you can trust, decisions in one click.

*Assumptions: 1,000 alert reviews a day (≈ 25 per store), 60% of caught stockouts prevented. Scope: top 300 SKUs; the method extends to the full assortment.*

---

# Slide 8 · How it works (one governed platform)

**Store systems → Lakeflow → Unity Catalog → AI → Lakebase → App & Genie**, refreshed every morning by one job.

- **Lakeflow** ingests POS, inventory, deliveries and promotions, and fixes what source systems get wrong (duplicates, missing snapshots, negative counts).
- **Unity Catalog** governs it all: each regional manager only sees their region; cost data is masked.
- **Machine learning** predicts 7-day stockout risk; **generative AI** explains each risk and recommends the action.
- **Lakebase** serves the app instantly and stores every manager decision.
- **Genie** answers leadership questions in plain English, on the same governed data.

---

# Slide 9 · Built to be trusted

- **Humans decide.** The Copilot recommends; managers approve, adjust or reject, and every decision is logged.
- **AI with guardrails.** Risk and order quantity come from an auditable model and rule; the AI only explains, from the numbers provided, and anything outside the allowed actions goes to review.
- **Common-sense model.** Ordering more can never make predicted risk worse (built-in business constraints).
- **Honest numbers.** Lost sales are estimated conservatively; results are measured on a period the model never saw.
- **Secure by design.** Region-level access, masked costs, no passwords in the app.

---

# Slide 10 · From pilot to chain in 90 days

| | Scope | Success measure |
|---|---|---|
| **Days 0–30 · Pilot** | 1 region (North, 5 stores), Fresh + promoted SKUs | Managers use it daily; alert precision ≥ 70% |
| **Days 31–60 · Prove** | Pilot vs. control stores | OSA and promo-day stockouts vs. control |
| **Days 61–90 · Scale** | All 40 stores, full top-SKU list | Recovered sales tracked weekly |

**Ask:** sponsor a 30-day pilot in one region, with one replenishment manager as product owner.
