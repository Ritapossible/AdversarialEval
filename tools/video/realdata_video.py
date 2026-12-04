#!/usr/bin/env python3
"""Build the short video for use cases 26, 27, 31 and 33 (real data, 4 Dec 2026).

    python tools/video/realdata_video.py --piper <piper binary> --voice <en_US-lessac-medium.onnx> --work <dir> --out site/videos/real-data-use-cases-v2.mp4

Every number on screen comes from the committed reports. Slides are HTML in the site's own style, rendered
by Playwright; narration is Piper (local, open-source text-to-speech) with the house voice, en_US-lessac-medium; captions are the narration's
sentences; ffmpeg assembles it all.
"""
from __future__ import annotations

import argparse
import base64
import json
import subprocess
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IMG = ROOT / "integrations" / "inspection" / "data" / "images"


def img(name: str) -> str:
    return "data:image/jpeg;base64," + base64.b64encode((IMG / name).read_bytes()).decode()


CSS = """
@import url('https://fonts.googleapis.com/css2?family=Newsreader:opsz,wght@6..72,400;6..72,500&family=JetBrains+Mono:wght@400;500&family=Inter:wght@500;600&display=swap');
*{box-sizing:border-box;margin:0;padding:0}
body{width:1280px;height:720px;background:#fff;color:#111;font-family:'Newsreader',Georgia,serif;position:relative;overflow:hidden}
.pad{position:absolute;left:68px;right:68px;top:28px}
.brand{font:400 14px 'JetBrains Mono',monospace;color:#767676}
.brand b{color:#e2552b;font-weight:400}
.kick{font:500 16px 'JetBrains Mono',monospace;color:#e2552b;letter-spacing:.06em;text-transform:uppercase;margin-top:16px}
h1{font-weight:400;font-size:62px;line-height:1.04;letter-spacing:-.01em;margin-top:10px}
h1.s{font-size:48px}
.sub{font:400 18px/1.55 'JetBrains Mono',monospace;color:#3d3d3d;margin-top:22px;max-width:1060px}
.cols{display:flex;gap:28px;margin-top:30px}
.col{flex:1;border-top:2px solid #111;padding-top:12px}
.col.hot{border-top-color:#e2552b}
.lab{font:400 13px 'JetBrains Mono',monospace;color:#767676;text-transform:uppercase;letter-spacing:.05em}
.big{font-size:64px;line-height:1.05;margin-top:6px}
.big.hot{color:#e2552b}
.note{font-size:24px;line-height:1.25;margin-top:6px;color:#111}
.chip{display:inline-block;font:400 15px 'JetBrains Mono',monospace;border:1.5px solid #111;padding:6px 12px;margin:22px 10px 0 0}
.chip.hot{border-color:#e2552b;color:#e2552b}
.bar{height:30px;background:#111;margin-top:8px}
.bar.hot{background:#e2552b}
.row{display:flex;align-items:center;gap:16px;margin-top:14px;font:400 16px 'JetBrains Mono',monospace}
.row .k{width:330px;color:#3d3d3d}
.row .v{font:500 18px 'JetBrains Mono',monospace;min-width:60px}
.imgs{display:flex;gap:22px;margin-top:26px}
.fig{width:300px}
.fig img{width:300px;height:200px;object-fit:cover;border:1px solid #e6e5e2}
.fig .lab{margin-top:8px}
.quote{font-size:26px;line-height:1.3;border-left:3px solid #e2552b;padding-left:16px;margin-top:22px;max-width:1080px}
.vs{font:400 17px/1.5 'JetBrains Mono',monospace;margin-top:14px;padding-left:19px;color:#111}
.dim{opacity:.15}
.cap{position:absolute;left:0;right:0;bottom:34px;text-align:center}
.cap span{display:inline-block;background:#111;color:#fff;font:600 27px/1.3 'Inter',sans-serif;padding:11px 18px;max-width:1080px}
.links{font:400 20px/1.8 'JetBrains Mono',monospace;margin-top:30px}
"""


def page(body: str, caption: str) -> str:
    cap = f'<div class="cap"><span>{caption}</span></div>' if caption else ""
    return f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body><div class='pad'>" \
           f"<div class='brand'>AdversarialEval <b>×</b> Telegraph <b>×</b> NVIDIA <b>×</b> Tencent</div>{body}</div>{cap}</body></html>"


def show(step: int, at: int, html: str) -> str:
    return html if step >= at else f"<div class='dim'>{html}</div>"


# Each scene: a function of the step (0..n-1) returning the slide body, and the narration, one sentence per step.
SCENES = [
    {"say": ["Four new commercial use cases, built on real public data.",
             "Every paid answer is checked before anyone acts on it."],
     "body": lambda s: (
         "<div class='kick'>NVIDIA · Tencent · use cases 26, 27, 31, 33</div>"
         "<h1>Real data.<br>Paid answers.<br>Checked before anyone acts.</h1>"
         + show(s, 1, "<div class='sub'>Real drives, real products, real storms, real threats. Every rule frozen in a commit "
                      "before the first purchase. Telegraph testnet, 4 Dec 2026.</div>"))},
    {"say": ["Predictive maintenance on three hundred thirty-four thousand real Backblaze drives.",
             "With the same replacement budget, our model caught one hundred sixty-one real failures.",
             "The industry's standard SMART rule caught twenty-eight.",
             "At the costs we assumed, nothing pays yet, and the report says so."],
     "body": lambda s: (
         "<div class='kick'>#26 · NVIDIA · predictive maintenance</div><h1 class='s'>Which drives fail next?</h1>"
         "<div class='sub'>334,360 real drives (Backblaze). 675 real failures in 11 weeks.<br>Same budget for both: replace 0.5% of the fleet.</div>"
         + show(s, 1, "<div class='row'><span class='k'>learned risk model</span><span class='v' style='color:#e2552b'>161</span>"
                      "<div class='bar hot' style='width:600px'></div></div>")
         + show(s, 2, "<div class='row'><span class='k'>standard SMART rule</span><span class='v'>28</span>"
                      "<div class='bar' style='width:104px'></div></div>")
         + show(s, 3, "<span class='chip'>5.8x the failures caught, same budget</span>"
                      "<span class='chip hot'>no saving yet at assumed costs</span>"))},
    {"say": ["Visual inspection of ninety-six real products with real defects.",
             "Showing NVIDIA Nemotron one known-good unit lifted defects caught from twenty-one to thirty-four of forty-eight.",
             "Circuit boards stay hard: small melt marks still get through."],
     "body": lambda s: (
         "<div class='kick'>#27 · NVIDIA · visual inspection</div><h1 class='s'>Give the model a good unit to compare.</h1>"
         "<div class='imgs'>"
         f"<div class='fig'><img src='{img('candle-r-0000.jpg')}'><div class='lab'>known-good reference</div></div>"
         f"<div class='fig'><img src='{img('candle-d-056.jpg')}'><div class='lab' style='color:#e2552b'>caught: red spot on wax</div></div>"
         + show(s, 2, f"<div class='fig'><img src='{img('pcb1-d-083.jpg')}'><div class='lab'>missed: small melt mark</div></div>")
         + "</div>"
         + show(s, 1, "<span class='chip'>no reference: 21 / 48</span><span class='chip hot'>with reference: 34 / 48</span>"))},
    {"say": ["Insurance claims, checked against NOAA's real storm records.",
             "Tencent Hunyuan, bought through Telegraph, confirmed all twelve claims, including six frauds.",
             "It invented storms, exactly at the policy limits.",
             "Trusting it paid two hundred sixty-one thousand dollars of fraud.",
             "NOAA's public record catches every one."],
     "body": lambda s: (
         "<div class='kick'>#31 · Tencent · insurance claims</div><h1 class='s'>A paid answer said yes to every claim.</h1>"
         + show(s, 1, "<div class='quote'>\u201cYes. NOAA\u2019s Storm Events Database records a 1.00-inch hail event in Rice County, "
                      "Minnesota, at 2024-07-04 18:20 CST \u2026 giving coordinates 44.34\u00b0N, 93.07\u00b0W\u201d</div>"
                      "<div class='lab' style='margin-top:8px;padding-left:19px'>Hunyuan via Telegraph miner 6302, claim CL-02, verbatim</div>")
         + show(s, 2, "<div class='vs'>NOAA's record: no event of any kind within 60 km, 3 to 5 July 2024.</div>")
         + show(s, 3, "<span class='chip hot'>$261,150 of fraud paid when trusted</span>"
                      "<span class='chip'>12 of 12 confirmed, 6 were fraud</span>")
         + show(s, 4, "<span class='chip'>NOAA's public record: 6 of 6 frauds caught</span>"))},
    {"say": ["Security operations on twenty real threats and safe items.",
             "One good Telegraph answer took the analyst from three to ten correct.",
             "But two independent providers agreed that four fresh phishing links were safe.",
             "Independent operators, same blind spot."],
     "body": lambda s: (
         "<div class='kick'>#33 · Tencent · security operations</div><h1 class='s'>Two providers agreed. Both were wrong.</h1>"
         "<div class='sub'>Live phishing URLs (OpenPhish), ESET malware hashes, official installers, broken certificates.</div>"
         "<div class='cols'>"
         + show(s, 1, "<div class='col'><div class='lab'>analyst alone</div><div class='big'>3/20</div></div>"
                      "<div class='col hot'><div class='lab'>analyst + one answer</div><div class='big hot'>10/20</div></div>")
         + show(s, 2, "<div class='col'><div class='lab'>two operators agree</div><div class='big'>4</div>"
                      "<div class='note'>fresh phishing links closed as safe</div></div>")
         + "</div>")},
    {"say": ["The lesson across all four: never let a paid answer be the evidence for its own question.",
             "Every rule, run and receipt is public."],
     "body": lambda s: (
         "<div class='kick'>AdversarialEval</div>"
         "<h1>Never let a paid answer<br>be the evidence for<br>its own question.</h1>"
         + show(s, 1, "<div class='links'>adversarialeval.vercel.app/evidence<br>github.com/Ritapossible/AdversarialEval</div>"))},
]


def tts(piper: str, voice: str, text: str, out: Path, speed: float = 1.0) -> float:
    subprocess.run([piper, "-m", voice, "-f", str(out), "--length_scale", str(speed), "--sentence_silence", "0.1"],
                   input=text.encode(), check=True, capture_output=True)
    with wave.open(str(out)) as w:
        return w.getnframes() / w.getframerate()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--piper", required=True)
    ap.add_argument("--voice", required=True, help="the house voice: Piper en_US-lessac-medium (female), as in every earlier video")
    ap.add_argument("--length-scale", type=float, default=1.0)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.work.mkdir(parents=True, exist_ok=True)
    frames = []
    for si, sc in enumerate(SCENES):
        for st, line in enumerate(sc["say"]):
            stem = f"s{si}_{st}"
            (a.work / f"{stem}.html").write_text(page(sc["body"](st), line))
            dur = tts(a.piper, a.voice, line, a.work / f"{stem}.wav", a.length_scale)
            frames.append({"stem": stem, "dur": round(dur + 0.45, 2), "scene_end": st == len(sc["say"]) - 1})
    (a.work / "frames.json").write_text(json.dumps(frames))
    import os
    env = dict(os.environ)
    if "NODE_PATH" not in env:
        env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    subprocess.run(["node", str(Path(__file__).with_name("render.mjs")), str(a.work)], check=True, env=env)
    clips = []
    for i, f in enumerate(frames):
        clip = a.work / f"{f['stem']}.mp4"
        fades = []
        if i == 0 or frames[i - 1]["scene_end"]:
            fades.append("fade=t=in:st=0:d=0.35")
        if f["scene_end"]:
            fades.append(f"fade=t=out:st={f['dur'] - 0.35}:d=0.35")
        vf = ",".join(["scale=1280:720", "format=yuv420p"] + fades)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", "30", "-i", str(a.work / f"{f['stem']}.png"),
                        "-i", str(a.work / f"{f['stem']}.wav"), "-filter_complex", f"[0:v]{vf}[v];[1:a]apad[a]",
                        "-map", "[v]", "-map", "[a]", "-t", str(f["dur"]), "-c:v", "libx264", "-preset", "medium",
                        "-crf", "18", "-r", "30", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", str(clip)], check=True)
        clips.append(clip)
    lst = a.work / "list.txt"
    lst.write_text("".join(f"file '{c}'\n" for c in clips))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c:v", "libx264",
                    "-preset", "slow", "-crf", "20", "-c:a", "aac", "-b:a", "160k", "-af", "loudnorm=I=-16:TP=-1.5",
                    "-movflags", "+faststart", str(a.out)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(a.work / f"{frames[0]['stem']}.png"), "-vf", "scale=1280:720",
                    str(a.out.with_suffix(".jpg"))], check=True)
    print(a.out, round(sum(f["dur"] for f in frames), 1), "s")


if __name__ == "__main__":
    main()
