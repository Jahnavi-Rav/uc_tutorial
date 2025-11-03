# data_inputs.py
import numpy as np
import pandas as pd

def toy_data():
    """
    6-hour load and 3 generators.
    Start with Pmin=0 for a smooth first run; you can raise Pmin later.
    """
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
