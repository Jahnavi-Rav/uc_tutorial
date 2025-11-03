# uc_single_bus.py
from ortools.linear_solver import pywraplp
import pandas as pd
from data_inputs import toy_data

def as_py_lists(gens, load):
    """Convert NumPy/pandas types to plain Python lists/types for OR-Tools."""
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

    # (3b) Prevent start & stop same hour: v_it + w_it ≤ 1
    for i in range(G):
        for t in range(T):
            ct = solver.Constraint(-INF, 1.0, f"no_start_stop_{i}_{t}")
            ct.SetCoefficient(v[i,t], 1.0)
            ct.SetCoefficient(w[i,t], 1.0)

    # (4) Ramping with startup/shutdown slack (big-M style), **zero** RHS:
    #     p_t - p_{t-1} - RU*u_{t-1} - Pmax*v_t ≤ 0
    #     p_{t-1} - p_t - RD*u_t   - Pmax*w_t ≤ 0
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
    #     If v_it = 1: sum_{τ=t}^{t+MU-1} u_iτ ≥ MU * v_it
    #     If w_it = 1: sum_{τ=t}^{t+MD-1} (1 - u_iτ) ≥ MD * w_it
    for i in range(G):
        for t in range(T):
            # Min-up
            if MU[i] > 0:
                end_u = min(T, t + MU[i])
                ct_up = solver.Constraint(0.0, INF, f"min_up_{i}_{t}")
                for tau in range(t, end_u):
                    ct_up.SetCoefficient(u[i,tau], 1.0)
                ct_up.SetCoefficient(v[i,t], -float(MU[i]))

            # Min-down
            if MD[i] > 0:
                end_d = min(T, t + MD[i])
                L = float(end_d - t)  # window length
                #  -sum(u_tau) - MD*w_it >= -L
                ct_dn = solver.Constraint(-L, INF, f"min_dn_{i}_{t}")
                for tau in range(t, end_d):
                    ct_dn.SetCoefficient(u[i,tau], -1.0)
                ct_dn.SetCoefficient(w[i,t], -float(MD[i]))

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

    print("\nTotal production cost ($):", round(total_cost, 2))
    print(df.to_string(index=False))
    return df, total_cost

if __name__ == "__main__":
    uc_single_bus()