# Prompt-driven Vision Pipeline

## Setup
Use Python 3.10+ and install `pip install -r requirements.txt`.
Copy `.env.example` to `.env` and set `VISION_API_URL`, `VISION_API_KEY`, and `VISION_MODEL`.
The API adapter expects an OpenAI-compatible chat-completions endpoint returning JSON with `bbox:[x,y,w,h]` and optional `present:false`.

## Run
Video: `python runner.py --prompt "the red mug" --video sample.mp4 --preview`
Webcam: `python runner.py --prompt "the red mug" --live 0 --preview`
Frame directory: `python runner.py --prompt "the red mug" --live ./frames --offline`
Offline mode uses a central mock region and is for pipeline tests only; it does not provide arbitrary semantic understanding.

## Outputs
`out/tracks.jsonl` contains per-frame tracking metrics.
`out/annotated.mp4` contains mask and geometry overlays.

## Design
Grounding executes in a background thread. Local HSV segmentation, morphology, connected-component selection and PCA geometry run in the frame loop. The grounder can be configured without code changes.
