# Hardware Notes

## Fridge And Freezer Cameras

For v1, use USB UVC cameras for both Raspberry Pi 4 and Beelink deployments. Raspberry Pi 4 has one native CSI camera connector, so 3-4 cameras should not be planned as multiple native CSI cameras.

Suggested zones:

- `fridge_top`
- `fridge_middle`
- `fridge_bottom`
- `fridge_top_drawer`
- `fridge_bottom_drawer`
- `fridge_door`
- `freezer`
- `freezer_drawer`
- `pantry`

## Safety And Placement

- Keep the Raspberry Pi 4 or Beelink mini PC outside the fridge.
- Keep the power supply outside the fridge.
- Route only camera cables/lenses into cold spaces.
- Avoid pinching door gaskets.
- Add low-heat LED lighting only during capture if the existing fridge light is not enough.
- Protect camera boards from condensation using cases or sealed placements.
- Prefer scheduled still captures over continuous video.

## Deployment Profiles

Raspberry Pi 4:

- Lower cost.
- Lower power.
- Good for capture and lightweight inference.
- Use fixture, heuristic, or small model backends.

Beelink mini PC:

- More CPU headroom.
- Better for local OCR, embeddings, ONNX/TFLite inference, and local VLM experiments.
- Same cameras, API, and UI as the Pi profile.
