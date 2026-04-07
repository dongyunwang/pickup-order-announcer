# 给另一台 Codex 的部署说明

这份文档是给另一台电脑上的 Codex 直接阅读和执行的。

目标：

- 从 GitHub 拉取这个项目
- 在 macOS 上安装运行依赖
- 编译程序
- 检查音频与配置
- 开启系统权限
- 运行程序

## 项目说明

这是一个 Go 编写的点单报号程序。

运行逻辑：

- 全局监听小键盘输入
- 输入格式为三位数字，范围 `101` 到 `999`
- 多个单号用 `+` 分隔
- 按回车提交
- 播放顺序为：
  - `audio/ATOS接近音.mp3`
  - `audio/prefix.wav`
  - `audio/numbers/<单号>.wav`
  - `audio/suffix.wav`

例如：

- 输入：`101+124`
- 播放：接近音 + 请 + 101号整段音频 + 124号整段音频 + 到吧台取餐

## 仓库内容要求

仓库内必须包含：

- `config.json`
- `audio/ATOS接近音.mp3`
- `audio/prefix.wav`
- `audio/suffix.wav`
- `audio/numbers/*.wav`
- `cmd/`
- `internal/`
- `go.mod`

不要依赖 Windows 的绝对路径。

## 在 macOS 上的部署步骤

### 1. 克隆仓库

```bash
git clone <仓库地址>
cd order-announcer
```

### 2. 安装依赖

如果系统还没有 Homebrew，先安装 Homebrew。

然后安装：

```bash
brew install go ffmpeg
```

确认环境：

```bash
go version
ffmpeg -version
ffplay -version
```

### 3. 检查配置文件

确保 `config.json` 中的路径仍然是相对路径，例如：

```json
"chime_file": "./audio/ATOS接近音.mp3"
```

这样仓库迁移后不需要改本机绝对路径。

### 4. 检查音频文件

至少确认下面这些文件存在：

- `audio/ATOS接近音.mp3`
- `audio/prefix.wav`
- `audio/suffix.wav`
- `audio/numbers/101.wav`

如果后续要播更多单号，对应文件也必须存在。

### 5. 拉取 Go 依赖并编译

```bash
go mod tidy
go build -o order-announcer ./cmd/orderannouncer
```

### 6. 给 macOS 开启辅助功能权限

路径：

- 系统设置
- 隐私与安全性
- 辅助功能

给运行程序的终端授权，例如：

- Terminal
- iTerm

如果没有这一步，程序无法全局监听键盘。

### 7. 运行程序

```bash
./order-announcer
```

### 8. 手动验证

用无线小键盘输入：

```text
101+124
```

然后按回车，确认是否正常播报。

## 发布到 GitHub 公共仓库

推荐仓库名：

- `pickup-order-announcer`

说明：

- 这个名字目前看没有占用在你的账号 `dongyunwang` 下
- 仓库建议直接以当前 `order-announcer` 目录为根目录发布

### 前提

在执行下面命令的那台机器上，必须先完成 GitHub CLI 登录：

```bash
gh auth login
gh auth status
```

### 创建公开仓库并推送

在项目目录内执行：

```bash
cd order-announcer
gh repo create pickup-order-announcer --public --source . --remote origin --push
```

如果仓库已经创建过，只需要补推送：

```bash
git remote add origin git@github.com:dongyunwang/pickup-order-announcer.git
git push -u origin main
```

### 另一台 Codex 应该怎么做

如果另一台电脑上的 Codex 已经能用 GitHub：

1. 打开这个项目目录
2. 确认 `gh auth status` 正常
3. 运行上面的 `gh repo create ...` 命令
4. 成功后再按本文件前面的 macOS 部署步骤执行

## 重要注意事项

### 1. 不要在 Windows 上直接交叉编译出最终 mac 产物

原因：

- 项目使用 `gohook`
- `gohook` 在 macOS 上依赖 `cgo + Cocoa`
- 最稳妥的方式是在真实 Mac 上编译

### 2. 目标机器必须安装 ffmpeg / ffplay

程序当前播放链路依赖这两个工具。

### 3. 配置和音频最好跟程序放在一起

推荐目录结构：

```text
order-announcer/
  order-announcer
  config.json
  audio/
```

### 4. 如果输入某个单号没有声音

先检查：

- `audio/numbers/<单号>.wav` 是否存在
- `config.json` 的 `numbers_dir` 是否正确

## 如果要长期运行

建议后续再做：

- macOS LaunchAgent 开机启动
- 固定目录部署
- 固定终端或打包 app

当前阶段先保证：

- Git 拉取正常
- Mac 编译正常
- 权限正常
- 音频路径正常
- 小键盘输入正常
