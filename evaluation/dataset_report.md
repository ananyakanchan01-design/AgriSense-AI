# AgriSense AI — Dataset Inspection Report

> Generated UTC: `2026-12-27T11:28:19.040735+00:00`  
> All metrics in this file are generated strictly from real files on disk. No values are fabricated.

---

## 1. Crop Recommendation Dataset

**Status:** `READY` (`datasets/raw/Crop_recommendation.csv`)

- **Rows:** 2200
- **Columns:** `N`, `P`, `K`, `temperature`, `humidity`, `ph`, `rainfall`, `label`
- **Input features:** `N`, `P`, `K`, `temperature`, `humidity`, `ph`, `rainfall`
- **Target column:** `label`
- **Classes:** 22
- **Exact duplicate rows:** 0

### Missing Values & Data Types

| Column | Dtype | Missing |
| --- | --- | --- |
| `N` | `int64` | 0 |
| `P` | `int64` | 0 |
| `K` | `int64` | 0 |
| `temperature` | `float64` | 0 |
| `humidity` | `float64` | 0 |
| `ph` | `float64` | 0 |
| `rainfall` | `float64` | 0 |
| `label` | `str` | 0 |

### Numerical Feature Summary

| Feature | Min | Mean | Median | Std | Max |
| --- | --- | --- | --- | --- | --- |
| `N` | 0.0 | 50.5518 | 37.0 | 36.9173 | 140.0 |
| `P` | 5.0 | 53.3627 | 51.0 | 32.9859 | 145.0 |
| `K` | 5.0 | 48.1491 | 32.0 | 50.6479 | 205.0 |
| `temperature` | 8.8257 | 25.6162 | 25.5987 | 5.0637 | 43.6755 |
| `humidity` | 14.258 | 71.4818 | 80.4731 | 22.2638 | 99.9819 |
| `ph` | 3.5048 | 6.4695 | 6.425 | 0.7739 | 9.9351 |
| `rainfall` | 20.2113 | 103.4637 | 94.8676 | 54.9584 | 298.5601 |

### Class Distribution

| Crop | Count |
| --- | --- |
| `apple` | 100 |
| `banana` | 100 |
| `blackgram` | 100 |
| `chickpea` | 100 |
| `coconut` | 100 |
| `coffee` | 100 |
| `cotton` | 100 |
| `grapes` | 100 |
| `jute` | 100 |
| `kidneybeans` | 100 |
| `lentil` | 100 |
| `maize` | 100 |
| `mango` | 100 |
| `mothbeans` | 100 |
| `mungbean` | 100 |
| `muskmelon` | 100 |
| `orange` | 100 |
| `papaya` | 100 |
| `pigeonpeas` | 100 |
| `pomegranate` | 100 |
| `rice` | 100 |
| `watermelon` | 100 |

---

## 2. PlantVillage Disease Detection Dataset

**Status:** `NOT PRESENT`

Expected directory: `/Users/macsolution/Documents/AgriSense-AI/datasets/raw/plantvillage` (with class subfolders containing leaf images)

To populate this section:
- Run `.venv/bin/python scripts/download_datasets.py --dataset plantvillage --plantvillage-source github-sparse`
- Or run preprocessing directly inside Google Colab (recommended for CNN GPU training).
- Then run `.venv/bin/python scripts/inspect_datasets.py --check-ahash`

---

## 3. Dataset Caveats & Notes

- **Crop Recommendation:** Benchmark dataset is relatively small and balanced; accuracy should be framed as an experimental decision-support prototype, not agronomic field proof.
- **PlantVillage:** Controlled lab/plain-background leaf images do not equal real farm conditions. Real-world field evaluation should be conducted separately using PlantDoc (with explicit class mapping).
