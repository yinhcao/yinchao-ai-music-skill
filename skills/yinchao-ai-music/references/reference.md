# 参考音频创作

优先使用统一创作命令 `create`（YinChao v5.0，`POST /api/v1/song/create`）。人声和纯音乐都可搭配图片、歌名、曲风与乐器。情绪和希望保留的音乐特征写进提示词。标签及可选人声参数见 [generation.md](generation.md)。

## 参考来源（四选一）

- 本地 MP3/WAV 文件：`--audio-file`，最大 **100MB**，默认时长 15 秒至 10 分钟。文件会上传至音潮开放平台用于本次创作，执行前应按主说明告知用户。
- 无需登录即可访问的公网 HTTP/HTTPS 音频：`--audio-url`（脚本会自动调用 `/api/v1/file/upload-url` 转存到平台）。
- 音潮开放平台已生成的完成歌曲 ID：`--audio-id`。
- 已上传的参考音频文件 ID：`--audio-upload-id`。

本地文件和公网链接都按 `upload_type=audio` 上传，脚本将返回的文件 ID 填入 `reference_audio`。两个 ID 选项使用当前账号已有的资源，无需重复上传。

“参考上一版”时，选择对应成品的 `song_id` 传给 `--audio-id`。多版且指向不明时先问用哪一版。没有成品 ID 但有任务 ID 时，可用 `status` 查询原任务。不要用任务 ID、音色 ID 或试听地址代替歌曲 ID。

仅使用用户有权使用的音频。把具体艺人或歌曲要求转换成流派、年代、配器、节奏、情绪和人声质感等音乐属性，不承诺克隆声音或复刻旋律、歌词与录音。

## v5.0 参考创作（推荐）

人声参考创作（提示词、歌词、图片至少提供一项，参考音频本身不算必填素材）：

```bash
python3 scripts/yinchao_music.py create \
  --audio-file "/绝对路径/reference.mp3" \
  --prompt "保留温暖的民谣木吉他氛围，唱一段关于老友重逢的中文歌" \
  --genre "folk" \
  --language "mandarin"
```

纯音乐可以只用参考音频，不传歌词或人声选项。例如复用上一首已完成的作品，只生成一版。

```bash
python3 scripts/yinchao_music.py create --instrumental --audio-id "所选成品的歌曲 ID" --n 1
```

需要指定新用途时可补充提示词。

```bash
python3 scripts/yinchao_music.py create \
  --instrumental \
  --audio-url "https://example.com/reference.mp3" \
  --prompt "延续这段音频的松弛律动，做成适合夜间阅读的纯音乐 BGM"
```

参考创作支持最多 3000 字符提示词和 5000 字符歌词。用户明确只要一首时添加 `--n 1`，否则默认生成两个版本。

旧命令 `reference` 也使用 v5.0 统一创作接口。相似度档位已下线。不要传 `--similarity`，请在 `--prompt` 中写明要保留或改变的节奏、配器和情绪。
