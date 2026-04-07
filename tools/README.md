# Asset Generator

Use `generate_qwen_assets.py` to prepare the cloned voice sample and render the order announcer WAV files.

Example:

```powershell
$env:DASHSCOPE_API_KEY="sk-xxx"
python .\tools\generate_qwen_assets.py `
  --source-video "C:\path\to\voice.mp4" `
  --number-start 101 `
  --number-end 130
```

Generated files:

- `audio\prefix.wav` says `请`
- `audio\suffix.wav` says `顾客到吧台取餐`
- `audio\numbers\101.wav` to `audio\numbers\130.wav` say `a101号` to `a130号`
- `audio\reference\*.wav` stores the converted source and the trimmed clone sample
- `tmp\qwen_voice_manifest.json` stores the returned `voice`
