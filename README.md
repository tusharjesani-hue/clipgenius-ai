---
title: ClipGenius AI
emoji: ✦
colorFrom: purple
colorTo: indigo
sdk: gradio
sdk_version: 5.23.1
app_file: app.py
pinned: false
---

# ClipGenius AI

Free-tier Hugging Face Spaces starter for AI-assisted video clipping.

## Deploy
1. Sign in to Hugging Face and open https://huggingface.co/spaces.
2. Create a new Space. Choose **Gradio** as the SDK and **CPU basic** hardware.
3. Upload the contents of this folder to the Space repository (not the ZIP itself).
4. Wait for the build and open the Space's App tab.

The first run downloads the Whisper `tiny` model. Processing may be slow on free CPU hardware. Spaces can sleep when inactive and have resource/storage limits. Do not expect unlimited or always-on processing.

This MVP uses speech transcription and simple transcript heuristics to choose moments. It does not yet provide face tracking, advanced semantic highlight detection, user accounts, or durable project storage. It renders 720p vertical clips with subtitles.
