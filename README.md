# Fridgemate

GitHub: <https://github.com/rtmalikian/fridgemate>  
Creator: Raphael Malikian  
Contact for donations, support, questions, and collaboration: <rtmalikian@gmail.com>

Fridgemate is a local-first fridge, freezer, and pantry assistant for reducing food waste and cognitive load. It is designed for households on limited budgets, people experiencing food scarcity, and dementia/caregiver support.

The prototype runs with fixture images on a laptop and is shaped for deployment to either a Raspberry Pi 4 or a Beelink mini PC.

## Screenshots

![Fridgemate desktop dashboard](docs/screenshots/fridgemate-dashboard-desktop.png)

![Fridgemate mobile dashboard](docs/screenshots/fridgemate-dashboard-mobile.png)

## What Works In This Prototype

- FastAPI backend with the requested REST surface.
- SQLite-backed local state for snapshots, detections, inventory, events, pantry reminder state, and backup exports.
- Fixture camera capture for fridge/freezer zones.
- Fixture detection backend and low-confidence correction queue.
- Shelf-life scoring from local seed rules.
- Recipe suggestions from local recipe data.
- Pantry photo upload endpoint and web upload control.
- Manual fridge/freezer/pantry photo upload with location selection, multiple OpenCV review regions per image, and cropped thumbnails for labeling.
- Web dashboard for inventory, alerts, recipes, camera health, caregiver summary, and Android pairing.
- Android companion skeleton with Compose screens and API contract.
- Tests for freshness, inventory merge behavior, recipe ranking, fixture vision, and backup export.

## Local Development

Backend:

```bash
cd /Users/raphael/Coding/fridgemate
python3.11 -m venv .venv
./.venv/bin/python -m pip install -r backend/requirements.txt
./.venv/bin/python -m uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
```

Use Python 3.11 or 3.12 for the backend venv. The pinned FastAPI/Pydantic stack is not intended for Python 3.14.

Web:

```bash
cd /Users/raphael/Coding/fridgemate/frontend
npm install
npm run dev
```

Open the web app at `http://localhost:5173`.

By default, the backend only accepts browser CORS requests from `http://localhost:5173` and `http://127.0.0.1:5173`. Set `FRIDGEMATE_CORS_ALLOWED_ORIGINS` to a comma-separated list of trusted web origins if the dashboard is served from another host.

README screenshots:

```bash
cd /Users/raphael/Coding/fridgemate/frontend
npm run screenshots:readme
```

## Fixture Flow

1. Start the backend and web app.
2. Click `Run capture`.
3. The backend copies fixture fridge/freezer images into `data/snapshots`.
4. Fixture detections update inventory.
5. Alerts, camera health, caregiver summary, and recipes refresh in the dashboard.

When `FRIDGEMATE_PROFILE` is `raspberry_pi_4` or `beelink_mini_pc`, `/captures/run` uses OpenCV `VideoCapture` with `FRIDGEMATE_CAMERA_INDEXES` and saves USB camera stills instead of fixture images.

## Raspberry Pi 4 Profile

Use this profile when cost and low power matter most.

- Set `FRIDGEMATE_PROFILE=raspberry_pi_4`.
- Use 3-4 USB UVC cameras for v1 because Raspberry Pi 4 has one native CSI camera port.
- Keep the Pi and power supply outside the refrigerator.
- Route only cameras, lenses, and cables into the cold space.
- Use still images on a schedule instead of continuous streaming.
- Add low-heat LED lighting if shelves are dark.
- Protect camera boards and connectors from condensation.
- Treat local inference as lightweight; keep heavy model experiments for Beelink or later accelerator hardware.

## Beelink Mini PC Profile

Use this profile for more local AI headroom.

- Set `FRIDGEMATE_PROFILE=beelink_mini_pc`.
- Use the same 3-4 USB camera configuration.
- Prefer Beelink for local OCR, embeddings, larger ONNX/TFLite models, and optional local VLM experiments.
- Keep the API and UI contracts identical to the Pi profile.

## AI Strategy

Fridgemate is designed around progressive recognition:

1. Detect item regions.
2. Classify broad item type locally when possible.
3. Use barcode lookup for packaged foods.
4. Ask the user to confirm uncertain labels.
5. Optionally call a cloud LLM/Vision API only when explicitly enabled.
6. Store corrected crops and labels for future fine-tuning.

Cloud AI is disabled by default. If enabled, the UI and API should disclose when cropped images leave the local network.

## Datasets To Explore

Public datasets are useful starting points, not a complete solution for real household fridges.

- GroceryStoreDataset: <https://github.com/marcusklasson/GroceryStoreDataset>
- Freiburg Groceries Dataset: <https://arxiv.org/abs/1611.05799>
- MVTec D2S: <https://arxiv.org/abs/1804.08292>
- SKU-110K: <https://docs.ultralytics.com/datasets/detect/sku-110k/>
- Open Food Facts API: <https://openfoodfacts.github.io/documentation/docs/Product-Opener/api/>
- USDA FoodKeeper data: <https://catalog.data.gov/dataset/fsis-foodkeeper-data>

## API

Implemented endpoints:

- `GET /health`
- `GET /config/profile`
- `GET /cameras/status`
- `POST /captures/run`
- `GET /captures`
- `GET /captures/latest`
- `POST /detections/process/{snapshot_id}`
- `GET /inventory`
- `POST /inventory`
- `PATCH /inventory/{id}`
- `DELETE /inventory/{id}`
- `GET /inventory/{id}/events`
- `GET /alerts`
- `PATCH /alerts/{id}/acknowledge`
- `GET /recipes/suggestions`
- `POST /pantry/photos`
- `POST /manual/photos`
- `GET /pantry/reminder`
- `PATCH /pantry/reminder`
- `POST /barcode/lookup`
- `POST /ai/identify`
- `GET /caregiver/summary`
- `POST /exports/backup`
- `GET /mobile/pairing-qr`

## Tests

```bash
cd /Users/raphael/Coding/fridgemate
PYTHONPATH=. ./.venv/bin/python -m pytest backend/tests
```

## Training Candidate Export

Manual photo detections show the source image thumbnail in the review queue. When a user corrects an unknown item label, Fridgemate relabels the linked detection and records a `user_training_correction` event so the example can be exported for future OpenCV or model work.

Manual shelf photos can contain many food items. The current local OpenCV path creates multiple candidate regions per uploaded image. If contour detection is weak because the shelf is cluttered or lighting is flat, Fridgemate falls back to a 2x3 review grid so users can label several candidate regions instead of one whole-photo item.

After users confirm detected labels, export correction data for future model work:

```bash
cd /Users/raphael/Coding/fridgemate
PYTHONPATH=. ./.venv/bin/python scripts/export_training_candidates.py
```

## Reprocess Existing Uploads

Use this when the OpenCV proposal logic changes and existing pantry/manual uploads need fresh candidate regions. The default command is a dry run and reports duplicate snapshot paths:

```bash
cd /Users/raphael/Coding/fridgemate
PYTHONPATH=. ./.venv/bin/python scripts/reprocess_manual_uploads.py
```

Apply the migration after reviewing the report:

```bash
PYTHONPATH=. ./.venv/bin/python scripts/reprocess_manual_uploads.py --apply
```

The apply mode writes a JSON backup in `data/`, discovers uploaded image files that are missing from SQLite, preserves confirmed inventory items, removes stale unconfirmed heuristic detections for manual/pantry snapshots, and creates new multi-region review candidates. Candidate thumbnails include surrounding visual context and draw a green bounding box around the proposed object region.

Backend tests preserve and restore the local SQLite store around manual-upload API tests so verification runs do not erase uploaded-photo state.

Review items can also be marked `not_food`. Those corrections are stored as confirmed negative examples, relabel the linked detection to `not_food`, and prevent the candidate from being treated as a food item in alerts.

## Notes

Freshness and spoilage alerts are estimates, not food-safety guarantees. The app should use direct, supportive wording and always allow human correction.
