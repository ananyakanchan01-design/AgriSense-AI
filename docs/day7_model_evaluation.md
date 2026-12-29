# AgriSense AI — Day 7 Model Evaluation & Research Limitations

> **Training Status:** `PENDING GOOGLE COLAB GPU RUN`  
> Zero metrics in this document are fabricated. Update the measured tables below strictly after running `notebooks/AgriSense_Disease_Training.ipynb` on a GPU runtime and importing the real `evaluation_metrics.json` and `classification_report.json`.

---

## 1. Planned / Pending Measured Results (Populate From Colab Output)

| Metric | MobileNetV3-Small (`disease_v1`) | EfficientNet-B0 (Optional Comparison) |
| --- | --- | --- |
| Dataset source | `PENDING` | `PENDING` |
| Valid unique images (train / val / test) | `PENDING` | `PENDING` |
| Hardware / GPU used | `PENDING` | `PENDING` |
| Training duration (sec) | `PENDING` | `PENDING` |
| Test Accuracy | `PENDING` | `PENDING` |
| Test Precision (Macro) | `PENDING` | `PENDING` |
| Test Recall (Macro) | `PENDING` | `PENDING` |
| Test Macro F1 | `PENDING` | `PENDING` |
| Test Weighted F1 | `PENDING` | `PENDING` |
| Model Size (MB) | `PENDING` | `PENDING` |
| Inference Latency (ms/image) | `PENDING` | `PENDING` |

## 2. Dataset & Methodology Limitations

1. **Controlled vs. real field imagery:** PlantVillage images were captured in controlled settings with uniform backgrounds, single centered leaves, and consistent lighting. Real farm photos contain overlapping foliage, dirt, shadows, weeds, motion blur, and varying smartphone cameras.
2. **Domain shift:** Models achieving very high PlantVillage test accuracy routinely drop sharply on field photographs. Do **not** cite PlantVillage accuracy as real-world agricultural diagnostic reliability.
3. **Class imbalance:** PlantVillage classes are uneven in sample count (for instance, certain tomato disease classes have substantially more samples than potato healthy leaves). The notebook mitigates this with inverse-frequency class weights in `CrossEntropyLoss` and selects checkpoints by **validation macro F1** rather than raw accuracy.
4. **No out-of-distribution (OOD) rejection yet:** A softmax classifier will assign a crop disease label even to non-leaf images (selfies, soil, sky). Future work should add confidence/entropy rejection thresholds or a leaf/non-leaf gate.
5. **Grad-CAM interpretation:** Grad-CAM highlights spatial regions driving the model's logit for the predicted class; it does **not** prove causal disease biology or severity.
6. **Confidence ≠ severity:** A high-confidence prediction indicates strong similarity to training examples, not severe crop damage.

## 3. External Validation Plan (PlantDoc)

After importing the PlantVillage checkpoint:
1. Obtain **PlantDoc** (`https://github.com/dataset-ninja/PlantDoc`) separately — never mix it into PlantVillage training or test splits.
2. Explicitly map only the overlapping disease class subset between PlantVillage and PlantDoc.
3. Evaluate zero-shot transfer accuracy & macro F1 and report the exact performance drop as a genuine research finding.
