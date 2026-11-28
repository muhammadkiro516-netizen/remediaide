# models-edge — files for the edge pipeline (D-29)

Only artefacts **without Eedi data** live here (they are read by `src/lib/ml/edge-models.ts` at runtime):

| File | Source | License |
| --- | --- | --- |
| `l2_tfidf_bi_v1.json.gz` | `ml/scripts/l2_tfidf_bilingual.py` (D-29b): TF-IDF + LR on MAP (EN) + MAP-ID (ID), int8 weights | MIT (MAP, MAP-ID) |
| `misconception_dictionary.json` | Indonesian misconception names (`ml/reports/tables/map_misconception_dictionary.csv`) | MIT |

The CO-KT ONNX ensemble (`cokt5_int8.onnx`) and the browser LightGBM ONNX are derived from Eedi data (CC BY-NC-ND 4.0):
they are kept in a **private** Hugging Face model repo and downloaded by the server with `HF_MODEL_REPO` + `HF_MODEL_TOKEN`
(Vercel env). For local development set `EDGE_MODEL_DIR` to a folder containing them (e.g. `ml/models/l1_cokt_onnx_v1`
plus the files of `ml/models/l1_onnx_v1`).
