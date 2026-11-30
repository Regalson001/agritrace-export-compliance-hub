
import numpy as np
import pandas as pd

from core.config import Z_THRESHOLD, IQR_MULTIPLIER


def analyze_measurements(records, window=5):

    if not records:
        return {
            "sample_count": 0,
            "has_anomalies": False,
            "anomalies": []
        }

    df = pd.DataFrame(records)

    if "value" not in df.columns:
        raise ValueError("Measurements must contain a value field.")

    values = pd.to_numeric(
        df["value"],
        errors="coerce"
    ).dropna()

    if values.empty:
        return {
            "sample_count": 0,
            "has_anomalies": False,
            "anomalies": []
        }

    values = values.astype(float)

    mean = values.mean()
    std = values.std(ddof=0)

    median = values.median()

    mad = np.median(
        np.abs(values - median)
    )

    q1 = values.quantile(0.25)
    q3 = values.quantile(0.75)

    iqr = q3 - q1

    lower = q1 - IQR_MULTIPLIER * iqr
    upper = q3 + IQR_MULTIPLIER * iqr

    rolling = values.rolling(
        window=window,
        min_periods=2
    ).mean()

    findings = []

    for index, value in values.items():

        flags = []

        z_score = (
            (value - mean) / std
            if std > 0 else 0
        )

        robust_z = (
            0.6745 * (value - median) / mad
            if mad > 0 else 0
        )

        rolling_mean = (
            rolling.loc[index]
            if pd.notna(rolling.loc[index])
            else mean
        )

        if abs(z_score) >= Z_THRESHOLD:
            flags.append("Z_SCORE")

        if value < lower or value > upper:
            flags.append("IQR")

        if mad > 0 and abs(robust_z) >= 3.5:
            flags.append("MAD")

        if (
            index >= 2
            and abs(value - rolling_mean)
            > max(3 * std, abs(mean) * 0.25)
        ):
            flags.append("ROLLING_MEAN")

        if flags:
            findings.append({
                "index": int(index),
                "value": round(float(value), 4),
                "z_score": round(float(z_score), 4),
                "robust_z": round(float(robust_z), 4),
                "rolling_mean": round(float(rolling_mean), 4),
                "flags": flags
            })

    return {
        "sample_count": int(len(values)),
        "mean": round(float(mean), 4),
        "std_dev": round(float(std), 4),
        "median": round(float(median), 4),
        "mad": round(float(mad), 4),
        "q1": round(float(q1), 4),
        "q3": round(float(q3), 4),
        "has_anomalies": bool(findings),
        "anomalies": findings,
        "summary": (
            f"{len(findings)} of {len(values)} "
            "measurements flagged for investigation."
        )
    }
