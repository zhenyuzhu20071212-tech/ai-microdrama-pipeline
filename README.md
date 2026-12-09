# AI Micro-Drama Pipeline — "The Landlady's Ledger"

A complete, reproducible pipeline for producing a vertical AI micro-drama
series: script package → character reference stills → generated shots →
AI voice-over → timed subtitles → ffmpeg assembly → loudness mastering →
frame-based QC. The reference production, **The Landlady's Ledger**
（房产证全职太太）, is a 3-episode AI micro-drama submitted to the
**Chroma Awards Season 2** (ReelShort Micro-Drama category).

- Watch: https://youtu.be/pBYFO62-bbk
- Chroma Awards entry: https://submit.chromaawards.com/watch/aeb0ce1d-e44a-4891-b69f-4afb0cab7759

## The production

| Episode | Title | Runtime | Ending hook |
|---|---|---|---|
| 1 | 86 Yuan | ~90 s | "Whose name is on the deed?" |
| 2 | Landlady Lin | ~78 s | "Will she take him back?" |
| 3 | Settled in Full | ~80 s | Ledger closed, lamp off — "Love is optional. Equity is forever." |

Total runtime 4:07 (247.6 s), 720×1280 (9:16), 24 fps, Chinese dialogue
with burned-in English subtitles, mastered to −16.3 LUFS / −1.3 dBTP.

Story: belittled as a freeloading housewife over an 86-yuan grocery
receipt, Lin Zhi turns her divorce negotiation into a boardroom reckoning
when she reveals she secretly owns her husband's marital home, his office
building, and his mistress's apartment — and that three years of rent
(282,000 yuan) flowed straight back to her.

## Pipeline

1. **Script package** — a shot-by-shot script (15 core shots) with
   per-shot image/video prompts, dialogue, and English subtitle lines.
   Numbers in dialogue are locked to a canonical ledger before any
   generation (see the companion repo `ai-novel-workflow`).
2. **Character reference stills** — one reference portrait per character
   (4 characters), reused as the visual anchor for every generated shot
   to keep faces, wardrobe, and hair consistent across 26 shots.
3. **Shot generation** — 26 vertical clips (15 core + 11 expansion shots
   added when the category required ≥3 episodes), each frame-checked at
   3 s and 7 s against the coverage map before assembly.
4. **AI voice-over** — 19 dialogue lines across 4 character voices
   (+1 one-line supporting voice), placed 0.4 s after each shot start.
5. **Subtitle timing** — cues generated from the shot table into an ASS
   file (white bold, bottom-centred, title style for end cards), so
   timing is derived from measured segment boundaries, never typed by
   hand. See `subtitles-sample.ass`.
6. **Assembly** (`build_3ep.py`) — per-segment trim/scale to 720×1280,
   episode title and cliffhanger cards rendered with drawtext, prop-text
   overlays where generated text was unreliable, filter-based concat
   (the concat demuxer corrupts mixed AAC channel layouts — segments are
   normalised to 48 kHz stereo and joined with the concat filter),
   subtitles burned in, BGM mixed under dialogue.
7. **Loudness mastering** (`loudnorm_2pass.sh`) — two-pass loudnorm:
   measure with `print_format=json`, then apply linear normalization to
   −16 LUFS / −1.5 dBTP. Single-pass dynamic loudnorm pumps audibly on
   dialogue-heavy mixes; the linear second pass does not.
8. **Frame-based QC** (`frame_qc.py`) — frames sampled at every shot
   switch and episode boundary of the *final encode* and inspected for
   subtitle numbers, overlays, logos, and readable gibberish text.

## QC catches worth knowing

- A generated jewelry-receipt close-up contained a legible luxury-brand
  name and a wrong amount ($12,450 vs. the scripted 62,000 yuan). The
  receipt region was box-blurred in post; brand and figures are
  unreadable in the shipped cut.
- The first end card overflowed the 720 px width (long title + apostrophe
  broke drawtext quoting). Rebuilt as two lines via `textfile=`.
- A generated property-deed close-up had duplicated gibberish cover text;
  the shot was cropped and a clean "产权人：林栀" (Owner: Lin Zhi)
  overlay composited instead.
- Subtitle numbers were verified against the story ledger in the final
  frames: 86 / 100,000 / 282,000 = 162,000 + 120,000 / 62,000 → 31,000 /
  +30% rent / first booking 580.

## Tech stack

- AI image/video generation with character-reference conditioning
- AI text-to-speech (4 character voices)
- Python 3 + ffmpeg (libx264, ASS subtitles via libass, loudnorm)
- Music: "Winter Days" by FSM Team, CC BY 4.0 (attributed in the
  video description and submission notes)

## How to run

```bash
# 1. Assemble the 3-episode cut (expects clips/, vo/, and a BGM file;
#    paths are configured at the top of the script)
python3 build_3ep.py

# 2. Master loudness (two-pass, linear)
./loudnorm_2pass.sh output.mp4 mastered.mp4

# 3. Extract QC frames at shot switches / episode boundaries
python3 frame_qc.py mastered.mp4 --times 1 4 8 15 22 30 89 95 133 185 231 246
```

## Files

- `build_3ep.py` — full assembly: shot table, cards, overlays, subtitle
  generation, BGM mix
- `loudnorm_2pass.sh` — reusable two-pass loudness mastering
- `frame_qc.py` — timestamped frame extraction for visual QC
- `subtitles-sample.ass` — first cues of the shipped subtitle file

## License

MIT — see `LICENSE`. The film itself and its generated assets are
© the author; the pipeline code is free to reuse.
