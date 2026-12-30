import pandas as pd
import numpy as np


def reliability(data):
    parts = []
    for col, name in [("baseline", "Recency"), ("risk", "Logistic")]:
        table = data.groupby(np.minimum((data[col] * 10).astype(int), 9)).agg(
            predicted=(col, "mean"),
            observed=("churn", "mean"),
            customers=("id", "size"),
        )
        parts.append(table.assign(series=name))
    return pd.concat(parts, ignore_index=True)
