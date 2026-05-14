# Android API Contract

The Android app connects to the same REST API as the web dashboard.

Required v1 calls:

- `GET /health`
- `GET /mobile/pairing-qr`
- `GET /alerts`
- `PATCH /alerts/{id}/acknowledge`
- `GET /inventory`
- `POST /inventory`
- `PATCH /inventory/{id}`
- `DELETE /inventory/{id}`
- `GET /recipes/suggestions`
- `POST /pantry/photos`
- `GET /pantry/reminder`
- `GET /caregiver/summary`

Offline cache:

- Cache the latest alerts, inventory, recipe suggestions, and caregiver summary.
- Queue pantry uploads while offline, then submit when the server is reachable.

