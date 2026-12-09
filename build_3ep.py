#!/usr/bin/env python3
"""Assemble a 3-episode vertical AI micro-drama from generated shots.

Reference production: "The Landlady's Ledger" (Chroma Awards Season 2,
ReelShort Micro-Drama category). The build is table-driven: SEQ lists
every card and shot with its duration, voice-over clip, and subtitle
line. Subtitle timings are derived from the table, so cues always match
measured segment boundaries.

Expected asset layout (configurable below):

    assets/
      clips/   generated shot clips, named *<shot-id>*.mp4
      vo/      voice-over mp3s, named <line-id>.mp3
      bgm.mp3  background music bed

Usage:
    python3 build_3ep.py            # build ./output.mp4
    ASSETS_DIR=/path/to/assets python3 build_3ep.py

After assembly, master loudness with loudnorm_2pass.sh and run
frame_qc.py on the result before delivery.
"""

import glob
import os
import subprocess
import sys

# --------------------------------------------------------------------------
# Configuration (override via environment variables)
# --------------------------------------------------------------------------
ASSETS_DIR = os.environ.get("ASSETS_DIR", "assets")
CLIPS_DIR = os.path.join(ASSETS_DIR, "clips")
VO_DIR = os.path.join(ASSETS_DIR, "vo")
BGM_PATH = os.environ.get("BGM_PATH", os.path.join(ASSETS_DIR, "bgm.mp3"))
FONT_CJK = os.environ.get(
    "FONT_CJK", "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
)
FONT_LATIN = os.environ.get(
    "FONT_LATIN", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
)
WORK_DIR = os.environ.get("WORK_DIR", "build")
OUTPUT = os.environ.get("OUTPUT", "output.mp4")
WIDTH, HEIGHT, FPS = 720, 1280, 24

# --------------------------------------------------------------------------
# Shot table: (kind, duration_s, clip_id, vo_id, subtitle, style)
#   kind: "card" (drawtext title card) or "shot" (generated clip)
#   style: "Default" dialogue cue, "Title" centred end-title, "card"
# --------------------------------------------------------------------------
SEQ = [
    ("card", 3.0, None, None, "THE LANDLADY'S LEDGER", "card"),
    ("card", 2.5, None, None, "EPISODE 1 · 86 YUAN", "card"),
    ("shot", 5, "shot01", "s01-lin", "I'll sign the divorce.", "Default"),
    ("shot", 8, "shot02", "s02-mil",
     "Eighty-six yuan for groceries? Living off my son and you can't even budget!", "Default"),
    ("shot", 8, "shotn1", "n1-mil",
     "Time is worthless for someone who doesn't work.", "Default"),
    ("shot", 8, "shotn2", None, "She kept every receipt. For three years.", "Default"),
    ("shot", 8, "shot03", "s03-gu",
     "A hundred thousand yuan. Severance for the three years I fed you. Don't make a scene.", "Default"),
    ("shot", 9, "shot04", "s04-xu",
     "Zhi, Yanzhou's startup is stressful. He needs a partner, not a full-time maid.", "Default"),
    ("shot", 9, "shot05", "s05-lin",
     'A full-time maid? You\'ve been awfully punctual paying rent to "Landlady Lin."', "Default"),
    ("shot", 9, "shot06", "s06-gu",
     "Why bring up Ms. Lin? She owns my office and Man's apartment—nothing to do with you.", "Default"),
    ("shot", 8, "shotn3", None, "Three years earlier.", "Default"),
    ("shot", 10, "shot07", None, None, None),
    ("card", 2.5, None, None, "Whose name is on the deed?", "card"),
    ("card", 2.5, None, None, "EPISODE 2 · LANDLADY LIN", "card"),
    ("shot", 8, "shot08", "s08-lin",
     "First deed: the marital home we've lived in for three years.", "Default"),
    ("shot", 11, "shot09", "s09-lin",
     "Second: your office building. Third: Miss Xu's riverview apartment. All bought in full before we married.", "Default"),
    ("shot", 9, "shotn4", "n4-manager",
     "Morning, Ms. Lin. The whole building's rent is in.", "Default"),
    ("shot", 8, "shot10", "s10-gu", "...Landlady Lin is YOU?!", "Default"),
    ("shot", 10, "shotn5", "n5-lin",
     "Rent: 162,000. Allowance: 120,000. Every yuan came back to me.", "Default"),
    ("shot", 11, "shot11", "s11-lin",
     "Three years of rent flowed straight back to me. Who's feeding whom? By the way, Miss Xu's lease expires tonight.", "Default"),
    ("shot", 9, "shotn6", "n6-xu",
     "Yanzhou, the landlord won't renew—she's evicting me tonight!", "Default"),
    ("shot", 7, "shotn7", None, None, None),
    ("card", 2.5, None, None, "Will she take him back?", "card"),
    ("card", 2.5, None, None, "EPISODE 3 · SETTLED IN FULL", "card"),
    ("shot", 9, "shot12", "s12-gu",
     "Zhi, I was wrong! I cut ties with Xu Man—let's remarry, please?", "Default"),
    ("shot", 10, "shotn8", "n8-lin",
     "62,000—on our joint account. Half of that is mine. You owe me 31,000.", "Default"),
    ("shot", 9, "shot13", "s13-lin",
     "Remarriage is off the table. Here's your office lease renewal—read carefully before signing.", "Default"),
    ("shot", 9, "shot14", "s14-lin",
     "You can renew, with a thirty percent rent hike. Mr. Gu, business is business.", "Default"),
    ("shot", 8, "shotn9", None, None, None),
    ("shot", 9, "shotn10", "n10-lin",
     "First booking: 580 yuan. Business is business.", "Default"),
    ("shot", 8, "shotn11", None, None, None),
    ("shot", 12, "shot15", None, "Love is optional. Equity is forever.", "Title"),
    ("card", 3.0, None, None, "THE LANDLADY'S LEDGER — End of Season 1", "card"),
]

# Per-shot video-filter overrides. Generated prop text is unreliable, so
# two shots get post fixes:
#   shot08  - crop away duplicated gibberish deed text, overlay clean text
#   shotn8  - box-blur a receipt that showed a brand name + wrong amount
#   shotn11 - overlay the ledger's final word (generated handwriting)
FILTER_OVERRIDES = {
    "shot08": (
        "crop=iw*0.60:ih*0.66:0:0,"
        "scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},"
        "trim=duration={dur},setpts=PTS-STARTPTS,"
        "drawtext=fontfile={font_cjk}:text='产权人：林栀':fontsize=46:fontcolor=white:"
        "borderw=3:bordercolor=black@0.7:x=(w-text_w)/2:y=h*0.70:"
        "box=1:boxcolor=black@0.35:boxborderw=14"
    ),
    "shotn8": (
        "scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},"
        "trim=duration={dur},setpts=PTS-STARTPTS,split[a][b];"
        "[b]crop=468:512:252:704,boxblur=12:2[blur];[a][blur]overlay=252:704"
    ),
    "shotn11": (
        "scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},"
        "trim=duration={dur},setpts=PTS-STARTPTS,"
        "drawtext=fontfile={font_cjk}:text='结清':fontsize=64:fontcolor=white:"
        "borderw=3:bordercolor=black@0.7:x=(w-text_w)/2:y=h*0.72:"
        "box=1:boxcolor=black@0.35:boxborderw=16:enable='gte(t,5.5)'"
    ),
}

ASS_HEADER = """[Script Info]
Title: The Landlady's Ledger Episodes 1-3
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,44,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,3,1,2,36,36,120,1
Style: Title,Arial,54,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,3,1,5,36,36,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def ts(seconds: float) -> str:
    """Format seconds as an ASS timestamp H:MM:SS.cc."""
    return f"{int(seconds // 3600)}:{int(seconds % 3600 // 60):02d}:{seconds % 60:05.2f}"


def run(cmd):
    subprocess.run(cmd, check=True)


def build_segment(index, kind, dur, clip_id, vo_id, sub, seg_path):
    if kind == "card":
        # textfile= avoids drawtext quoting pitfalls with apostrophes.
        text_path = seg_path + ".txt"
        with open(text_path, "w", encoding="utf-8") as fh:
            fh.write(sub)
        vf = (
            f"drawtext=fontfile={FONT_LATIN}:textfile={text_path}:fontsize=40:"
            "fontcolor=white:x=(w-text_w)/2:y=(h-text_h)/2"
        )
        run([
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", f"color=c=black:s={WIDTH}x{HEIGHT}:r={FPS}:d={dur}",
            "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
            "-vf", vf, "-c:v", "libx264", "-crf", "18", "-preset", "medium",
            "-c:a", "aac", "-b:a", "160k", "-t", str(dur), seg_path,
        ])
        return

    matches = glob.glob(os.path.join(CLIPS_DIR, f"*{clip_id}*.mp4"))
    if not matches:
        sys.exit(f"No clip found for {clip_id} in {CLIPS_DIR}")
    clip = matches[0]

    template = FILTER_OVERRIDES.get(
        clip_id,
        "scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},"
        "trim=duration={dur},setpts=PTS-STARTPTS",
    )
    vf = template.format(w=WIDTH, h=HEIGHT, fps=FPS, dur=dur, font_cjk=FONT_CJK)

    if vo_id:
        # Voice-over enters 0.4 s after the shot starts.
        fc = f"[0:v]{vf}[v];[1:a]adelay=400|400,apad,atrim=duration={dur}[a]"
        inputs = ["-i", clip, "-i", os.path.join(VO_DIR, f"{vo_id}.mp3")]
    else:
        fc = f"[0:v]{vf}[v];[1:a]atrim=duration={dur}[a]"
        inputs = ["-i", clip, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]

    run([
        "ffmpeg", "-y", "-v", "error", *inputs,
        "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-crf", "18", "-preset", "medium",
        "-c:a", "aac", "-b:a", "160k", "-t", str(dur), seg_path,
    ])


def main():
    seg_dir = os.path.join(WORK_DIR, "segments")
    os.makedirs(seg_dir, exist_ok=True)

    subs, segments, t = [], [], 0.0
    for i, (kind, dur, clip_id, vo_id, sub, style) in enumerate(SEQ):
        seg = os.path.join(seg_dir, f"seg{i:02d}.mp4")
        build_segment(i, kind, dur, clip_id, vo_id, sub, seg)
        segments.append(seg)
        if sub and style in ("Default", "Title"):
            if style == "Title":
                start, end = t + dur - 4.0, t + dur - 0.3
            else:
                start, end = t + 0.4, t + dur - 0.3
            subs.append(f"Dialogue: 0,{ts(start)},{ts(end)},{style},,0,0,0,,{sub}")
        print(i, kind, clip_id or sub, "t=", round(t, 1))
        t += dur
    print("TOTAL", t)

    ass_path = os.path.join(WORK_DIR, "subtitles.ass")
    with open(ass_path, "w", encoding="utf-8") as fh:
        fh.write(ASS_HEADER + "\n".join(subs) + "\n")

    # Join with the concat *filter* after normalising every segment.
    # The concat demuxer (-c copy) corrupts audio when segments mix AAC
    # channel layouts / sample rates; per-segment aresample avoids that.
    joined = os.path.join(seg_dir, "joined.mp4")
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for seg in segments:
        cmd += ["-i", seg]
    fc = ""
    for i in range(len(segments)):
        fc += (
            f"[{i}:v]scale={WIDTH}:{HEIGHT},fps={FPS},setpts=PTS-STARTPTS[v{i}];"
            f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS[a{i}];"
        )
    fc += "".join(f"[v{i}][a{i}]" for i in range(len(segments)))
    fc += f"concat=n={len(segments)}:v=1:a=1[v][a]"
    cmd += [
        "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-crf", "18", "-preset", "medium",
        "-c:a", "aac", "-b:a", "160k", joined,
    ]
    run(cmd)

    # Burn subtitles, mix BGM under dialogue, fade out. Loudness is
    # mastered afterwards with loudnorm_2pass.sh (linear two-pass).
    fc = (
        f"[0:v]ass={ass_path},fade=t=out:st={t - 1.5}:d=1.5[v];"
        f"[1:a]volume=0.10,afade=t=in:st=0:d=2,afade=t=out:st={t - 5}:d=5[bgm];"
        "[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=0[a]"
    )
    run([
        "ffmpeg", "-y", "-v", "error", "-i", joined,
        "-stream_loop", "-1", "-i", BGM_PATH,
        "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-crf", "18", "-preset", "medium",
        "-c:a", "aac", "-b:a", "192k", "-t", str(t), OUTPUT,
    ])
    print("OUT", OUTPUT)


if __name__ == "__main__":
    main()
