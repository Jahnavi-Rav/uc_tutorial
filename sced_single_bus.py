# sced_single_bus.py
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.optimize import linprog
from data_inputs import toy_data

def run_sced():
    gens, load = toy_data()
    costs = gens["var_cost"].values
    pmax = gens["Pmax"].values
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
        row = {"hour": t+1, "demand_MW": load[t], "LMP_$MWh": lmp}
        for i, g in enumerate(gens["gen"]):
            row[f"{g}_MW"] = p[i]
        rows.append(row)

    df = pd.DataFrame(rows)
    print(df.round(2))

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