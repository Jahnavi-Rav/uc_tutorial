# Tiny Power Systems: SCED & Unit Commitment (UC)

Understand grid scheduling by running two minimal models:

- SCED (Security-Constrained Economic Dispatch): dispatch only (no on/off).
- UC (Unit Commitment): commitment + dispatch across hours with start-ups, no-load costs, ramp limits, and minimum up/down times.

This README includes: explanation, setup, how to run, expected outputs, troubleshooting, and the full source code for all scripts.

---

## Table of Contents
- [What You’ll Build](#what-youll-build)
- [Folder Layout](#folder-layout)
- [Quickstart](#quickstart)
- [Data Model](#data-model)
- [Part A — SCED (Dispatch Only)](#part-a--sced-dispatch-only)
- [Part B — UC (Commitment–Dispatch)](#part-b--uc-commitmentdispatch)
- [Interpretation & Expected Output](#interpretation--expected-output)
- [Tweak Ideas](#tweak-ideas)
- [Troubleshooting](#troubleshooting)
- [Concept Cheatsheet](#concept-cheatsheet)
- [Full Source Code](#full-source-code)
  - [data_inputs.py](#data_inputspy)
  - [sced_single_bus.py](#sced_single_buspy)
  - [uc_single_bus.py](#uc_single_buspy)
- [Roadmap / Extensions](#roadmap--extensions)
- [License](#license)

---

## What You’ll Build

- SCED (single bus): a per-hour linear program that chooses how much each generator produces (no ON/OFF).
- UC (single bus): a multi-hour mixed-integer program that chooses which generators are ON/OFF each hour and how much they produce, honoring start-ups, no-load, ramp limits, and minimum up/down times.

You’ll run both, see SCED prices/dispatch and UC commitment schedules + total cost, then tweak parameters to see behavior change.

---

## Folder Layout

```
uc_tutorial/
├─ data_inputs.py        # Toy 6-hour load + 3 generators
├─ sced_single_bus.py    # SCED (LP per hour)
├─ uc_single_bus.py      # UC  (MILP across hours)
└─ README.md             # This file
```

---

## Quickstart

```bash
# 1) Create & activate a virtual environment
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 2) Install dependencies
pip install numpy pandas matplotlib scipy ortools

# 3) Run SCED (dispatch only)
python sced_single_bus.py

# 4) Run UC (commitment + dispatch)
python uc_single_bus.py
```

Optional Git identity:

```bash
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```

---

## Data Model

Time horizon: 6 hours  
Load (MW): `[120, 140, 180, 220, 180, 130]`

Generators (defaults in `data_inputs.py`):

| Field    | A_base | B_mid | C_peaker | Meaning                           |
|---------:|:------:|:-----:|:--------:|-----------------------------------|
| var_cost |   20   |  30   |    70    | $/MWh energy cost                 |
| Pmin     |    0   |   0   |     0    | Minimum MW when ON (start with 0) |
| Pmax     |  200   |  120  |    80    | Maximum MW                        |
| no_load  |  200   |  120  |     0    | $/hour when ON (even at Pmin)     |
| startup  |  4000  | 1500  |    200   | $ per start                       |
| RU/RD    | 60/60  | 80/80 | 200/200  | Ramp up/down (MW/h)               |
| MU/MD    |  3/3   |  2/2  |    1/1   | Minimum up/down (hours)           |

Tip: After your first run, try `A_base Pmin = 50` or give `C_peaker` a small `no_load` to make idling non-free.

---

## Part A — SCED (Dispatch Only)

Per hour `t`, solve:

```
minimize   sum_i  c_i * p[i,t]
subject to sum_i  p[i,t] = D[t]
           0 <= p[i,t] <= Pmax_i
```

- No ON/OFF decisions; pure LP “merit order”.
- Single-bus LMP (price) = shadow price of the balance constraint.

Run:

```bash
python sced_single_bus.py
```

Outputs: printed table (dispatch + price) and two simple plots.

---

## Part B — UC (Commitment–Dispatch)

Variables per unit `i`, hour `t`:

- `u[i,t] ∈ {0,1}` ON/OFF
- `v[i,t] ∈ {0,1}` startup indicator
- `w[i,t] ∈ {0,1}` shutdown indicator
- `p[i,t] ≥ 0` output (MW)

Objective:

```
minimize  sum_t sum_i ( c_i * p[i,t] + NL_i * u[i,t] + SU_i * v[i,t] )
```

Constraints:

```
Balance:   sum_i p[i,t] = D[t]

Capacity:  u[i,t]*Pmin_i <= p[i,t] <= u[i,t]*Pmax_i

Logic:     u[i,t] - u[i,t-1] = v[i,t] - w[i,t]
           v[i,t] + w[i,t] <= 1

Ramping:   p[i,t] - p[i,t-1] <= RU_i*u[i,t-1] + Pmax_i*v[i,t]
           p[i,t-1] - p[i,t] <= RD_i*u[i,t]   + Pmax_i*w[i,t]

Min up:    if v[i,t]=1 then sum_{tau=t..t+MU_i-1} u[i,tau] >= MU_i
Min down:  if w[i,t]=1 then sum_{tau=t..t+MD_i-1} (1 - u[i,tau]) >= MD_i
```

Run:

```bash
python uc_single_bus.py
```

---

## Interpretation & Expected Output

Example (defaults):

```
Solver status code: 0
Total production cost ($): 25800.0
 hour  demand_MW  A_base_ON  A_base_MW  B_mid_ON  B_mid_MW  C_peaker_ON  C_peaker_MW
    1      120.0          1      120.0         0       0.0            0          0.0
    2      140.0          1      140.0         0       0.0            0          0.0
    3      180.0          1      180.0         0       0.0            1          0.0
    4      220.0          1      200.0         0       0.0            1         20.0
    5      180.0          1      180.0         0       0.0            1          0.0
    6      130.0          1      130.0         0       0.0            1          0.0
```

Why: A_base carries most energy (cheap). C_peaker starts for the peak (hour 4). With Pmin=0 and no_load=0, it can stay ON at 0 MW for free.  
Cost check: A energy 950×$20 = $19,000; C energy 20×$70 = $1,400; A no-load 6×$200 = $1,200; startups A $4,000 + C $200 = $4,200 → $25,800 total.

---

## Tweak Ideas

- Penalize peaker idling: set `C_peaker` `no_load = 10` or `Pmin = 10`.
- Must-run base: set `A_base` `Pmin = 50`.
- Flex stress: lower `RU/RD` on A/B to force earlier commitments or peaker usage.

---

## Troubleshooting

- "UC MILP did not find an optimal solution."  
  Start with `Pmin = 0` for all, large `RU/RD`, then tighten. Keep the provided ramp + min-up/down forms.

- `TypeError: SetCoefficient ... double`  
  OR-Tools wants plain Python types; the script converts via `as_py_lists()`—don’t remove it.

- CBC not found  
  `pip install --upgrade ortools`

- Plots not showing (SCED)  
  If headless: replace `plt.show()` with `plt.savefig("plot.png")`.

---

## Concept Cheatsheet

- SCED: dispatch only → LMPs + hourly MWs.  
- UC: commitment + dispatch across time → startups, no-load, ramps, min up/down.  
- Why UC: real plants have intertemporal and non-convex costs; we must plan across hours.

---

---

## Roadmap / Extensions

- Spinning reserve: add `r[i,t] >= 0`, `sum_i r[i,t] >= alpha * D[t]`, and `p[i,t] + r[i,t] <= u[i,t] * Pmax_i`.
- Network (DC power flow): add PTDFs + line limits for congestion and bus-level LMPs.
- Day-Ahead vs Real-Time: run UC on forecast, then RT SCED on actual; compare cost/deviation.
- Storage: add charge/discharge variables and state-of-charge dynamics.

---

## License

MIT-style for learning and demos. Validate thoroughly before production use.
