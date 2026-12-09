def evaluate_linear_trend(data=None, *args, **kwargs):
    if not data:
        return {"slope": 0.0, "intercept": 0.0, "trend": "stable"}

    try:
        values = [float(x) for x in data if x is not None]
    except (TypeError, ValueError):
        return {"slope": 0.0, "intercept": 0.0, "trend": "stable"}

    n = len(values)
    if n < 2:
        return {
            "slope": 0.0,
            "intercept": values[0] if n == 1 else 0.0,
            "trend": "stable",
        }

    x_vals = list(range(n))
    x_mean = sum(x_vals) / n
    y_mean = sum(values) / n

    numerator = sum((x - x_mean) * (y - y_mean) for x, y in zip(x_vals, values))
    denominator = sum((x - x_mean) ** 2 for x in x_vals)

    slope = (numerator / denominator) if denominator != 0 else 0.0
    intercept = y_mean - slope * x_mean

    if slope > 1e-6:
        trend = "increasing"
    elif slope < -1e-6:
        trend = "decreasing"
    else:
        trend = "stable"

    return {
        "slope": slope,
        "intercept": intercept,
        "trend": trend,
    }
