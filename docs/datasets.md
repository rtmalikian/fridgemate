# Dataset Notes

Existing datasets can help bootstrap food recognition, but they do not solve household-level fridge inventory by themselves.

## Useful Starting Points

- GroceryStoreDataset: broad grocery category recognition.
- Freiburg Groceries Dataset: grocery classification baseline.
- MVTec D2S: supermarket object detection and segmentation.
- SKU-110K: packaged product localization.
- Open Food Facts: barcode and packaged-food metadata.
- USDA FoodKeeper: shelf-life guidance.

## Practical Strategy

Use public datasets for broad categories and model experiments. Rely on the Fridgemate correction loop for household-specific truth:

1. Detect uncertain item.
2. Show the source image thumbnail in the review queue.
3. Ask user or caregiver to enter the correct label.
4. Relabel the linked detection and record a `user_training_correction` event.
5. Export training candidates.
6. Fine-tune or evaluate later.
