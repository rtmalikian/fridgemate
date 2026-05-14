# Fridgemate Android Companion

This folder contains the native Android companion app skeleton for Fridgemate.

The app is intentionally a companion client, not the primary server. It connects to a Fridgemate server running on a Raspberry Pi 4, Beelink mini PC, or local development machine.

## v1 Responsibilities

- Pair with the local server by URL or QR payload.
- Show alerts, inventory, recipes, and caregiver summary.
- Upload weekly pantry photos.
- Cache latest inventory and alerts for offline viewing.
- Keep cloud accounts optional and out of the v1 path.

## Recommended Build

Use Kotlin + Jetpack Compose. The committed skeleton documents package names, screens, and API contracts; it can be expanded into a full Gradle project after the backend/web prototype stabilizes.

