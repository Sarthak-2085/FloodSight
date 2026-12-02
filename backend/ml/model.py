"""Optional experimental classifier. Supply independently verified labels and spatial blocks."""

import joblib
import numpy as np
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GroupShuffleSplit
from sklearn.metrics import balanced_accuracy_score

FEATURES = ["elevation", "slope", "distance"]
CLASSES = ["Very low", "Low", "Moderate", "High", "Very high"]


def train(frame, path):
    fields = FEATURES + ["label", "spatial_block"]
    if (
        not set(fields).issubset(frame)
        or frame.spatial_block.isna().any()
        or frame.spatial_block.nunique() < 3
        or not frame.label.isin(CLASSES).all()
    ):
        raise ValueError(
            "Verified class labels and at least three geographic blocks are required."
        )
    X = frame[FEATURES].astype(float)
    if (
        np.isinf(X).any().any()
        or X.isna().all(axis=1).any()
        or (X[["slope", "distance"]] < 0).any().any()
        or (X.slope > 90).any()
    ):
        raise ValueError("Invalid terrain features.")
    tr, te = next(
        GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=42).split(
            X, groups=frame.spatial_block
        )
    )
    labels = set(frame.label)
    if (
        len(labels) < 2
        or set(frame.label.iloc[tr]) != labels
        or set(frame.label.iloc[te]) != labels
        or X.iloc[tr].isna().all().any()
    ):
        raise ValueError("Insufficient training or holdout coverage.")
    model = make_pipeline(
        SimpleImputer(strategy="median"),
        RandomForestClassifier(
            n_estimators=100, random_state=42, class_weight="balanced"
        ),
    )
    model.fit(X.iloc[tr], frame.label.iloc[tr])
    result = {
        "balanced_accuracy": float(
            balanced_accuracy_score(frame.label.iloc[te], model.predict(X.iloc[te]))
        ),
        "holdout_rows": len(te),
        "feature_importance": dict(zip(FEATURES, model[-1].feature_importances_)),
    }
    joblib.dump({"model": model, "metrics": result, "features": FEATURES}, path)
    return result


def score(elevation, slope, distance):
    factors = np.asarray([elevation, slope, distance], dtype=float)
    if not np.isfinite(factors).all() or slope < 0 or slope > 90 or distance < 0:
        raise ValueError("Invalid or missing sample indicators.")
    value = round(
        float((1 - np.clip(factors / [80, 12, 2500], 0, 1)) @ [40, 25, 35]), 1
    )
    return value, CLASSES[min(4, int(value // 20))]
