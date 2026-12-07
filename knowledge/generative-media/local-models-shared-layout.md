---
title: Shared local models layout (Ollama, LM Studio, Hermes)
kind: guide
status: current
created: 2026-12-05
updated: 2026-12-07
sources:
  - "shinjuterasu/infrastructure/local-models-shared-layout.md"
tags: [llm, ollama, lm-studio, hermes, gguf, windows, hardlinks]
---

# Shared local models layout (Ollama, LM Studio, Hermes)

How local LLM weights on a Windows workstation are stored once, on a models drive (say `Z:\ai_models`), and shared across Ollama, LM Studio and Hermes Agent without duplicating multi-gigabyte GGUF files. **GGUF** is the single-file model format `llama.cpp` and the tools built on it load; **Ollama**, **LM Studio** and **Hermes Agent** are three local runtimes that each want their own model folder.

## Directory layout

All local model stores live on one NTFS volume under one root:

```text
Z:\ai_models\
├── comfyui\       # ComfyUI checkpoints, LoRAs, VAE, CLIP, etc.
├── huggingface\   # Hugging Face Hub cache (hub/, accelerate/, xet/)
├── lmstudio\      # LM Studio GGUFs (<publisher>/<repo>/*.gguf)
├── ollama\        # Ollama store (blobs/, manifests/, manifests-v2/, metadata/)
└── hermes\        # Hermes managed llama.cpp view (same-volume NTFS hardlinks + assets/)
```

Because the volume is NTFS, files inside `Z:\ai_models\hermes\` are **NTFS hardlinks** (`mklink /H`): a second directory entry pointing at the exact same on-disk data as `Z:\ai_models\lmstudio\` and `Z:\ai_models\ollama\blobs\`. Extra disk space used: **0 bytes**.

## How each runtime connects

### 1. Ollama

- **Store root:** `Z:\ai_models\ollama` (contains `blobs\` and `manifests\`).
- **Environment variable:** user-level `OLLAMA_MODELS=Z:\ai_models\ollama`.
- **Ollama Desktop setting (authoritative):** `%LOCALAPPDATA%\Ollama\db.sqlite` -> table `settings`, column `models` = `Z:\ai_models\ollama`.
- **API endpoint:** `http://127.0.0.1:11434/v1`.

### 2. LM Studio

- **Store root:** `Z:\ai_models\lmstudio`, laid out as `<publisher>\<repo>\<model>.gguf`, with any `mmproj-*.gguf` companion (the vision projector for a multimodal model) beside it.

### 3. Hermes Agent (two complementary paths)

Hermes sees local models through **both** its built-in managed `llama.cpp` runtime (**Settings -> Providers -> Local**) and an OpenAI-compatible endpoint pointed at Ollama (**Settings -> Providers -> Custom Endpoints**):

1. **Managed `llama.cpp` (`Local` provider):**
   - `%LOCALAPPDATA%\hermes\models` is an **NTFS directory junction** (`mklink /J`, a folder-level redirect) targeting `Z:\ai_models\hermes`.
   - `Z:\ai_models\hermes\` holds hardlinks to every servable `.gguf` on the models drive, one top-level file per chat model.
   - A multimodal Ollama blob (one that bundles vision and text tensors in a single GGUF) is **not** hardlinked here, because `llama.cpp` rejects it with `wrong number of tensors`. Serve those through the Ollama provider below.
2. **Ollama custom endpoint** (`providers.ollama` in `%LOCALAPPDATA%\hermes\config.yaml`):
   - `base_url: http://127.0.0.1:11434/v1`
   - `api_mode: chat_completions`
   - `discover_models: true`
   - Also usable as the final entry in `fallback_providers` (`provider: ollama`, `model: <tag>`, same `base_url`).

## Adding new models later

### From LM Studio -> Hermes Local

Create a same-volume hardlink from the new `.gguf` into `Z:\ai_models\hermes\`. Never hardlink `mmproj*.gguf` into the root of `hermes\`; put companion projectors in `Z:\ai_models\hermes\assets\` if needed:

```cmd
mklink /H "Z:\ai_models\hermes\<model-name>.gguf" "Z:\ai_models\lmstudio\<org>\<repo>\<model-name>.gguf"
```

### From Ollama -> Hermes Local

Models pulled with `ollama pull <tag>` automatically appear in Hermes under the `Ollama` provider via `discover_models: true`. To also expose an Ollama model directly in Hermes's managed `llama.cpp` (`Local`) provider:

1. Find the `application/vnd.ollama.image.model` layer digest in `Z:\ai_models\ollama\manifests\registry.ollama.ai\<namespace>\<model>\<tag>`.
2. Hardlink the matching blob into `Z:\ai_models\hermes\` with a `.gguf` filename:

```cmd
mklink /H "Z:\ai_models\hermes\<friendly-name>.gguf" "Z:\ai_models\ollama\blobs\sha256-<digest>"
```

## Pitfalls

- **Ollama Desktop's `db.sqlite` overrides `OLLAMA_MODELS`.** Setting the environment variable alone is ignored if `settings.models` in `%LOCALAPPDATA%\Ollama\db.sqlite` points elsewhere (for example at `Z:\ai_models` instead of `Z:\ai_models\ollama`). Both must point to `Z:\ai_models\ollama`.
- **Hermes's `models_dir()` is hardcoded to `~/AppData/Local/hermes/models`.** There is no `local_runtime.models_dir` config key, and Hermes only scans **top-level `*.gguf` files** inside that directory (ignoring subdirectories except `assets/`). The junction is the only way to relocate it.
- **No cross-volume hardlinks on Windows.** Because the system drive and the models drive are separate volumes, you cannot hardlink from `Z:\ai_models` into `%LOCALAPPDATA%\hermes\models`. A directory junction (`...\hermes\models` -> `Z:\ai_models\hermes`) plus same-volume hardlinks on `Z:` avoids copying tens of gigabytes onto the system drive.
- **Do not hardlink `mmproj*.gguf` into the `hermes\` root.** Hermes treats every top-level `*.gguf` as a standalone chat model in the picker.
- **Ollama bundled multimodal blobs fail in `llama.cpp`.** Blobs that pack vision + text tensors into one file fail `llama.cpp`'s `done_getting_tensors` check (it counts more tensors than the architecture declares) and must be served through Hermes's `Ollama` provider. Text-only Ollama blobs work via hardlink in `llama.cpp` as well.
- **An empty `models\` hides the `Local` provider.** Hermes only surfaces the `Local` (`llamacpp`) row in the model picker when at least one valid `.gguf` is staged there; otherwise **Settings -> Providers -> Local** falls back to the downloadable catalog / Quickstart view.

## See also

- [Using a Mac-formatted USB-C dev drive on Windows](../infrastructure/usbc-dev-drive-on-windows.md), for what else breaks when model files cross machines
