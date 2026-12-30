# AgriSense AI — Day 7 Model Evaluation & Research Limitations

> **Training Status:** `COMPLETED ON GOOGLE COLAB CUDA GPU (2026-12-30)`  
> All metrics below are **real measured outputs** imported directly from `storage/models/disease_detection/mobilenet_v3_small/model_metadata.json` and `training_config.json`.

---

## 1. Real Measured Results (PlantVillage Held-Out Test Set)

| Metric | MobileNetV3-Small (`disease_v1`) | EfficientNet-B0 (Optional Future Comparison) |
| --- | --- | --- |
| Dataset source | `https://github.com/spmohanty/plantvillage-dataset (raw/color)` | `PENDING` |
| Valid unique images | **`54,284`** (`0` corrupted, `21` exact MD5 duplicates removed) | `PENDING` |
| Classes | **`38`** plant/disease classes | `PENDING` |
| Splits (train / val / test) | **`37,998` / `8,143` / `8,143`** (70/15/15 stratified, 0 MD5 overlap) | `PENDING` |
| Hardware / GPU used | **`cuda`** (Google Colab GPU) | `PENDING` |
| Epochs completed / best epoch | `12` / **Epoch `11`** (`best_val_f1_macro = 0.9957`) | `PENDING` |
| Training duration | **`3,692.49 s`** (~61.5 min) | `PENDING` |
| Test Accuracy | **`0.998526` (99.85%)** | `PENDING` |
| Test Precision (Macro) | **`0.997764` (99.78%)** | `PENDING` |
| Test Recall (Macro) | **`0.997702` (99.77%)** | `PENDING` |
| Test Macro F1 | **`0.997725` (99.77%)** | `PENDING` |
| Test Weighted F1 | **`0.998525` (99.85%)** | `PENDING` |
| Model Size (MB) | **`6.07 MB`** | `PENDING` |
| Inference Latency (Colab CUDA) | **`2.7882 ms/image`** | `PENDING` |
| Local CPU Smoke Latency (i3) | **`154.96 ms/image`** (verified live on `Tomato___Bacterial_spot`) | — |

## 2. Grad-CAM Verification Findings
- Saved 4 real Colab Grad-CAM examples under `evaluation/gradcam_examples/`.
- Visually inspected `gradcam_3_Tomato___Bacterial_spot.png`: warm high-attention region concentrates cleanly on the diseased tomato leaf lamina (**100.00% confidence**), **and** shows slight secondary cyan bleed on the uniform gray lab background on the right edge — a genuine empirical clue that background cues exist in PlantVillage!
- Live local FastAPI Grad-CAM hook verified (`features.12`, base64 PNG generated cleanly, `317,544` chars).

## 3. Dataset & Methodology Limitations
1. **Controlled vs. real field imagery:** PlantVillage images use uniform lab backgrounds and centered single leaves; real farm photos contain shadows, weeds, overlapping leaves, dirt, and camera blur.
2. **Domain shift:** 99.85% PlantVillage test accuracy does **not** prove field diagnostic reliability. External validation on **PlantDoc** is the next research step.
3. **Class imbalance:** Mitigated during training with inverse-frequency class weights and checkpoint selection by **validation macro F1**.
4. **No OOD / non-leaf gate yet:** Softmax classifiers still assign a crop label to non-leaf photos.
5. **Grad-CAM is attention, not proof:** Highlighted areas show where logits respond, not causal disease biology or severity.
