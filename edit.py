"""Build a 30-second interview from a local Muse take."""

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FF = imageio_ffmpeg.get_ffmpeg_exe()
RATE = 24000
WORK = Path("local")


def audio(path, rate=RATE):
    raw = subprocess.check_output(
        [
            FF,
            "-v",
            "error",
            "-i",
            str(path),
            "-vn",
            "-ar",
            str(rate),
            "-ac",
            "1",
            "-f",
            "f32le",
            "-",
        ]
    )
    return np.frombuffer(raw, dtype="<f4")


def transcribe(source, dest):
    from faster_whisper import WhisperModel

    model = WhisperModel(
        os.getenv("WHISPER_MODEL", "base"), device="cpu", compute_type="int8"
    )
    segments, _ = model.transcribe(
        audio(source, 16000), language="zh", word_timestamps=True
    )
    cues = []
    for segment in segments:
        words = segment.words
        print(" ".join(f"{w.start:.2f} {w.word}" for w in words))
        while words:
            count = 1
            while (
                count < len(words)
                and len("".join(w.word for w in words[: count + 1])) <= 12
            ):
                count += 1
            cues.append(
                [
                    words[0].start,
                    words[count - 1].end,
                    "".join(w.word for w in words[:count]),
                ]
            )
            words = words[count:]
    draft = dict(title="请填写标题", smile=22, cuts=[], cues=cues)
    with dest.open("x") as f:
        json.dump(draft, f, ensure_ascii=False, indent=2)


def render(source, config, output, music, beat):
    voice = audio(source)
    duration = imageio_ffmpeg.count_frames_and_secs(str(source))[1]
    smile = config["smile"]
    if not 0 < smile < duration or duration - smile < 1:
        raise ValueError("请核对原片笑容起点，末尾至少保留一秒动态画面")
    args = [FF, "-v", "error", "-n", "-i", str(source)]
    filters, parts = [], []
    start = 0
    for end, resume in [*config["cuts"], [smile, smile]]:
        if not start < end <= resume <= smile:
            raise ValueError("剪除区间必须按原片时间排列且不重叠")
        part = voice[round(start * RATE) : round(end * RATE)].copy()
        fade = min(240, len(part) // 2)
        if fade:
            part[:fade] *= np.linspace(0, 1, fade)
            part[-fade:] *= np.linspace(1, 0, fade)
        filters.append(
            f"[0:v]trim=start={start}:end={end},setpts=PTS-STARTPTS,fps=24[p{len(parts)}]"
        )
        parts.append(part)
        start = resume
    dialogue = np.concatenate(parts)
    cue = len(dialogue) / RATE
    if (
        not 0 < cue < 30
        or abs(cue - (smile - sum(b - a for a, b in config["cuts"]))) > 0.05
    ):
        raise ValueError("请核对对白时长和音轨")
    stretch = (30 - cue) / (duration - smile)
    if stretch < 0.999:
        raise ValueError("尾段过长，请检查原片时长或缩短对白空白")
    filters.append(
        f"[0:v]trim=start={smile},setpts={stretch}*(PTS-STARTPTS),fps=24[tail]"
    )
    labels = "".join(f"[p{i}]" for i in range(len(parts)))
    filters.append(
        f"{labels}[tail]concat=n={len(parts) + 1}:v=1:a=0,scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,setsar=1,tpad=stop_mode=clone:stop_duration=0.25[v0]"
    )
    mix = np.zeros(30 * RATE)
    mix[: len(dialogue)] = dialogue * (0.8 / max(0.01, abs(dialogue).max()))
    if music:
        bg = audio(music)
        offset = round((beat - cue) * RATE)
        if offset < 0 or offset + len(mix) > len(bg):
            raise ValueError("配乐需在高潮前后留够时长，请调整 --beat 或更换音频")
        bed = bg[offset : offset + len(mix)]
        gain = np.interp(
            np.arange(len(mix)) / RATE,
            [0, 0.6, cue - 0.3, cue + 0.45, 29.3, 30],
            [0, 0.085, 0.11, 0.6, 0.55, 0],
        )
        mix += bed * gain / max(0.01, abs(bed).max())
    cues = [[0, 30, config["title"]], *config["cues"]]
    with tempfile.TemporaryDirectory() as tmp:
        for i, (left, right, line) in enumerate(cues):
            if not 0 <= left < right <= 30:
                raise ValueError(line)
            im = Image.new("RGBA", (720, 1280))
            face = "Hiragino Sans GB.ttc" if i else "Supplemental/Songti.ttc"
            font = ImageFont.truetype("/System/Library/Fonts/" + face, 45 if i else 59)
            if max(font.getlength(row) for row in line.splitlines()) > 674:
                raise ValueError("字幕太长，请分行：" + line)
            ImageDraw.Draw(im).multiline_text(
                (360, 930 if i else 133),
                line,
                font=font,
                anchor="mm",
                align="center",
                spacing=10,
                fill="#ffe1ae" if i == 1 else "#fffaf2",
                stroke_width=2,
                stroke_fill="#392118",
            )
            path = Path(tmp) / f"{i}.png"
            im.save(path)
            args += ["-i", str(path)]
            filters.append(
                f"[v{i}][{i + 1}:v]overlay=enable='gte(t,{left})*lt(t,{right})'[v{i + 1}]"
            )
        args += [
            "-f",
            "f32le",
            "-ar",
            str(RATE),
            "-ac",
            "1",
            "-i",
            "pipe:0",
            "-filter_complex",
            ";".join(filters),
            "-map",
            f"[v{len(cues)}]",
            "-map",
            f"{len(cues) + 1}:a",
            "-t",
            "30",
            "-c:v",
            "libx264",
            "-crf",
            "16",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-movflags",
            "+faststart",
            str(output),
        ]
        subprocess.run(
            args, input=mix.clip(-0.97, 0.97).astype("<f4").tobytes(), check=True
        )
    frames, seconds = imageio_ffmpeg.count_frames_and_secs(str(output))
    if (
        frames != 720
        or abs(seconds - 30) > 0.05
        or abs(len(audio(output)) / RATE - 30) > 0.06
    ):
        raise RuntimeError("输出时长或帧数异常")
    print(f"{output} | 720×1280 | 30 秒 | 慢笑 {30 - cue:.2f} 秒")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--config", type=Path, default=WORK / "edit.json")
    parser.add_argument("--out", type=Path, default=WORK / "final.mp4")
    parser.add_argument("--music", type=Path)
    parser.add_argument("--beat", type=float, default=22)
    opts = parser.parse_args()
    WORK.mkdir(exist_ok=True)
    if opts.draft:
        transcribe(opts.source, opts.config)
    else:
        render(
            opts.source,
            json.loads(opts.config.read_text()),
            opts.out,
            opts.music,
            opts.beat,
        )
