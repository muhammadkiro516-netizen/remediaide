# models-edge — files for the edge pipeline (D-29)

Only artefacts **without Eedi data** live here (they are read by `src/lib/ml/edge-models.ts` at runtime):

| File | Source | License |
| --- | --- | --- |
| `l2_tfidf_bi_v1.json.gz` | `ml/scripts/l2_tfidf_bilingual.py` (D-29b): TF-IDF + LR on MAP (EN) + MAP-ID (ID), int8 weights | MIT (MAP, MAP-ID) |
| `misconception_dictionary.json` | Indonesian misconception names (`ml/reports/tables/map_misconception_dictionary.csv`) | MIT |

The CO-KT ONNX ensemble (`cokt5_int8.onnx`) and the browser LightGBM ONNX are derived from Eedi data (CC BY-NC-ND 4.0):
they are never committed, not even encrypted. Production reads `edge/<file>.enc` (gzip + AES-256-GCM, `scripts/encrypt-edge-model.mjs`)
from a **private** Vercel Blob store (`EDGE_MODEL_BLOB_URL` + `BLOB_READ_WRITE_TOKEN`) and decrypts it with `EDGE_MODEL_KEY`;
the master copy is a private Hugging Face model repo. For local development set `EDGE_MODEL_DIR` to a folder with the
plain files (e.g. `ml/models/l1_cokt_onnx_v1` plus the files of `ml/models/l1_onnx_v1`). See D-29c/D-29d/D-29e.
