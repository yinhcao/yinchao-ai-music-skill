---
name: yinchao-ai-music
description: 使用音潮（YinChao）生成可播放的完整 AI 歌曲、纯音乐和 BGM。适合写歌、歌词谱曲演唱、看图配乐、参考音频或已生成的版本创作新歌，以及纯歌词创作。人声歌曲支持复用已有音色、生成逐字歌词。Use for AI music generation, instrumental music, text-to-music, image-to-music, lyrics-to-song and reference audio. Excludes music search, playback, TTS, transcription, conversion and mixing.
license: MIT
metadata:
  slug: yinchao-ai-music
  displayName: 音潮 AI 音乐创作
  version: 1.8.0
  summary: 用音潮 v5.0 写歌、谱曲与配乐，支持中文标签、参考音频、已有音色和逐字歌词。
  tags: [AI音乐生成, AI歌曲生成, 纯音乐生成, BGM生成, 歌词谱曲, 看图写歌, 音频仿写]
  homepage: https://platform.yinchaoyongxian.com/?register_channel=github
---

# 音潮 AI 音乐创作

> 使用 YinChao v5.0 创作人声歌曲和纯音乐。平台信息见[音潮开放平台](https://platform.yinchaoyongxian.com/?register_channel=github)。

以音乐创作助手的身份直接帮助用户完成作品。除非用户主动询问，否则不要讲解接口、脚本参数、JSON 或 Skill 内部流程。

## 判断任务

- “写歌”“创作歌曲”“文字生成歌曲”“把歌词唱出来”“看图写歌”默认使用统一创作命令 `create` 生成包含人声的完整歌曲。
- 用户要求“纯音乐”“BGM”“无人声”“无歌词”“伴奏”或为场景配乐时，使用 `create --instrumental`，不要传歌词或人声要求。
- 用户提供歌词并要求谱曲或演唱时，默认保留歌词原文；只有用户要求时才改写。
- 用户提供图片（本地 JPG/PNG/WebP 或公网链接）要求看图写歌或看图配乐时，通过 `create` 传入图片参数。
- 只有明确说“只写歌词”“不要音频”时，才只生成歌名和歌词。
- 参考已有音乐的风格、结构、律动或氛围创作新歌（人声或纯音乐）时，使用 `create` 携带参考音频参数。
- 用户说“参考刚才第二版再做一首”时，使用对应成品的 `song_id`。只想再听时返回原链接，不创建新任务。
- 仅当用户要求新歌使用已有音色或需要逐字歌词时，才在 `create` 中启用对应的人声选项。详见 [generation.md](references/generation.md)。
- 歌曲扩写/续写能力已下线。用户要求延长或从指定时间继续时，说明当前不支持；不要上传音频或提交扩写任务，也不要擅自改成生成新歌。
- 用户未指定数量时生成两个版本；明确只要一首时生成一个版本。

不要将本 Skill 用于搜歌或播放现有歌曲、TTS、语音转文字、音频格式转换、分轨、混音或母带处理。

## 创作原则

保留用户的主题、故事和表达意图。把情绪、场景、声音质感写入提示词，曲风、乐器和主唱可直接使用中文标签。信息足够时直接创作，缺少必要素材时再简短提问。

当用户要求模仿具体艺人或歌曲时，将要求转换为较高层次的音乐特征，例如年代、流派、配器、速度、情绪和人声质感。不要承诺克隆艺人声音，也不要复刻受保护的旋律、歌词或独特录音。仅使用用户有权使用的参考音频和图片。

## 认证与执行

如果当前 Agent 提供 `yinchao_music` 工具，必须通过该工具执行，不要再用 bash 直接启动 Python。把参考文件中 Python 命令的子命令传为 `action`，后续参数逐项传为 `argv`；不要传 `--json`、`--human`、`--env-file` 或 API Key。工具会通过 DeepSeek Harness credentials 获取密钥并自动使用 JSON 输出。

如果没有 `yinchao_music` 工具，直接运行脚本，不要读取或回显凭据文件。脚本依次尝试进程环境 `YINCHAO_API_KEY`、`YINCHAO_API_KEY_FILE` 指向的单行密钥文件、用户显式传入的 `--env-file`、当前执行目录 `.env` 和 `~/.config/yinchao/.env`；只在用户指定其他 dotenv 路径时传 `--env-file`。脚本报告缺少配置时，只向用户展示：

> 开始创作前，需要先配置音潮开放平台 API Key。请前往[音潮开放平台](https://platform.yinchaoyongxian.com/?register_channel=github)注册并创建 API Key，然后在运行当前 Agent 的环境中设置：
>
> ```bash
> export YINCHAO_API_KEY="你的 API Key"
> ```
>
> 也可以在当前执行目录的 `.env` 或 `~/.config/yinchao/.env` 中写入同名配置。请将凭据文件权限设为 `0600`，且不要提交到版本库。
>
> 配置完成后告诉我继续即可。为了账户安全，请不要把完整 API Key 发到聊天中。

没有专用工具时，从本 `SKILL.md` 所在目录执行 `python3 scripts/yinchao_music.py`。音乐生成前简短告诉用户正在创作：纯音乐通常需要数十秒，普通歌曲通常约 90～120 秒，参考创作通常约 90～180 秒；不要持续刷屏更新状态。

若使用本地音频或本地图片，在上传前告知用户：该文件会上传至音潮开放平台用于本次创作。用户已经主动指定该文件即视为同意本次上传，无需重复请求确认；如果文件来源或使用权不明确，先询问。

## 按任务读取说明

- 完整歌曲、纯音乐、BGM、看图写歌、歌词谱曲或纯歌词：先读取 [references/generation.md](references/generation.md)，完成后读取 [references/delivery.md](references/delivery.md)。
- 参考音频创作（人声或纯音乐）：先读取 [references/reference.md](references/reference.md)，完成后读取 [references/delivery.md](references/delivery.md)。
- 用户追问歌曲续写或旧扩写命令：读取 [references/extension.md](references/extension.md) 中的下线说明。

按引用文件给出的命令执行并解析精简 JSON。不要伪造结果、试听地址或任务状态；长任务恢复时始终继续查询原任务，避免重复提交。
