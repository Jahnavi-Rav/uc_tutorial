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

## Full Source Code

### data_inputs.py

```python
import numpy as np
import pandas as pd

def toy_data():
    \"\"\"
    6-hour load and 3 generators.
    Start with Pmin=0 for a smooth first run; you can raise Pmin later.
    \"\"\"
    load = np.array([120, 140, 180, 220, 180, 130], dtype=float)

    gens = pd.DataFrame({
        "gen":      ["A_base", "B_mid", "C_peaker"],
        "var_cost": [20.0,     30.0,    70.0],     # $/MWh
        "Pmin":     [0.0,      0.0,     0.0],      # MW (try A=50 later)
        "Pmax":     [200.0,    120.0,   80.0],     # MW
        "no_load":  [200.0,    120.0,   0.0],      # $/h when ON
        "startup":  [4000.0,   1500.0,  200.0],    # $ per start
        "RU":       [60.0,     80.0,    200.0],    # MW/h ramp up
        "RD":       [60.0,     80.0,    200.0],    # MW/h ramp down
        "MU":       [3,        2,       1],        # min up (hours)
        "MD":       [3,        2,       1]         # min down (hours)
    })
    return gens, load
```

### sced_single_bus.py

```python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.optimize import linprog
from data_inputs import toy_data

def run_sced():
    gens, load = toy_data()
    costs = gens["var_cost"].values
    pmax  = gens["Pmax"].values
    T = len(load)
    G = len(gens)

    rows = []
    for t in range(T):
        # minimize c^T p
        c = costs.copy()
        A_eq = np.ones((1, G))
        b_eq = np.array([load[t]])
        bounds = [(0.0, pmax[i]) for i in range(G)]

        res = linprog(c=c, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
        if res.status != 0:
            raise RuntimeError(f"LP failed at hour {t+1}: {res.message}")
        p = res.x
        # single-bus LMP = shadow price of balance constraint
        lmp = float(res.eqlin["marginals"][0]) if hasattr(res, "eqlin") else float("nan")

        row = {"hour": t+1, "demand_MW": float(load[t]), "LMP_$MWh": lmp}
        for i, g in enumerate(gens["gen"]):
            row[f"{g}_MW"] = float(p[i])
        rows.append(row)

    df = pd.DataFrame(rows)
    print(df.round(2).to_string(index=False))

    # plots
    plt.figure()
    plt.plot(df["hour"], df["LMP_$MWh"], marker="o")
    plt.title("Single-Bus SCED: LMP over 6 Hours")
    plt.xlabel("Hour"); plt.ylabel("LMP ($/MWh)"); plt.grid(True)
    plt.show()

    plt.figure()
    for g in gens["gen"]:
        plt.plot(df["hour"], df[f"{g}_MW"], marker="o", label=g)
    plt.title("Dispatch by Hour")
    plt.xlabel("Hour"); plt.ylabel("MW"); plt.legend(); plt.grid(True)
    plt.show()

if __name__ == "__main__":
    run_sced()
```

### uc_single_bus.py

```python
from ortools.linear_solver import pywraplp
import pandas as pd
from data_inputs import toy_data

def as_py_lists(gens, load):
    \"\"\"Convert NumPy/pandas types to plain Python lists/types for OR-Tools.\"\"\"
    c    = [float(x) for x in gens["var_cost"].tolist()]
    Pmin = [float(x) for x in gens["Pmin"].tolist()]
    Pmax = [float(x) for x in gens["Pmax"].tolist()]
    NL   = [float(x) for x in gens["no_load"].tolist()]
    SU   = [float(x) for x in gens["startup"].tolist()]
    RU   = [float(x) for x in gens["RU"].tolist()]
    RD   = [float(x) for x in gens["RD"].tolist()]
    MU   = [int(x)   for x in gens["MU"].tolist()]
    MD   = [int(x)   for x in gens["MD"].tolist()]
    D    = [float(x) for x in list(load)]
    return c, Pmin, Pmax, NL, SU, RU, RD, MU, MD, D

def uc_single_bus():
    gens, load = toy_data()
    c, Pmin, Pmax, NL, SU, RU, RD, MU, MD, D = as_py_lists(gens, load)

    T = len(D)
    G = len(gens)

    solver = pywraplp.Solver.CreateSolver("CBC")
    assert solver is not None, "CBC solver not found (pip install ortools)."
    INF = solver.infinity()

    # Decision variables
    u, v, w, p = {}, {}, {}, {}
    for i in range(G):
        for t in range(T):
            u[i,t] = solver.BoolVar(f"u_{i}_{t}")             # on/off
            v[i,t] = solver.BoolVar(f"v_{i}_{t}")             # startup
            w[i,t] = solver.BoolVar(f"w_{i}_{t}")             # shutdown
            p[i,t] = solver.NumVar(0.0, Pmax[i], f"p_{i}_{t}")# MW

    # Objective: sum_t,i ( c_i p_it + NL_i u_it + SU_i v_it )
    obj = solver.Objective()
    for i in range(G):
        for t in range(T):
            obj.SetCoefficient(p[i,t], c[i])
            obj.SetCoefficient(u[i,t], NL[i])
            obj.SetCoefficient(v[i,t], SU[i])
    obj.SetMinimization()

    # (1) Power balance: sum_i p_it = D_t
    for t in range(T):
        ct = solver.Constraint(D[t], D[t], f"balance_{t}")
        for i in range(G):
            ct.SetCoefficient(p[i,t], 1.0)

    # (2) Capacity with commitment: u_it*Pmin <= p_it <= u_it*Pmax
    for i in range(G):
        for t in range(T):
            # p_it <= u_it * Pmax
            ct_up = solver.Constraint(-INF, 0.0, f"cap_up_{i}_{t}")
            ct_up.SetCoefficient(p[i,t], 1.0)
            ct_up.SetCoefficient(u[i,t], -Pmax[i])
            # p_it >= u_it * Pmin  ->  p_it - u_it*Pmin >= 0
            ct_lo = solver.Constraint(0.0, INF, f"cap_lo_{i}_{t}")
            ct_lo.SetCoefficient(p[i,t], 1.0)
            ct_lo.SetCoefficient(u[i,t], -Pmin[i])

    # (3) Logical on/off: u_it - u_i,t-1 = v_it - w_it  (assume u_i,-1 = 0)
    for i in range(G):
        for t in range(T):
            ct = solver.Constraint(0.0, 0.0, f"log_{i}_{t}")
            ct.SetCoefficient(u[i,t], 1.0)
            ct.SetCoefficient(v[i,t], -1.0)
            ct.SetCoefficient(w[i,t], 1.0)
            if t-1 >= 0:
                ct.SetCoefficient(u[i,t-1], -1.0)

    # (3b) Prevent start & stop in same hour: v_it + w_it <= 1
    for i in range(G):
        for t in range(T):
            ct = solver.Constraint(-INF, 1.0, f"no_start_stop_{i}_{t}")
            ct.SetCoefficient(v[i,t], 1.0)
            ct.SetCoefficient(w[i,t], 1.0)

    # (4) Ramping with startup/shutdown slack (big-M style), zero RHS:
    #     p_t - p_{t-1] - RU*u_{t-1} - Pmax*v_t <= 0
    #     p_{t-1} - p_t - RD*u_t   - Pmax*w_t <= 0
    for i in range(G):
        for t in range(1, T):
            ct_up = solver.Constraint(-INF, 0.0, f"ramp_up_{i}_{t}")
            ct_up.SetCoefficient(p[i,t], 1.0)
            ct_up.SetCoefficient(p[i,t-1], -1.0)
            ct_up.SetCoefficient(u[i,t-1], -RU[i])
            ct_up.SetCoefficient(v[i,t], -Pmax[i])

            ct_dn = solver.Constraint(-INF, 0.0, f"ramp_dn_{i}_{t}")
            ct_dn.SetCoefficient(p[i,t-1], 1.0)
            ct_dn.SetCoefficient(p[i,t], -1.0)
            ct_dn.SetCoefficient(u[i,t], -RD[i])
            ct_dn.SetCoefficient(w[i,t], -Pmax[i])

    # (5) Minimum up/down via windowed sums:
    #     If v_it = 1: sum_{tau=t..t+MU-1} u_i,tau >= MU * v_it
    #     If w_it = 1: sum_{tau=t..t+MD-1} (1 - u_i,tau) >= MD * w_it
    for i in range(G):
        for t in range(T):
            # Min-up
            if MU[i] > 0:
                end_u = min(T, t + MU[i])
                ct_up = solver.Constraint(0.0, INF, f"min_up_{i}_{t}")
                for tau in range(t, end_u):
                    ct_up.SetCoefficient(u[i,tau], 1.0)
                ct_up.SetCoefficient(v[i,t], float(-MU[i]))

            # Min-down
            if MD[i] > 0:
                end_d = min(T, t + MD[i])
                L = float(end_d - t)  # window length
                #  -sum(u_tau) - MD*w_it >= -L
                ct_dn = solver.Constraint(-L, INF, f"min_dn_{i}_{t}")
                for tau in range(t, end_d):
                    ct_dn.SetCoefficient(u[i,tau], -1.0)
                ct_dn.SetCoefficient(w[i,t], float(-MD[i]))

    # Solve
    status = solver.Solve()
    print("Solver status code:", status)
    try:
        print("Solver status name:", solver.StatusName(status))
    except Exception:
        pass
    if status != pywraplp.Solver.OPTIMAL:
        raise RuntimeError("UC MILP did not find an optimal solution.")

    # Results
    total_cost = obj.Value()
    rows = []
    for t in range(T):
        row = {"hour": t + 1, "demand_MW": D[t]}
        for i, g in enumerate(gens["gen"]):
            row[f"{g}_ON"] = int(round(u[i,t].solution_value()))
            row[f"{g}_MW"] = round(p[i,t].solution_value(), 2)
        rows.append(row)
    df = pd.DataFrame(rows)

    print("\\nTotal production cost ($):", round(total_cost, 2))
    print(df.to_string(index=False))
    return df, total_cost

if __name__ == "__main__":
    uc_single_bus()
```

---

## Roadmap / Extensions

- Spinning reserve: add `r[i,t] >= 0`, `sum_i r[i,t] >= alpha * D[t]`, and `p[i,t] + r[i,t] <= u[i,t] * Pmax_i`.
- Network (DC power flow): add PTDFs + line limits for congestion and bus-level LMPs.
- Day-Ahead vs Real-Time: run UC on forecast, then RT SCED on actual; compare cost/deviation.
- Storage: add charge/discharge variables and state-of-charge dynamics.

---

## License

MIT-style for learning and demos. Validate thoroughly before production use.
