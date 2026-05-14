# Fridgemate Robust Hybrid Prototype Prompt

Build **Fridgemate** in `/Users/raphael/Coding/fridgemate`.

GitHub repository: `https://github.com/rtmalikian/fridgemate`  
Creator: **Raphael Malikian**  
Contact for donations, support, questions, and collaboration: `rtmalikian@gmail.com`

Fridgemate is a smart fridge, freezer, and pantry assistant that runs on a Raspberry Pi 4 or Beelink mini PC, uses cameras plus user-submitted pantry photos to track food, estimates freshness, and suggests recipes.

The system is designed for food-waste reduction, limited-budget households, dementia support, and caregiver visibility. AI must assist the user, not replace user confirmation. The system should reduce cognitive load, avoid shame or guilt phrasing, and clearly communicate uncertainty around freshness and food safety.

## Core System

Implement a local server with:

- Python 3.11, FastAPI, SQLite, and SQLModel or SQLAlchemy.
- React + Vite + TypeScript web dashboard.
- Android companion app for capture, alerts, inventory review, and pantry photo uploads.
- OpenCV-based camera capture for 3-4 USB cameras.
- Fixture image mode for local development without hardware.
- Pluggable AI recognition pipeline:
  - fixture backend,
  - heuristic/local CV backend,
  - future YOLO/TFLite/ONNX backend,
  - optional LLM/Vision API backend disabled by default.

Deployment profiles:

- `local_dev`
- `raspberry_pi_4`
- `beelink_mini_pc`

Raspberry Pi 4 should use USB cameras for 3-4 views because it has only one native CSI camera port. Beelink should be preferred for heavier local inference, OCR, embedding search, or local VLM experiments.

## Hardware Profiles

### Raspberry Pi 4

- Use 3-4 USB UVC cameras for fridge/freezer zones.
- Keep the Pi and power supply outside the fridge.
- Route only cameras, lenses, and cables into the cold space.
- Use timed still captures instead of continuous video.
- Use local lightweight CV first; leave optional Coral USB Accelerator support for later.
- Treat this as the lower-cost, lower-power profile with more limited inference performance.

### Beelink Mini PC

- Use 3-4 USB cameras.
- Keep the same API and UI contracts as the Raspberry Pi profile.
- Prefer this profile for larger local models, OCR, embeddings, local VLM experiments, and faster pantry photo processing.

## Robustness Requirements

Add these reliability features from v1:

- Camera health checks: last capture time, failed capture count, blurry/dark-image detection, and camera attention alerts.
- Lighting calibration: warn when shelves are too dark or overexposed for reliable detection.
- Manual correction queue: unknown or low-confidence detections must be easy to confirm, rename, merge, or delete.
- User-specific learning dataset: save corrected item crops and labels for later model fine-tuning.
- Backup/export: export inventory, snapshot metadata, corrections, recipes, and settings to a local zip/JSON bundle.
- Offline-first behavior: core inventory, alerts, recipes, and manual correction must work without internet.
- Privacy controls: cloud AI disabled by default; if enabled, disclose when cropped images are sent externally.
- Audit trail: store item events such as first seen, last seen, user confirmed, removed, expired, recipe used, and alert acknowledged.
- Caregiver mode: optional read-only summary view for someone helping a dementia user manage food.
- Accessibility: large controls, clear language, low-clutter dashboard, repeated reminders, and no shame/guilt phrasing.

## Android Companion App

Build an Android companion app that connects to the Fridgemate server over the local network.

Recommended stack:

- Prefer Kotlin + Jetpack Compose for a durable native Android app.
- Android app is a companion client, not the primary server.

Android features:

- Server pairing by entering local server URL or scanning a QR code shown in the web dashboard.
- Notifications for:
  - food expiring soon,
  - pantry photo due,
  - camera offline,
  - correction queue needs review.
- Pantry photo capture/upload.
- Inventory list with confirm/edit/delete.
- Recipe suggestions.
- Caregiver summary screen.
- Basic offline cache of latest inventory and alerts.

Do not require cloud accounts for v1.

## AI And Data Strategy

Use public datasets as starting points, not as a promise of household-level accuracy.

Document and design adapters for:

- GroceryStoreDataset for broad grocery category recognition: `https://github.com/marcusklasson/GroceryStoreDataset`
- Freiburg Groceries Dataset for grocery classification baseline: `https://arxiv.org/abs/1611.05799`
- MVTec D2S for supermarket segmentation/object detection: `https://arxiv.org/abs/1804.08292`
- SKU-110K for packaged item/object localization, not household identity: `https://docs.ultralytics.com/datasets/detect/sku-110k/`
- Open Food Facts for barcode/product metadata: `https://openfoodfacts.github.io/documentation/docs/Product-Opener/api/`
- USDA FoodKeeper-style data for shelf-life guidance: `https://catalog.data.gov/dataset/fsis-foodkeeper-data`

Recognition strategy:

1. Detect item regions.
2. Classify broad item type locally when possible.
3. Use barcode lookup for packaged foods when available.
4. Ask user to confirm uncertain labels.
5. Optionally call LLM/Vision API only for low-confidence cases or user-requested identification.
6. Send cropped item images when possible, not full fridge photos.
7. Store corrected crops and labels for future training.

Add a `training_candidates/` export command that produces corrected image crops plus labels from the user correction history.

## Product Features

### Fridge And Freezer

- Zones: `fridge_top`, `fridge_middle`, `fridge_bottom`, `freezer`.
- Scheduled still captures.
- Latest snapshot view.
- Inventory diffing between captures.
- Low-confidence detection queue.
- Camera health and lighting status.

### Pantry

- Weekly reminder to photograph pantry shelves.
- Multi-photo upload from Android or web.
- Dry-goods inventory indexing.
- Bulk correction UI for cluttered pantry images.
- Longer shelf-life rules for pantry staples.

### Inventory

- Track item name, category, location, quantity estimate, first seen, last seen, expected use-by date, confidence, source, and confirmation status.
- Support manual add/edit/delete.
- Support barcode lookup.
- Show event history per item.
- Let users mark an item as used, donated, discarded, frozen, or moved.

### Alerts

Alert levels and types:

- `fresh`
- `use_soon`
- `likely_spoiled`
- `unknown`
- `needs_confirmation`
- `camera_attention`
- `pantry_photo_due`

Alerts should use simple, supportive wording:

- "Use spinach soon."
- "Apples have been here about 3 weeks."
- "Pantry photo is due this week."
- "Camera needs attention."

Do not claim certainty about food safety. Freshness/spoilage alerts are estimates.

### Recipes

- Start with a local `recipes.json`.
- Rank recipes by expiring-soon ingredients, pantry staples, available ingredients, and missing-item count.
- Include budget-stretch recipes and low-cost substitutions.
- Show missing ingredients separately.
- Do not require external recipe APIs for v1.

## API Requirements

Create REST endpoints for:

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
- `GET /pantry/reminder`
- `PATCH /pantry/reminder`
- `POST /barcode/lookup`
- `POST /ai/identify`
- `GET /caregiver/summary`
- `POST /exports/backup`
- `GET /mobile/pairing-qr`

Use clear Pydantic request/response models and include fixture data.

## Frontend Requirements

The web app should open directly to a usable dashboard, not a landing page.

Dashboard sections:

- Expiring soon.
- Current inventory.
- Latest fridge/freezer snapshots.
- Camera health.
- Correction queue.
- Pantry reminder.
- Suggested recipes.
- Caregiver summary, if enabled.

Use a practical, low-clutter dashboard style suitable for repeated household use. Avoid marketing-page styling.

## Repository Documentation

Add:

- `README.md` with local setup, Raspberry Pi 4 setup, Beelink setup, Android app setup, and fixture-mode usage.
- `.env.example`
- Hardware notes for camera placement, lighting, condensation, cable routing, and keeping compute hardware outside the fridge.
- Privacy notes explaining local-first behavior and optional cloud AI.
- Dataset notes explaining what public datasets can and cannot solve.
- Contribution/support section listing:
  - GitHub: `https://github.com/rtmalikian/fridgemate`
  - Creator: Raphael Malikian
  - Contact: `rtmalikian@gmail.com`

## Test Plan

Acceptance criteria:

- Fridgemate runs locally with fixture fridge and pantry photos.
- Same server supports Raspberry Pi 4 and Beelink profiles.
- Web dashboard shows camera health, inventory, alerts, recipes, correction queue, and pantry workflow.
- Android app can pair with the server, upload pantry photos, show alerts, and edit inventory.
- Core functionality works offline.
- Cloud AI is optional, disabled by default, and visibly disclosed when used.
- Manual corrections persist and produce training candidate exports.
- Backup/export generation works.

Tests:

- Shelf-life scoring.
- Recipe ranking.
- Inventory merge/diff behavior.
- Pantry upload flow.
- Camera failure, dark-image, and blurry-image detection.
- Low-confidence detection queue.
- Barcode lookup success/failure.
- Optional AI provider disabled/enabled behavior.
- Backup/export generation.
- Android API contract smoke tests.

## Assumptions

- Project name is **Fridgemate**.
- V1 uses 3-4 USB cameras for both Raspberry Pi 4 and Beelink.
- Beelink is recommended for better local AI performance.
- Raspberry Pi 4 remains supported for lower-cost capture and lightweight inference.
- Android app is a companion client, not the primary server.
- AI recognition must always support human correction.
- The product should be designed for accessibility and practical food security, not novelty automation.
