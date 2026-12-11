# Level 3 Engineering Answers

## 1. Hybrid Architecture & Sampling Rate
The pipeline runs semantic grounding in a background thread, while local segmentation and mask processing continue in the frame loop. On the synthetic 640x480 CPU benchmark, measured throughput was 36.3 FPS, average latency was 27.57 ms, and p95 latency was 31.68 ms. These are local synthetic benchmark results, not a guarantee for every live input.

## 2. Mask Image Processing
The binary mask is cleaned using morphological opening and closing, followed by connected-component selection. Centroid, tight bounding box, mask area, normalized centroid and principal-axis orientation are calculated from the cleaned mask. A synthetic rotated rectangle test produced centroid (159.5, 119.5) and orientation 29.95 degrees.

## 3. Failure & Re-Acquisition Handling
The tracker reports REACQUIRING during initial misses and LOST after repeated missing detections, with zero mask area when lost. A fresh grounding result initializes the tracker when the object returns. The synthetic absence/reacquisition test passed the sequence TRACKING -> REACQUIRING -> LOST -> REACQUIRING -> TRACKING.

## 4. Live API Readiness
The evaluator can configure VISION_API_URL, VISION_API_KEY and VISION_MODEL in a local .env file, then run runner.py with --prompt and either --video or --live. The current adapter expects an OpenAI-compatible chat-completions response containing a pixel bbox and optional present:false. The offline mock is only a test fallback and does not understand arbitrary object descriptions. Difficult cases include similar-colored objects, heavy occlusion, camera motion and APIs that return unsupported response formats.
