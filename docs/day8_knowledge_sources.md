# AgriSense AI — Day 8 Knowledge Base Sources

> Access date for all initial curated summaries: **`2026-12-30`**  
> Every source below comes from public agricultural extension material retrieved from the **Tamil Nadu Agricultural University (TNAU) Agritech Portal** (`https://agritech.tnau.ac.in/`). No fabricated documents or unverified blogs are included.

| File | Title | Publisher | Category | URL | Version |
| --- | --- | --- | --- | --- | --- |
| `01_rice_soil_health.txt` | Rice Soil Preparation, Organic Matter, and Problem Soil Management | TNAU Agritech Portal | `soil_health` | https://agritech.tnau.ac.in/ | `web-summary-v1` |
| `02_tomato_diseases_symptoms.txt` | Common Tomato Foliar Diseases — Symptoms and Non-Chemical Management Overview | TNAU Agritech Portal | `crop_diseases` | https://agritech.tnau.ac.in/ | `web-summary-v1` |
| `03_irrigation_dry_spell_mulch.txt` | Irrigation, Dry Spell Management, and Moisture Conservation with Mulching | TNAU Agritech Portal | `irrigation_water` | https://agritech.tnau.ac.in/ | `web-summary-v1` |
| `04_nitrogen_soil_testing_fertilizer.txt` | Nitrogen Deficiency Symptoms, Soil Testing, and Fertilizer Application Precautions | TNAU Agritech Portal | `nutrient_management` | https://agritech.tnau.ac.in/ | `web-summary-v1` |
| `05_integrated_pest_management.txt` | Integrated Pest Management (IPM) — Cultural, Mechanical, and Biological Controls | TNAU Agritech Portal | `pest_management` | https://agritech.tnau.ac.in/ | `web-summary-v1` |
| `06_harvesting_post_harvest_storage.txt` | Sustainable Harvesting, Drying, and Safe Post-Harvest Grain Storage | TNAU Agritech Portal | `harvest_post_harvest` | https://agritech.tnau.ac.in/ | `web-summary-v1` |

## Adding Verified Full PDFs Manually
1. Download official extension PDFs from **ICAR** (`https://icar.org.in/`) or **TNAU Agritech** (`https://agritech.tnau.ac.in/`).
2. Drop them directly into `data/knowledge_base/`.
3. Rebuild the index: `.venv/bin/python scripts/build_rag_index.py`.
4. Restart FastAPI to pick up the updated index automatically.
