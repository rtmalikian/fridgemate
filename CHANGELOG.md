# Changelog

## Unreleased

- Hardened backend CORS defaults so browser requests are limited to configured trusted dashboard origins.

## 2026-05-14

- Added manual fridge, freezer, and pantry photo upload locations.
- Added review thumbnails and label correction for unknown detections.
- Linked user label corrections back to detections with `user_training_correction` events for future training export.
- Updated manual photo analysis so each uploaded shelf photo creates multiple OpenCV review regions with cropped candidate thumbnails instead of one whole-image item.
- Added `scripts/reprocess_manual_uploads.py` to dry-run duplicate checks and reprocess existing manual/pantry uploads into fresh multi-region review candidates.
- Hardened manual-upload tests so they restore the SQLite store after each test and do not leave test-only uploads in the local demo database.
- Extended the reprocess command so it discovers uploaded pantry/manual image files missing from SQLite before rebuilding detections.
- Added contextual review thumbnails with a green bounding box around the proposed object, expanded OpenCV proposal masks, and added a `Not food` review action for negative examples.
