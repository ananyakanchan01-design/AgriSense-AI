# Crop Recommendation — Model Comparison Report

> Generated UTC: `2026-12-27T11:43:41.926082+00:00`  
> Splits used: `1540 train / 330 val / 330 test`  
> Selection rule: `validation_macro_f1 (tie-break: lower latency, smaller size)`

## Validation & 5-Fold Train CV Comparison

| Model | Selected | 5-Fold Train CV Macro F1 | Val Accuracy | Val Precision | Val Recall | Val Macro F1 | Val Weighted F1 | Latency (ms/sample) | Size (KB) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `random_forest` | YES | 0.9928 ± 0.0056 | 0.9970 | 0.9972 | 0.9970 | 0.9970 | 0.9970 | 0.36722 | 2668.15 |
| `logistic_regression` | no | 0.9739 ± 0.0111 | 0.9788 | 0.9801 | 0.9788 | 0.9791 | 0.9791 | 0.00614 | 2.99 |

## Held-Out Test Set Result (Selected Model: `random_forest`)

| Accuracy | Precision (Macro) | Recall (Macro) | Macro F1 | Weighted F1 | Latency (ms/sample) |
| --- | --- | --- | --- | --- | --- |
| 0.9939 | 0.9943 | 0.9939 | 0.9939 | 0.9939 | 0.35596 |

## Limitations

- Dataset contains 2,200 clean, balanced records (100/crop). Do not interpret high benchmark accuracy as proof of real-world agronomic yield suitability.
