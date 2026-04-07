#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import sys
import urllib.error
import urllib.request


BEIJING_BASE_URL = "https://dashscope.aliyuncs.com"
TTS_PATH = "/api/v1/services/aigc/multimodal-generation/generation"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate reusable letter and digit clips with an existing Qwen cloned voice."
    )
    parser.add_argument("--api-key", help="DashScope API key. Falls back to DASHSCOPE_API_KEY.")
    parser.add_argument(
        "--voice-manifest",
        default="tmp/qwen_voice_manifest.json",
        help="Path to the existing qwen_voice_manifest.json file.",
    )
    parser.add_argument(
        "--output-root",
        default="audio/components",
        help="Root output directory for generated component clips.",
    )
    parser.add_argument(
        "--letters",
        default="abcdefghijklmnopqrstuvwxyz",
        help="Letters to synthesize as standalone clips.",
    )
    parser.add_argument(
        "--digits",
        default="0123456789",
        help="Digits to synthesize as standalone clips.",
    )
    parser.add_argument(
        "--unit-text",
        default="\u53f7",
        help="Optional unit clip text. Use empty string to skip.",
    )
    parser.add_argument(
        "--language-type",
        default="Chinese",
        help="language_type sent to the TTS endpoint.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Regenerate files even if they already exist.",
    )
    return parser.parse_args()


def require_api_key(cli_value: str | None) -> str:
    api_key = cli_value or os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        raise SystemExit("Missing API key. Pass --api-key or set DASHSCOPE_API_KEY.")
    return api_key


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

    payload = {
        "model": target_model,
        "input": {
            "text": text,
            "voice": voice,
            "language_type": language_type,
        },
    }
    response = post_json(BEIJING_BASE_URL + TTS_PATH, api_key, payload)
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


def build_jobs(output_root: pathlib.Path, letters: str, digits: str, unit_text: str) -> list[dict]:
    jobs: list[dict] = []

    for letter in letters:
        jobs.append(
            {
                "name": f"letter_{letter}",
                "text": letter,
                "output_path": output_root / "letters" / f"{letter}.wav",
            }
        )

    for digit in digits:
        jobs.append(
            {
                "name": f"digit_{digit}",
                "text": digit,
                "output_path": output_root / "digits" / f"{digit}.wav",
            }
        )

    if unit_text:
        jobs.append(
            {
                "name": "unit",
                "text": unit_text,
                "output_path": output_root / "unit.wav",
            }
        )

    return jobs


def main() -> int:
    args = parse_args()
    api_key = require_api_key(args.api_key)
    voice_manifest_path = pathlib.Path(args.voice_manifest).expanduser().resolve()
    output_root = pathlib.Path(args.output_root).expanduser().resolve()

    if not voice_manifest_path.exists():
        raise SystemExit(f"Voice manifest does not exist: {voice_manifest_path}")

    manifest = json.loads(voice_manifest_path.read_text(encoding="utf-8"))
    target_model = manifest["target_model"]
    voice = manifest["voice"]

    jobs = build_jobs(output_root, args.letters, args.digits, args.unit_text)
    results = []
    for index, job in enumerate(jobs, start=1):
        print(f"[{index}/{len(jobs)}] {job['text']} -> {job['output_path']}")
        result = synthesize_file(
            api_key=api_key,
            target_model=target_model,
            voice=voice,
            text=job["text"],
            language_type=args.language_type,
            output_path=job["output_path"],
            force=args.force,
        )
        results.append(result)

    manifest_out = {
        "voice_manifest": str(voice_manifest_path),
        "target_model": target_model,
        "voice": voice,
        "output_root": str(output_root),
        "results": results,
    }
    out_path = output_root / "components_manifest.json"
    out_path.write_text(json.dumps(manifest_out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Components manifest: {out_path}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except urllib.error.URLError as exc:
        print(f"Network error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
