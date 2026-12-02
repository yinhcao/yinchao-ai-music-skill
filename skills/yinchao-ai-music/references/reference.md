# 参考音频创作

优先使用统一创作命令 `create`（YinChao v4.5，`POST /api/v1/song/create`），人声歌曲和纯音乐都可以携带参考音频，并可叠加歌名、歌词、图片与曲风/情绪/乐器标签。

## 参考来源（四选一）

- 本地 MP3/WAV 文件：`--audio-file`，最大 **100MB**、时长 30 秒至 8 分钟。文件会上传至音潮开放平台用于本次创作，执行前应按主说明告知用户。
- 无需登录即可访问的公网 HTTP/HTTPS 音频：`--audio-url`（脚本会自动调用 `/api/v1/file/upload-url` 转存到平台）。
- 音潮开放平台已生成的完成歌曲 ID：`--audio-id`。
- 已上传的参考音频文件 ID：`--audio-upload-id`。

仅使用用户有权使用的音频。把具体艺人或歌曲要求转换成流派、年代、配器、节奏、情绪和人声质感等音乐属性，不承诺克隆声音或复刻旋律、歌词与录音。

## v4.5 参考创作（推荐）

人声参考创作（提示词、歌词、图片至少提供一项，参考音频本身不算必填素材）：

```bash
python3 scripts/yinchao_music.py create \
  --audio-file "/绝对路径/reference.mp3" \
  --prompt "保留温暖的民谣木吉他氛围，唱一段关于老友重逢的中文歌" \
  --genre "folk" \
  --language "mandarin"
```

纯音乐参考创作（提示词、图片、曲风、乐器、情绪至少提供一项）：

```bash
python3 scripts/yinchao_music.py create \
  --instrumental \
  --audio-url "https://example.com/reference.mp3" \
  --prompt "延续这段音频的松弛律动，做成适合夜间阅读的纯音乐 BGM"
```

v4.5 参考创作支持最多 3000 字符提示词与 5000 字符歌词，没有相似度参数。用户明确只要一首时添加 `--n 1`；否则默认生成两个版本。

## 旧版 v3.5 仿写（仅在明确要求相似度档位时使用）

如果用户明确要求按旧版相似度档位（`0.2` / `0.8` / `1.3` / `1.5`）仿写，仍可使用兼容命令 `reference`（v3.5，提示词最多 1000 字符、歌词最多 3000 字符）：

```bash
python3 scripts/yinchao_music.py reference \
  --audio-file "/绝对路径/reference.mp3" \
  --prompt "希望保留和改变的风格、律动、结构与情绪" \
  --similarity 0.8
```
