# interview-live/proctor/camera

## Overview

On-device camera proctoring for the live room. A MediaPipe face landmarker and an SFace identity model run in the browser on frames from the candidate's camera. A monitor turns per-frame readings into a tile border state (amber, then red) and a candidate-only camera ledger. Nothing is sent to the server or an LLM.

## Interface

- `useCameraProctor` (hook, `FRAME_MS = 200`) runs the frame loop and returns a `CameraProctor`; types `Landmarker`, `CameraLoaders`, `CameraProctor`.
- `CameraCheckStatus` shows download and check progress. `VisionPrefetch` starts the asset download (`PREFETCH_DELAY_MS = 3000`).
- `monitor.ts`: `conditions`, `stepMonitor`, `monitorStatus`, `NEW_MONITOR`, `SUSTAIN_MS`, `CLEAR_MS = 1500`, `CAMERA_TEXT`.
- `attention.ts`: `calibrate`, `lookingAway`. `identity.ts`: `observeEmbedding`, `IdentityVerdict`. `face.ts`: `headPose`, `eyeGaze`, `alignmentPoints`, `similarityTransform`, `normalize`, `cosine`.
- `vision.ts`: `loadFaceLandmarker`, `loadFaceEmbedder`. `visionAssets.ts`: `useVisionAssets`, `startVisionDownload`, `checkVisionAssets`, `holdVisionDownload`, `readVisionFile`, `getVisionState`, `subscribeVision`, `CACHE_NAME = 'iq-vision-v2'`.

## Invariants

- No frame, crop or embedding leaves the device.
- The live room only reads model files from the device cache; a missing file means the round runs without the camera check. Each file is SHA-256 checked before it is stored.
- A condition is flagged only after it is sustained for `SUSTAIN_MS`; an episode closes after `CLEAR_MS`.
- The camera ledger never reaches the interviewer, never counts toward the proctoring end rule and never changes a result.
- Identity enrols the first clear, facing frames; a mismatch counts only when repeated. A failing identity model only disables that check.
- Frames are skipped while the tab is hidden; MediaPipe timestamps must strictly increase.
- Changing any model file requires bumping `CACHE_NAME`.

## Side Effects

- `fetch` of model and runtime files (streamed, with retry on the `online` event); dynamic imports of `@mediapipe/tasks-vision` and `onnxruntime-web/wasm`.
- Cache Storage reads, writes and deletes of old `iq-vision` caches.
- A hidden video element and canvas for frame reads; timers cleared on unmount.

## Verification

- Run: `pnpm --filter @interviewiq/web test` (vitest run)
