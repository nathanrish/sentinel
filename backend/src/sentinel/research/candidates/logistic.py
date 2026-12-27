"""The logistic regression of M2 on everything that is known about a new CVE, as a program for the lab."""

import csv
import math
from collections import Counter
from typing import Any

import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import MaxAbsScaler

SMALLEST = 1e-6
# A category that is rarer than this in the training data says too little.
MIN_CATEGORY_COUNT = 50
PENALTIES = (100.0, 30.0, 10.0, 3.0, 1.0)


def numbers(row: dict[str, str]) -> dict[str, float]:
    epss = min(max(float(row["epss"]), SMALLEST), 1 - SMALLEST) if row["epss"] else None
    return {
        "EPSS": math.log(epss / (1 - epss)) if epss is not None else 0.0,
        "EPSS missing": float(epss is None),
        "CVSS": float(row["cvss_score"] or 0),
        "CVSS missing": float(not row["cvss_score"]),
        "references": math.log1p(int(row["references"])),
        "KEV entries of the vendor": math.log1p(int(row["vendor_kev_entries"])),
    }


def categories(row: dict[str, str]) -> set[str]:
    return {
        *(f"{name} {row[name]}" for name in ("issuer", "cwe_id", "cvss_version", "exploitation")),
        *(f"vector {part}" for part in row["cvss_vector"].split("/")[1:]),
        *(f"reference {tag}" for tag in row["reference_tags"].split()),
    }


def main() -> None:
    with open("train.csv") as file:
        train = list(csv.DictReader(file))
    with open("test.csv") as file:
        test = list(csv.DictReader(file))
    counts = Counter(name for row in train for name in categories(row))

    def described(row: dict[str, str]) -> dict[str, float]:
        kept = [name for name in categories(row) if counts[name] >= MIN_CATEGORY_COUNT]
        return numbers(row) | dict.fromkeys(kept, 1.0)

    vectorizer = DictVectorizer(dtype=np.float64)
    known = vectorizer.fit_transform([described(row) for row in train])
    outcomes = np.array([int(row["outcome"]) for row in train])

    def model(penalty: float) -> Any:
        return make_pipeline(MaxAbsScaler(), LogisticRegression(alpha=penalty, max_iter=5000))

    folds = StratifiedKFold(4, shuffle=True, random_state=0)

    def score(penalty: float) -> float:
        scores = cross_val_score(model(penalty), known, outcomes, cv=folds, scoring="neg_log_loss")
        return float(scores.mean())

    best = model(max(PENALTIES, key=score)).fit(known, outcomes)
    found = best.predict_proba(vectorizer.transform([described(row) for row in test]))[:, 1]
    print("row,probability")
    for row, value in zip(test, found, strict=True):
        print(row["row"], value, sep=",")


if __name__ == "__main__":
    main()
