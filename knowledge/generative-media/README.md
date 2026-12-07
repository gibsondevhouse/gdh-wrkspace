# knowledge/generative-media/

Image, video and audio generation on your own hardware.

## Belongs here

- ComfyUI: workflows, custom node development, the V3 API, debugging and packaging.
- Blender pipelines.
- Local model layouts and which models fit which GPU.
- Prompting and workflow design for generation.

## Does not belong here

- Anything naming one of your own projects, a client, or a private host. Pattern here, instance in `private/projects/`.
- Notes about a person. Those go in `private/people/`.

## Documents

- [Shared local models layout (Ollama, LM Studio, Hermes)](local-models-shared-layout.md) — Store GGUF weights once on a models drive and share them across three runtimes with NTFS hardlinks and a junction.

## Adding a document

```
python tools/new.py guide generative-media "<Title>"
```

Kinds: `guide`, `standard`, `checklist`, `runbook`, `reference`. See `docs/conventions.md`.
