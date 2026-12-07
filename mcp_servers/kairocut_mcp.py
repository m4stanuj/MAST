#!/usr/bin/env python3
"""
kairocut_mcp.py — MAST Media & Video Director MCP Server
========================================================
Exposes deterministic FFmpeg / FFprobe video editing workflows inside MAST:
  video_probe · video_detect_silences · video_detect_beats
  video_cut_silence · video_normalize_loudness · video_reframe_9x16
  video_contact_sheet · video_burn_subtitles
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent))
from _mcp_base import mcp_error, mcp_initialize, mcp_loop, mcp_respond, mcp_tools_list

DEFAULT_KDENLIVE_BIN = Path(
    os.environ.get(
        "KDENLIVE_BIN",
        str(Path.home() / ".gemini/antigravity-ide/scratch/tools/kdenlive/kdenlive-26.08.3_standalone/bin"),
    )
)


def _find_bin(name: str) -> str:
    hit = shutil.which(name)
    if hit:
        return hit
    ext = ".exe" if os.name == "nt" else ""
    cand = DEFAULT_KDENLIVE_BIN / f"{name}{ext}"
    if cand.exists():
        return str(cand)
    raise FileNotFoundError(f"Required binary '{name}' not found in PATH or KDENLIVE_BIN.")


def video_probe(media_path: str) -> dict[str, Any]:
    ffprobe = _find_bin("ffprobe")
    p = Path(media_path).expanduser().resolve()
    if not p.exists():
        raise FileNotFoundError(f"Media file not found: {p}")
    out = subprocess.check_output(
        [ffprobe, "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(p)],
        text=True,
        timeout=30,
    )
    data = json.loads(out)
    v = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    fmt = data.get("format", {})
    return {
        "path": str(p),
        "duration_sec": round(float(fmt.get("duration", 0.0)), 3),
        "size_bytes": int(fmt.get("size", 0)),
        "video": (
            {"codec": v.get("codec_name"), "width": v.get("width"), "height": v.get("height"), "fps": v.get("r_frame_rate")}
            if v
            else None
        ),
        "audio": (
            {"codec": a.get("codec_name"), "sample_rate": a.get("sample_rate"), "channels": a.get("channels")}
            if a
            else None
        ),
    }


def video_detect_silences(media_path: str, noise_db: float = -35.0, min_duration: float = 0.4) -> list[dict[str, float]]:
    ffmpeg = _find_bin("ffmpeg")
    p = Path(media_path).expanduser().resolve()
    proc = subprocess.run(
        [ffmpeg, "-i", str(p), "-map", "0:a:0", "-af", f"silencedetect=noise={noise_db}dB:d={min_duration}", "-f", "null", "-"],
        check=True,
        capture_output=True,
        text=True,
        timeout=120,
    )
    silences: list[dict[str, float]] = []
    start: float | None = None
    for line in proc.stderr.splitlines():
        ms = re.search(r"silence_start:\s*([0-9.]+)", line)
        me = re.search(r"silence_end:\s*([0-9.]+)", line)
        if ms:
            start = float(ms.group(1))
        elif me and start is not None:
            end = float(me.group(1))
            silences.append({"start": start, "end": end, "duration": round(end - start, 3)})
            start = None
    return silences


def video_detect_beats(media_path: str, threshold_db: float = -22.0) -> dict[str, Any]:
    ffmpeg = _find_bin("ffmpeg")
    p = Path(media_path).expanduser().resolve()
    proc = subprocess.run(
        [
            ffmpeg,
            "-i",
            str(p),
            "-map",
            "0:a:0",
            "-af",
            "aresample=16000,asetnsamples=n=320:p=0,astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level",
            "-f",
            "null",
            "-",
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=120,
    )
    peaks: list[float] = []
    cur_t = 0.0
    above = False
    for line in proc.stderr.splitlines():
        mt = re.search(r"pts_time:([0-9.]+)", line)
        if mt:
            cur_t = float(mt.group(1))
        mv = re.search(r"RMS_level=(-inf|-?[0-9.]+)", line)
        if mv:
            lvl = float(mv.group(1))
            if lvl > threshold_db and not above and (not peaks or cur_t - peaks[-1] >= 0.25):
                peaks.append(round(cur_t, 3))
            above = lvl > threshold_db
    return {"engine": "ffmpeg-rms", "threshold_db": threshold_db, "beat_times_sec": peaks[:200]}


def video_normalize_loudness(media_path: str, output_path: str, target_lufs: float = -14.0) -> dict[str, Any]:
    ffmpeg = _find_bin("ffmpeg")
    source = Path(media_path).expanduser().resolve()
    out_p = Path(output_path).expanduser().resolve()
    if source == out_p:
        raise ValueError("Choose an output path different from input.")
    meta = video_probe(str(source))
    out_p.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ffmpeg, "-y", "-i", str(source), "-af", f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11"]
    if meta["video"] is not None:
        cmd += ["-c:v", "copy"]
    cmd += ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", str(out_p)]
    subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=240)
    return {"output": str(out_p), "target_lufs": target_lufs, "meta": video_probe(str(out_p))}


def video_reframe_9x16(video_path: str, output_path: str, width: int = 1080, height: int = 1920) -> dict[str, Any]:
    ffmpeg = _find_bin("ffmpeg")
    source = Path(video_path).expanduser().resolve()
    out_p = Path(output_path).expanduser().resolve()
    if source == out_p:
        raise ValueError("Choose an output path different from input.")
    meta = video_probe(str(source))
    out_p.parent.mkdir(parents=True, exist_ok=True)
    vf = (
        f"split[bg][fg];"
        f"[bg]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},boxblur=24:1[b];"
        f"[fg]scale={width}:-2:force_original_aspect_ratio=decrease[f];"
        f"[b][f]overlay=(W-w)/2:(H-h)/2"
    )
    cmd = [
        ffmpeg, "-y", "-i", str(source), "-filter_complex", vf,
        "-c:v", "libx264", "-preset", "fast", "-threads", "16", "-pix_fmt", "yuv420p",
    ]
    if meta["audio"] is not None:
        cmd += ["-c:a", "aac", "-b:a", "192k"]
    cmd += ["-movflags", "+faststart", str(out_p)]
    subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=300)
    return {"output": str(out_p), "aspect": f"{width}x{height}", "meta": video_probe(str(out_p))}


def video_contact_sheet(video_path: str, output_image: str, cols: int = 2, rows: int = 2) -> dict[str, Any]:
    ffmpeg = _find_bin("ffmpeg")
    meta = video_probe(video_path)
    dur = max(meta["duration_sec"], 0.5)
    total_frames = max(cols * rows, 1)
    out_p = Path(output_image).expanduser().resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            ffmpeg, "-y", "-i", str(Path(video_path).resolve()),
            "-vf", f"fps={total_frames}/{dur:.3f},scale=640:-1,tile={cols}x{rows}:padding=8:color=#0f172a",
            "-frames:v", "1", str(out_p),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )
    return {"contact_sheet": str(out_p), "size_bytes": out_p.stat().st_size}


def video_burn_subtitles(video_path: str, srt_path: str, output_path: str, safe_zone_9x16: bool = True) -> dict[str, Any]:
    ffmpeg = _find_bin("ffmpeg")
    source = Path(video_path).expanduser().resolve()
    out_p = Path(output_path).expanduser().resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)
    style = "Alignment=2,Fontsize=12,MarginV=66,MarginL=16,MarginR=24" if safe_zone_9x16 else "Fontsize=22,MarginV=36"
    with tempfile.TemporaryDirectory(prefix="mast-subs-") as tmp:
        shutil.copyfile(Path(srt_path).expanduser(), Path(tmp) / "captions.srt")
        subprocess.run(
            [
                ffmpeg, "-y", "-i", str(source),
                "-vf", f"subtitles=captions.srt:force_style='{style}'",
                "-c:v", "libx264", "-preset", "fast", "-threads", "16",
                "-pix_fmt", "yuv420p", "-c:a", "copy", str(out_p),
            ],
            cwd=tmp,
            check=True,
            capture_output=True,
            text=True,
            timeout=300,
        )
    return {"output": str(out_p), "safe_zone_9x16": safe_zone_9x16}


TOOLS = [
    ("video_probe", "Inspect duration, resolution, FPS, and codecs via FFprobe."),
    ("video_detect_silences", "Detect dead-air silence spans via FFmpeg silencedetect."),
    ("video_detect_beats", "Detect audio energy onset beats cleanly."),
    ("video_normalize_loudness", "Master audio to -14 LUFS integrated loudness."),
    ("video_reframe_9x16", "Reframe video to 9:16 portrait canvas with ambient blurred backdrop."),
    ("video_contact_sheet", "Build visual contact-sheet PNG before final export."),
    ("video_burn_subtitles", "Burn SRT subtitles cleanly with 9:16 safe margins."),
]

SCHEMAS = {
    "video_probe": {"type": "object", "properties": {"media_path": {"type": "string"}}, "required": ["media_path"]},
    "video_detect_silences": {"type": "object", "properties": {"media_path": {"type": "string"}, "noise_db": {"type": "number"}, "min_duration": {"type": "number"}}, "required": ["media_path"]},
    "video_detect_beats": {"type": "object", "properties": {"media_path": {"type": "string"}, "threshold_db": {"type": "number"}}, "required": ["media_path"]},
    "video_normalize_loudness": {"type": "object", "properties": {"media_path": {"type": "string"}, "output_path": {"type": "string"}, "target_lufs": {"type": "number"}}, "required": ["media_path", "output_path"]},
    "video_reframe_9x16": {"type": "object", "properties": {"video_path": {"type": "string"}, "output_path": {"type": "string"}}, "required": ["video_path", "output_path"]},
    "video_contact_sheet": {"type": "object", "properties": {"video_path": {"type": "string"}, "output_image": {"type": "string"}}, "required": ["video_path", "output_image"]},
    "video_burn_subtitles": {"type": "object", "properties": {"video_path": {"type": "string"}, "srt_path": {"type": "string"}, "output_path": {"type": "string"}, "safe_zone_9x16": {"type": "boolean"}}, "required": ["video_path", "srt_path", "output_path"]},
}

DISPATCH = {
    "video_probe": video_probe,
    "video_detect_silences": video_detect_silences,
    "video_detect_beats": video_detect_beats,
    "video_normalize_loudness": video_normalize_loudness,
    "video_reframe_9x16": video_reframe_9x16,
    "video_contact_sheet": video_contact_sheet,
    "video_burn_subtitles": video_burn_subtitles,
}


def handle_msg(msg: dict[str, Any]) -> None:
    req_id = msg.get("id")
    method = msg.get("method", "")
    params = msg.get("params") or {}
    if method == "initialize":
        mcp_initialize(req_id, "mast-kairocut-mcp", "1.0.0")
    elif method == "tools/list":
        mcp_tools_list(req_id, TOOLS, SCHEMAS)
    elif method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments") or {}
        fn = DISPATCH.get(name)
        if fn is None:
            mcp_error(req_id, -32601, f"Unknown tool: {name}")
            return
        try:
            mcp_respond(req_id, json.dumps(fn(**args), indent=2))
        except (OSError, ValueError, subprocess.SubprocessError, TypeError) as exc:
            mcp_error(req_id, -32000, f"{type(exc).__name__}: {exc}")
    elif method == "notifications/initialized":
        return
    elif req_id is not None:
        mcp_error(req_id, -32601, f"Method not found: {method}")


if __name__ == "__main__":
    mcp_loop("kairocut_mcp", handle_msg)
