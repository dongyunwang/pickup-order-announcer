# 点单报号程序

这是一个用 Go 编写的报号程序，支持全局监听小键盘输入，并按下面的顺序播放音频：

`接近音 -> 前缀 -> 单号整段音频 -> 后缀`

例如：

- 输入：`101+205+333`，然后按回车
- 播放：
  - `ATOS接近音.mp3` + `prefix.wav` + `101.wav` + `205.wav` + `333.wav` + `suffix.wav`

## 功能说明

- 全局监听键盘输入，即使程序窗口没有焦点也能接收
- 支持输入 `101` 到 `999` 的三位单号
- 多个单号使用 `+` 分隔
- 按回车提交本次输入
- 使用 `ffmpeg` 先把本次播报合成为一个临时音频
- 使用 `ffplay` 一次性播放，减少多段播放之间的停顿

## 音频目录结构

默认目录结构如下：

```text
audio/
  prefix.wav
  suffix.wav
  numbers/
    101.wav
    102.wav
    ...
    999.wav
```

其中：

- `prefix.wav`：前缀，例如“请”
- `suffix.wav`：后缀，例如“顾客到吧台取餐”
- `numbers/101.wav`：单号整段音频，例如 “a101号”
- `chime_file`：可选的提示音，例如接近音

这些路径都可以在 [config.json](/C:/Users/23935/Documents/Playground/order-announcer/config.json) 里修改。

## 配置文件

程序默认读取 [config.json](/C:/Users/23935/Documents/Playground/order-announcer/config.json)。

示例配置文件在 [config.example.json](/C:/Users/23935/Documents/Playground/order-announcer/config.example.json)。

当前默认配置大意如下：

- 只监听小键盘输入
- 同时允许部分无线小键盘在 Windows 下退化成普通数字键时仍能被识别
- 使用小键盘 `Clear` 清空当前输入缓冲
- 音频相对路径会以配置文件所在目录为基准解析

## 在 Windows 上运行

如果你的电脑已经安装了 `Go`、`ffmpeg`、`ffplay`，可以直接运行：

```powershell
cd C:\Users\23935\Documents\Playground\order-announcer
go test ./...
go run .\cmd\orderannouncer
```

如果你只想运行已编译版本：

```powershell
cd C:\Users\23935\Documents\Playground\order-announcer
.\orderannouncer.exe
```

## 在 macOS 上运行

建议在 Mac 上重新编译最终版本：

```bash
go mod tidy
go build -o order-announcer ./cmd/orderannouncer
./order-announcer
```

如果需要指定配置文件：

```bash
./order-announcer -config /path/to/config.json
```

## macOS 权限要求

macOS 上的全局键盘监听需要开启辅助功能权限。

请到下面的位置开启：

- 系统设置
- 隐私与安全性
- 辅助功能

然后给运行这个程序的终端，或者打包后的应用程序授权。

如果没有这个权限，程序虽然能启动，但无法全局监听键盘输入。

## Windows 开发 / macOS 运行 的移植说明

这个项目可以在 Windows 上开发和调试，但最终给 macOS 使用时，需要注意下面几点：

- 最终的 mac 版本最好在 Mac 本机或者 macOS CI 上编译
- 不建议直接在 Windows 上做普通的 cross compile 后拿去 mac 跑
- 原因是全局键盘监听使用了 `gohook`，而它在 macOS 上依赖 `Cocoa + cgo`
- 目标 Mac 机器上还需要安装 `ffmpeg` 和 `ffplay`
- 最稳妥的部署方式是把二进制、`config.json`、`audio/` 放在同一个目录结构下

## 使用 Qwen TTS 批量生成音频

项目里已经包含 Qwen TTS 语音克隆脚本：

- [generate_qwen_assets.py](/C:/Users/23935/Documents/Playground/order-announcer/tools/generate_qwen_assets.py)

它可以做这些事：

- 把原始视频或音频转换为 24kHz 单声道 WAV
- 截取克隆样本
- 调用 Qwen TTS 克隆声音
- 生成前缀、后缀和整号音频

如果你后面还要重新生成 `101.wav` 到 `999.wav`，就继续用这个脚本。
