#!/usr/bin/env python3
from __future__ import annotations

import argparse
import base64
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request


BEIJING_BASE_URL = "https://dashscope.aliyuncs.com"
VOICE_CLONE_PATH = "/api/v1/services/audio/tts/customization"
TTS_PATH = "/api/v1/services/aigc/multimodal-generation/generation"
DEFAULT_TARGET_MODEL = "qwen3-tts-vc-2026-01-22"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert a source video to WAV, clone the voice with Qwen TTS, and render order announcer audio assets."
    )
    parser.add_argument("--api-key", help="DashScope API key. Falls back to DASHSCOPE_API_KEY.")
    parser.add_argument("--source-video", required=True, help="Path to the input video or audio file.")
    parser.add_argument(
        "--output-root",
        default="audio",
        help="Root output directory. prefix.wav, suffix.wav, and numbers/*.wav will be created here.",
    )
    parser.add_argument(
        "--reference-dir",
        default="audio/reference",
        help="Directory for the converted full WAV and the trimmed cloning WAV.",
    )
    parser.add_argument(
        "--temp-dir",
        default="tmp",
        help="Directory for manifests and cached metadata.",
    )
    parser.add_argument(
        "--target-model",
        default=DEFAULT_TARGET_MODEL,
        help="Qwen VC model. Must be used for both voice enrollment and synthesis.",
    )
    parser.add_argument(
        "--preferred-name",
        default="sandrone",
        help="Preferred name for the cloned voice. Only letters, digits, and underscores are supported by the API.",
    )
    parser.add_argument(
        "--clone-start",
        type=float,
        default=0.0,
        help="Start time in seconds for the trimmed clone sample.",
    )
    parser.add_argument(
        "--clone-duration",
        type=float,
        default=20.0,
        help="Duration in seconds for the trimmed clone sample.",
    )
    parser.add_argument("--number-start", type=int, default=101, help="First order number to render.")
    parser.add_argument("--number-end", type=int, default=130, help="Last order number to render.")
    parser.add_argument(
        "--number-prefix",
        default="a",
        help="Spoken prefix before each number. For example, 'a' makes the text 'a101号'.",
    )
    parser.add_argument(
        "--prefix-text",
        default="请",
        help="Text for audio/prefix.wav.",
    )
    parser.add_argument(
        "--suffix-text",
        default="顾客到吧台取餐",
        help="Text for audio/suffix.wav.",
    )
    parser.add_argument(
        "--language-type",
        default="Chinese",
        help="language_type sent to the TTS endpoint.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Regenerate audio files even if they already exist.",
    )
    return parser.parse_args()


def require_api_key(cli_value: str | None) -> str:
    api_key = cli_value or os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        raise SystemExit("Missing API key. Pass --api-key or set DASHSCOPE_API_KEY.")
    return api_key


def run_command(command: list[str]) -> None:
    print(">", " ".join(command))
    subprocess.run(command, check=True)


def ffprobe_json(path: pathlib.Path) -> dict:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration,size:stream=sample_rate,channels",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def convert_reference_audio(
    source_video: pathlib.Path,
    full_wav: pathlib.Path,
    clone_wav: pathlib.Path,
    clone_start: float,
    clone_duration: float,
    force: bool,
) -> dict:
    full_wav.parent.mkdir(parents=True, exist_ok=True)
    clone_wav.parent.mkdir(parents=True, exist_ok=True)

    if force or not full_wav.exists():
        run_command(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(source_video),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "24000",
                "-sample_fmt",
                "s16",
                str(full_wav),
            ]
        )

    if force or not clone_wav.exists():
        run_command(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(full_wav),
                "-ss",
                f"{clone_start:.3f}",
                "-t",
                f"{clone_duration:.3f}",
                "-ac",
                "1",
                "-ar",
                "24000",
                "-sample_fmt",
                "s16",
                str(clone_wav),
            ]
        )

    probe = ffprobe_json(clone_wav)
    streams = probe.get("streams", [])
    if not streams:
        raise RuntimeError(f"ffprobe did not return audio stream info for {clone_wav}")

    sample_rate = int(streams[0].get("sample_rate", 0))
    channels = int(streams[0].get("channels", 0))
    duration = float(probe["format"]["duration"])
    size = int(probe["format"]["size"])

    if duration > 60:
        raise RuntimeError(f"Clone WAV is too long for Qwen voice cloning: {duration:.2f}s")
    if size >= 10_000_000:
        raise RuntimeError(f"Clone WAV is too large for Data URL upload: {size} bytes")
    if sample_rate < 24000:
        raise RuntimeError(f"Clone WAV sample rate is too low: {sample_rate}")
    if channels != 1:
        raise RuntimeError(f"Clone WAV must be mono, got {channels} channels")

    return {
        "clone_wav": str(clone_wav),
        "duration_seconds": duration,
        "size_bytes": size,
        "sample_rate": sample_rate,
        "channels": channels,
    }


def post_json(url: str, api_key: str, payload: dict) -> dict:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} calling {url}: {detail}") from exc


def create_voice(api_key: str, clone_wav: pathlib.Path, target_model: str, preferred_name: str) -> dict:
    data_uri = "data:audio/wav;base64," + base64.b64encode(clone_wav.read_bytes()).decode("ascii")
    url = BEIJING_BASE_URL + VOICE_CLONE_PATH
    payload = {
        "model": "qwen-voice-enrollment",
        "input": {
            "action": "create",
            "target_model": target_model,
            "preferred_name": preferred_name,
            "audio": {
                "data": data_uri,
            },
        },
    }
    response = post_json(url, api_key, payload)
    voice = response.get("output", {}).get("voice")
    if not voice:
        raise RuntimeError(f"Voice cloning response did not contain output.voice: {response}")
    return response


def download_file(url: str, destination: pathlib.Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "Python"})
    with urllib.request.urlopen(request, timeout=300) as response:
        with destination.open("wb") as handle:
            shutil.copyfileobj(response, handle)


def synthesize_file(
    api_key: str,
    target_model: str,
    voice: str,
    text: str,
    language_type: str,
    output_path: pathlib.Path,
    force: bool,
) -> dict:
    if output_path.exists() and not force:
        return {
            "text": text,
            "output_path": str(output_path),
            "status": "skipped_existing",
        }

    url = BEIJING_BASE_URL + TTS_PATH
    payload = {
        "model": target_model,
        "input": {
            "text": text,
            "voice": voice,
            "language_type": language_type,
        },
    }
    response = post_json(url, api_key, payload)
    audio_url = response.get("output", {}).get("audio", {}).get("url")
    if not audio_url:
        raise RuntimeError(f"TTS response did not contain output.audio.url: {response}")

    download_file(audio_url, output_path)
    return {
        "text": text,
        "output_path": str(output_path),
        "audio_url": audio_url,
        "request_id": response.get("request_id"),
        "status": "generated",
    }


def build_jobs(output_root: pathlib.Path, prefix_text: str, suffix_text: str, number_prefix: str, start: int, end: int) -> list[dict]:
    jobs = [
        {
            "name": "prefix",
            "text": prefix_text,
            "output_path": output_root / "prefix.wav",
        },
        {
            "name": "suffix",
            "text": suffix_text,
            "output_path": output_root / "suffix.wav",
        },
    ]

    numbers_dir = output_root / "numbers"
    for number in range(start, end + 1):
        jobs.append(
            {
                "name": f"number_{number}",
                "text": f"{number_prefix}{number}号",
                "output_path": numbers_dir / f"{number}.wav",
            }
        )
    return jobs


def write_json(path: pathlib.Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> int:
    args = parse_args()
    api_key = require_api_key(args.api_key)
    source_video = pathlib.Path(args.source_video).expanduser().resolve()
    output_root = pathlib.Path(args.output_root).expanduser().resolve()
    reference_dir = pathlib.Path(args.reference_dir).expanduser().resolve()
    temp_dir = pathlib.Path(args.temp_dir).expanduser().resolve()

    if not source_video.exists():
        raise SystemExit(f"Source file does not exist: {source_video}")
    if args.number_end < args.number_start:
        raise SystemExit("--number-end must be greater than or equal to --number-start")

    full_wav = reference_dir / "sandrone_full.wav"
    clone_wav = reference_dir / "sandrone_clone_sample.wav"

    reference_info = convert_reference_audio(
        source_video=source_video,
        full_wav=full_wav,
        clone_wav=clone_wav,
        clone_start=args.clone_start,
        clone_duration=args.clone_duration,
        force=args.force,
    )

    created_at = int(time.time())
    voice_response = create_voice(
        api_key=api_key,
        clone_wav=clone_wav,
        target_model=args.target_model,
        preferred_name=args.preferred_name,
    )
    voice = voice_response["output"]["voice"]

    jobs = build_jobs(
        output_root=output_root,
        prefix_text=args.prefix_text,
        suffix_text=args.suffix_text,
        number_prefix=args.number_prefix,
        start=args.number_start,
        end=args.number_end,
    )

    results = []
    for index, job in enumerate(jobs, start=1):
        print(f"[{index}/{len(jobs)}] {job['text']} -> {job['output_path']}")
        result = synthesize_file(
            api_key=api_key,
            target_model=args.target_model,
            voice=voice,
            text=job["text"],
            language_type=args.language_type,
            output_path=job["output_path"],
            force=args.force,
        )
        results.append(result)

    voice_manifest = {
        "created_at_unix": created_at,
        "target_model": args.target_model,
        "preferred_name": args.preferred_name,
        "voice": voice,
        "source_video": str(source_video),
        "full_wav": str(full_wav),
        "clone_sample": reference_info,
        "voice_response": voice_response,
    }
    assets_manifest = {
        "generated_at_unix": created_at,
        "target_model": args.target_model,
        "voice": voice,
        "output_root": str(output_root),
        "results": results,
    }

    write_json(temp_dir / "qwen_voice_manifest.json", voice_manifest)
    write_json(temp_dir / "qwen_assets_manifest.json", assets_manifest)

    print(f"Voice created: {voice}")
    print(f"Assets manifest: {temp_dir / 'qwen_assets_manifest.json'}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as exc:
        print(f"Command failed with exit code {exc.returncode}", file=sys.stderr)
        raise SystemExit(exc.returncode) from exc
