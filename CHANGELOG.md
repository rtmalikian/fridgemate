# Changelog

## 2026-05-14

- Added manual fridge, freezer, and pantry photo upload locations.
- Added review thumbnails and label correction for unknown detections.
- Linked user label corrections back to detections with `user_training_correction` events for future training export.
- Updated manual photo analysis so each uploaded shelf photo creates multiple OpenCV review regions with cropped candidate thumbnails instead of one whole-image item.
