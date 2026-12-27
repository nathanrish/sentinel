"""EPSS, turned into the probability of a KEV entry by a logistic regression on its log-odds."""

import csv
import math

import numpy as np
from sklearn.linear_model import LogisticRegression

SMALLEST = 1e-6


def column(rows: list[dict[str, str]]) -> np.ndarray:
    known = [min(max(float(row["epss"]), SMALLEST), 1 - SMALLEST) if row["epss"] else None for row in rows]
    odds = [math.log(value / (1 - value)) if value is not None else None for value in known]
    typical = float(np.median([value for value in odds if value is not None]))
    return np.array([[typical if value is None else value] for value in odds])


def main() -> None:
    with open("train.csv") as file:
        train = list(csv.DictReader(file))
    with open("test.csv") as file:
        test = list(csv.DictReader(file))
    model = LogisticRegression(alpha=0.0).fit(column(train), [int(row["outcome"]) for row in train])
    print("row,probability")
    for row, value in zip(test, model.predict_proba(column(test))[:, 1], strict=True):
        print(row["row"], value, sep=",")


if __name__ == "__main__":
    main()
