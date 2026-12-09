# ZONOS3-Mini narration (all channels, owner decision 2026-12-09)

Narration audio for every channel is generated locally by **ZONOS3-Mini**
(GGML/CUDA server in `~/zonos3-mini-lab`, `tools/ytbot/zonos.py`). ChatGPT web and
Gemini now generate only text/scripts and images; neither produces episode audio
any more (the Read-aloud capture in `chat.py` and `gemini.read_aloud` were removed).
Zaflas is the only Brazilian-Portuguese channel; every other channel is English.

## Approved voices (listening test, samples in `~/Downloads/ZONOS3-Mini-Resultados/`)

| Sample | Voice | Profile | Used by |
| --- | --- | --- | --- |
| `01_pt_documentario_cientifico_M` | Thiago (pt-BR M) | `texture.authoritative 1.5`, `mood.clarity 1.0`, `speaking_rate 12` | Zaflas long videos |
| `03_pt_agro_tecnico_M` | Thiago (pt-BR M) | `delivery.conversational 1.0` | Zaflas Shorts |
| `05_en_documentario_historico_M` | Thaddeus (en-US M) | `texture.authoritative 1.5`, `speaking_rate 12` | Sepia Atlas, Bathylora (documentary profile) |

Every other English channel uses Thaddeus with neutral delivery. Profiles live in
`zonos.profile_for_channel(slug, kind=...)`; voice ids are the server's default
speakers (`GET /v2/speakers`).

## Running

```bash
~/zonos3-mini-lab/start-server.sh          # GGUF studio/API on 127.0.0.1:1919
python3 -m tools.ytbot batch ...            # narration calls POST /v2/generate per chunk
~/zonos3-mini-lab/stop-server.sh
```

`$ZONOS3_BASE_URL` overrides the server URL (default `http://127.0.0.1:1919`). If
the server is unreachable, generation stops with `ZonosUnavailable` and the start
command — there is deliberately **no web-audio fallback**. Generation is offline
once the server runs; each request carries `speaker_mode: "embedding"` (required
for raw-space controls), a stable per-chunk seed, and sentence-based chunks
(~600 chars). Output is `narration.aac` plus a `narration-zonos.json` sidecar.
No post-speedup is applied in the narration step; documentary channels keep their
mandatory downstream `0.9x` render.

Measured on this machine (RTX 4060 Laptop, 8 GB): ~30 min of narration in ~6 min
of GPU time (RTF ≈ 0.19×), server RSS ≈ 0.8–1.0 GB; one 7.1 GB total-VRAM spike
was observed, so close other GPU apps during large batches.
