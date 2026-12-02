"""Train or apply a locally trusted classifier. See README for CSV columns."""

import argparse
import pandas as pd
import joblib
from .model import train, FEATURES

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("action", choices=["train", "predict"])
parser.add_argument("csv")
parser.add_argument("model")
args = parser.parse_args()
frame = pd.read_csv(args.csv)
if args.action == "train":
    print(train(frame, args.model))
else:
    # joblib files are executable. Only load models you created.
    artifact = joblib.load(args.model)
    frame["predicted_class"] = artifact["model"].predict(frame[FEATURES].astype(float))
    print(frame.to_csv(index=False))
