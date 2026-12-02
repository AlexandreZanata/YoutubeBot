# Gemini Game Audio Pipeline (`tools.game_audio`)

Generates and masters complete multi-language game audio bundles using signed-in
Gemini browser sessions over Playwright CDP (no separate TTS API key required):

- **`music_gen` / `derive_sfx`**: Triggers Gemini's `Create music` / `Criar música` tool, downloads the lossless track (`Audio only`), and masters seamless stereo ambient loops (`make_seamless_loop`, `-20 LUFS`) or punchy mono creature/weapon SFX hits (`extract_sfx_burst`, `-14 LUFS`, 48 kHz OGG Vorbis).
- **`read_aloud`**: Sends exact verbatim character dialogue per language (`pt-BR` on CDP `9345`, `en-US` on CDP `9304`), triggers Gemini Read-Aloud (`Ouvir` / `Listen`), captures the emitted `audio/*` blob losslessly via `URL.createObjectURL`, trims silence, applies character voice preset EQ (`explorer_default`), and masters to `-16 LUFS` 48 kHz mono OGG Vorbis.

## Usage

```bash
# Generate + master an entire spec into target assets/audio directory
python3 -m tools.game_audio generate \
  --spec /path/to/origins_audio_spec.json \
  --out /path/to/assets/audio \
  --cache-dir /tmp/tbg-gemini-audio-cache \
  --cdp-en 9304 \
  --cdp-pt 9345

# Validate all OGG files, ffprobe metrics, SHA-256 hashes, and total bundle size
python3 -m tools.game_audio validate \
  --manifest /path/to/assets/audio/manifest.json \
  --max-total-mb 5.0
```

## Safety & Rate Limiting

- Requests wait at least `10.5 s` per CDP profile.
- Google robot checks, CAPTCHAs, or sign-in prompts abort immediately (`GeminiBlockedError`) without attempting automated circumvention.
- Raw Gemini downloads stay in `--cache-dir` so re-mastering iterates instantaneously without re-querying Gemini.
