# YinChao AI Music｜音潮 AI 音乐创作

[![GitHub release](https://img.shields.io/github/v/release/yinhcao/yinchao-ai-music-skill)](https://github.com/yinhcao/yinchao-ai-music-skill/releases/latest)
[![skills.sh](https://skills.sh/b/yinhcao/yinchao-ai-music-skill)](https://www.skills.sh/yinhcao/yinchao-ai-music-skill/yinchao-ai-music)
[![Test](https://github.com/yinhcao/yinchao-ai-music-skill/actions/workflows/test.yml/badge.svg)](https://github.com/yinhcao/yinchao-ai-music-skill/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

通过[音潮开放平台](https://platform.yinchaoyongxian.com/?register_channel=github)，让 Codex、Claude Code 和其他 Agent 生成可播放的完整歌曲、纯音乐与 BGM，支持文字生成音乐、歌词谱曲、参考音频创作和纯歌词创作。

YinChao is an AI music Agent Skill and DeepSeek Harness plugin that generates playable songs, instrumentals, and BGM from prompts, lyrics, or reference audio.

[开放平台](https://platform.yinchaoyongxian.com/?register_channel=github) · [API 文档](https://platform.yinchaoyongxian.com/docs?register_channel=github) · [SkillHub](https://skillhub.cloud.tencent.com/skills/user_025493eb/yinchao-ai-music) · [ClawHub](https://clawhub.ai/joeydqyuan/skills/yinchao-ai-music) · [skills.sh](https://www.skills.sh/yinhcao/yinchao-ai-music-skill/yinchao-ai-music) · [Awesome DSH Plugins](https://awesome-dsh-plugin.com/p/yinhcao/yinchao-ai-music-skill/) · [版本记录](https://github.com/yinhcao/yinchao-ai-music-skill/releases)

## 生成效果试听

无需安装即可先听[音潮开放平台](https://platform.yinchaoyongxian.com/?register_channel=github)首页展示的生成效果：

- [▶ 自然稳定的情绪表达](https://platform.yinchaoyongxian.com/musics/try_listen_01.mp3) — 听人声咬字、情绪表达与角色感
- [▶ 贴合主题的旋律记忆点](https://platform.yinchaoyongxian.com/musics/try_listen_02.mp3) — 听主题旋律、副歌记忆点与情绪推进
- [▶ 层次丰富的风格化编曲](https://platform.yinchaoyongxian.com/musics/try_listen_03.mp3) — 听人声、弦乐、鼓与笛等元素的编曲层次

## 安装

### 通用 Agent Skill

使用 Skills CLI 从 GitHub 安装：

```bash
npx skills add yinhcao/yinchao-ai-music-skill \
  --skill yinchao-ai-music \
  -g -y
```

更新已安装的 Skill：

```bash
npx skills update yinchao-ai-music -g
```

### DeepSeek Harness Plugin

该插件已收录于 [Awesome DSH Plugins](https://awesome-dsh-plugin.com/p/yinhcao/yinchao-ai-music-skill/)；可在详情页查看条目，也可以直接运行下面的命令安装。

直接从 GitHub 安装到所使用的 DSH profile：

```bash
dsh plugin --profile web add github:yinhcao/yinchao-ai-music-skill
```

将 `web` 换成实际的 profile 名称。然后按下文配置 Harness credentials，并重启对应的 DSH 进程。

卸载：

```bash
dsh plugin --profile web remove yinchao-ai-music
```

如果 DSH 已通过其他方式安装过同名 Skill，请先移除旧副本，避免重复加载。

## 能做什么

- 使用 YinChao v5.0 统一创作接口（`create`）生成完整歌曲与纯音乐 / BGM
- 支持歌名、写词模式（完整 / 片段）、语言和主唱选择，曲风与乐器可直接使用中文标签
- 支持看图写歌 / 看图配乐（本地 JPG/PNG/WebP ≤10MB 或公网图片链接）
- 把已有歌词谱曲并演唱，默认保留原文
- 支持 v5.0 参考音频创作（人声或纯音乐，支持本地 MP3/WAV ≤100MB、公网音频链接或音潮歌曲 ID）
- 仅在用户明确要求时单独创作歌名和歌词
- 在长任务中保留任务 ID，避免中断后重复提交。可指定已完成的版本作为下一首的参考
- 通用 Skill 的人声创作可按需使用已有音色、获取逐字歌词 JSON

统一创作接口使用 YinChao v5.0，支持最多 3000 字符提示词和 5000 字符歌词。用户只说“写歌”时，Skill 默认生成两个完整歌曲版本；要求“纯音乐”“BGM”“无人声”或“伴奏”时添加 `--instrumental`；只有明确要求“只写歌词”时才不生成音频。

v5.0 支持最多 3 个不同曲风和 4 件不同乐器。主唱可选 `male`、`female`、`child` 或男声、女声、童声。情绪写进 `--prompt`。脚本会转换旧标签并去重，在长度允许时将旧 `--mood` 和额外描述补入提示词，不截断原提示词。自填歌词要在段落标签外保留唱词。

旧命令 `song`、`instrumental` 和 `reference` 都通过 `POST /api/v1/song/create` 提交。本地音频和公网音频均使用 `upload_type=audio` 上传，默认时长 15 秒至 10 分钟，已有文件可直接传 `--audio-upload-id`。相似度档位已下线，请移除 `--similarity`，改用 `--prompt` 描述要保留的风格、节奏或配器。

平台已下线歌曲扩写/续写；旧 `extend` 命令只返回下线提示，不上传文件或提交任务。已有任务可继续用 `status` 查询。

## 配置 API Key

先前往[音潮开放平台](https://platform.yinchaoyongxian.com/?register_channel=github)创建 API Key。请勿把密钥发到聊天、Issue、日志或提交记录中。

### 通用 Skill

SkillHub、ClawHub、skills.sh、Codex、Claude Code 和本地脚本优先使用环境变量：

```bash
export YINCHAO_API_KEY="你的 API Key"
```

需要持久化配置时，推荐使用用户级配置文件 `~/.config/yinchao/.env`；需要按项目隔离时，也可以使用当前目录的 `.env`：

```bash
# ~/.config/yinchao/.env
YINCHAO_API_KEY="你的 API Key"
```

其他可选方式：用 `--env-file /path/to/.env` 指定 dotenv 文件，或用 `YINCHAO_API_KEY_FILE` 指向仅含一行原始密钥的文件。读取优先级为：环境变量 → 密钥文件 → `--env-file` → 当前目录 `.env` → 用户级 `.env`。

请为密钥文件设置仅当前用户可读权限（如 `chmod 600`）；使用项目级 `.env` 时确认它已加入 `.gitignore`，不要把任何凭据文件提交到仓库。

### DeepSeek Harness Plugin

DSH Plugin 推荐使用 Harness credentials。编辑 `~/.dsh/.credentials.yaml`（设置了 `DSH_HOME` 时使用 `$DSH_HOME/.credentials.yaml`）：

```yaml
version: 1

refs:
  YINCHAO_API_KEY: "你的 API Key"
```

如果文件已存在，只需把 `YINCHAO_API_KEY` 加到现有的 `refs` 下。然后运行：

```bash
chmod 600 "${DSH_HOME:-$HOME/.dsh}/.credentials.yaml"
```

密钥由 Harness 读取并仅传给音潮子进程，修改后会在下一次操作时生效。

使用本地参考音频时，文件会上传至音潮开放平台用于本次创作。请只使用你有权使用的音频，并参阅[隐私政策](https://platform.yinchaoyongxian.com/privacy.html)与[服务条款](https://platform.yinchaoyongxian.com/terms.html)。

## 使用示例

```text
写一首温暖的中文民谣，木吉他和轻柔男声，主题是多年未见的朋友。
```

```text
把下面这段歌词谱成一首完整歌曲，保持歌词原文不变：……
```

```text
做一段轻快的原声吉他 BGM，温暖、松弛，适合咖啡馆使用，不要人声。
```

```text
参考 /path/to/reference.mp3 的律动和氛围创作一首新歌，但不要复刻旋律。
```

## 本地开发

Skill 位于 `skills/yinchao-ai-music`。仓库根目录同时包含 Codex 和 DSH Plugin 配置，两者共用该 Skill。

运行离线校验和测试：

```bash
python3 tools/validate_skill.py
python3 -m unittest discover -s tests -v
npm pack --dry-run
npx skills add . --list
```

在 DSH Web 中测试本地 Plugin：

```bash
pack_dir="$(mktemp -d)"
package_file="$(npm pack --pack-destination "$pack_dir" --silent)"
dsh plugin --profile web add "$pack_dir/$package_file"
dsh --profile web --dump-config
dsh web
```

本地调用（统一创作接口）：

```bash
python3 skills/yinchao-ai-music/scripts/yinchao_music.py create \
  --prompt "温暖的中文民谣，木吉他，轻柔男声" \
  --genre "民谣" \
  --instruments "木吉他" \
  --language "mandarin" \
  --gender "男声"
```

生成纯音乐：

```bash
python3 skills/yinchao-ai-music/scripts/yinchao_music.py create \
  --instrumental \
  --prompt "轻快的原声吉他 BGM，适合咖啡馆氛围" \
  --instruments "acoustic guitar"
```

脚本默认输出精简 JSON。使用 `--human` 可查看歌名、试听地址、歌曲 ID 和可用的歌词。用 `--audio-id` 传入某一版的 `songs[].song_id` 可直接参考该版，无需再次上传。纯音乐可以只传参考音频，人声歌曲还需提示词、歌词或图片。

使用 `--no-wait` 时，脚本立即返回任务 ID 和提交时已有的结果，包括失败或取消的版本。若查询时断线，保留任务 ID，用 `status --task-id "任务 ID"` 继续查询。若提交结果不明且未取得任务 ID，先核对平台任务记录，避免重复计费。

### 通用 Skill 的可选人声功能

用 `create --timbre-id` 指定本账号已有且获准使用的音色 UUID，可同时使用参考音频。需要新歌的逐字歌词时添加 `--lyric-timing`，两者默认关闭，均不适用于纯音乐。

```bash
python3 skills/yinchao-ai-music/scripts/yinchao_music.py create \
  --prompt "普通话民谣，主题是重逢" --lyric-timing --n 1
```

歌曲完成后，若 `lyric_timing_status` 为 `ready`，使用该版的 `lyric_timing_url` 下载逐字歌词 JSON。打轴失败仍可获取成品音频和普通歌词。

## 安全与许可

安全问题请参阅 [SECURITY.md](SECURITY.md)。公开反馈前请移除 API Key、任务 ID、私有音频地址和未发布歌词。

仓库代码采用 [MIT License](LICENSE)。许可证只适用于本仓库代码与 Skill 文件；平台服务、生成内容和品牌标识以音潮开放平台当时展示的条款为准。
