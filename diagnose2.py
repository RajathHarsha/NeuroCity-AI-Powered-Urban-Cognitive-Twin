# Save as: F:\Project 1\diagnose3.py
# Run: python diagnose3.py

import sys
from pathlib import Path
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))
from ml.config import PROCESSED_FEATURES_DIR

FEATURE_FILE = PROCESSED_FEATURES_DIR / "neurocity_features.parquet"
df = pd.read_parquet(FEATURE_FILE, engine="pyarrow")
df = df.sort_values("timestamp").reset_index(drop=True)

# Check exact feature columns the loader is currently selecting
from ml.training.data_loader import NeuroCityDataLoader
loader = NeuroCityDataLoader(scale_features=False)
X_tr, X_v, X_te, y_tr, y_v, y_te, meta = loader.load()

print("FEATURES ACTUALLY USED:")
for i, col in enumerate(meta["feature_columns"]):
    print(f"  {i+1:2d}. {col}")

print(f"\nTotal features: {meta['n_features']}")
print(f"Dropped: {meta['dropped_columns']}")

# Check correlation of USED features with flow
used_df = df[meta["feature_columns"]].copy()
corrs = used_df.corrwith(df["flow"]).abs().sort_values(ascending=False)
print("\nCORRELATION OF USED FEATURES WITH flow:")
print(corrs.to_string())

# Check if X values after loading are suspicious
X_all = np.vstack([X_tr, X_v, X_te])
y_all = np.concatenate([y_tr, y_v, y_te])
print(f"\nX shape: {X_all.shape}")
print(f"NaN in X: {np.isnan(X_all).sum()}")
print(f"Inf in X: {np.isinf(X_all).sum()}")

# Check variance of each feature
stds = X_all.std(axis=0)
print("\nFEATURE STD (should all be non-zero):")
for col, std in zip(meta["feature_columns"], stds):
    flag = " *** ZERO/LOW VARIANCE" if std < 0.01 else ""
    print(f"  {col:40s} std={std:.4f}{flag}")

# Check if Ridge can be fit and inspect coefficients
from sklearn.linear_model import Ridge
ridge = Ridge(alpha=1.0)
ridge.fit(X_tr, y_tr)
y_pred = ridge.predict(X_te)
ss_res = np.sum((y_te - y_pred)**2)
ss_tot = np.sum((y_te - y_te.mean())**2)
r2 = 1 - ss_res/ss_tot
print(f"\nManual Ridge R² on test: {r2:.6f}")
print(f"Manual Ridge MAE on test: {np.mean(np.abs(y_te - y_pred)):.4f}")

print("\nTOP 10 RIDGE COEFFICIENTS (by abs value):")
coef_pairs = sorted(zip(meta["feature_columns"], ridge.coef_),
                    key=lambda x: abs(x[1]), reverse=True)
for col, coef in coef_pairs[:10]:
    print(f"  {col:40s} coef={coef:.6f}")

# Check y_test stats
print(f"\ny_test stats: min={y_te.min():.1f} max={y_te.max():.1f} "
      f"mean={y_te.mean():.1f} std={y_te.std():.1f}")
print(f"y_pred stats: min={y_pred.min():.1f} max={y_pred.max():.1f} "
      f"mean={y_pred.mean():.1f} std={y_pred.std():.1f}")