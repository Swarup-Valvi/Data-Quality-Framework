"""Generates a small messy CSV to develop/test the validator against.
Swap this out for a real Kaggle dataset once the framework works."""
import pandas as pd
import numpy as np

np.random.seed(42)

n = 200
df = pd.DataFrame({
    "order_id": list(range(1, n + 1)),
    "customer_email": [f"user{i}@example.com" for i in range(n)],
    "quantity": np.random.randint(1, 20, size=n).astype(float),
    "unit_price": np.round(np.random.uniform(5, 500, size=n), 2),
    "order_date": pd.date_range("2024-01-01", periods=n, freq="D").astype(str),
})

# inject nulls
df.loc[df.sample(15, random_state=1).index, "customer_email"] = None
df.loc[df.sample(10, random_state=2).index, "quantity"] = None

# inject duplicates
dupes = df.sample(8, random_state=3)
df = pd.concat([df, dupes], ignore_index=True)

# inject bad emails (format check target)
bad_email_idx = df.sample(6, random_state=4).index
df.loc[bad_email_idx, "customer_email"] = "not-an-email"

# inject outliers
outlier_idx = df.sample(5, random_state=5).index
df.loc[outlier_idx, "unit_price"] = df["unit_price"] * 50

df.to_csv("sample_data.csv", index=False)
print(f"wrote sample_data.csv with {len(df)} rows")
