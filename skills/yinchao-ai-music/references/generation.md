# 统一创作（完整歌曲、纯音乐、看图写歌）与纯歌词

使用统一创作接口 `POST /api/v1/song/create`（YinChao v4.5），通过 `create` 子命令完成人声歌曲、纯音乐、看图写歌与歌词谱曲；纯歌词使用 `lyrics` 子命令。旧子命令 `song`、`instrumental` 仍保留兼容。

## 创作完整歌曲（人声）

根据用户需求整理提示词及可选结构化参数后运行：

```bash
python3 scripts/yinchao_music.py create \
  --prompt "整理后的创作提示" \
  --language "mandarin" \
  --genre "pop" \
  --mood "warm" \
  --instruments "acoustic guitar" \
  --gender "Male"
```

用户提供现成歌词时原样传入（只有歌词、不传提示词也可以创作）：

```bash
python3 scripts/yinchao_music.py create \
  --prompt "曲风、节奏、情绪、配器和演唱要求" \
  --lyric "用户提供的完整歌词" \
  --title "可选歌名"
```

看图写歌（本地 JPG/PNG/WebP ≤10MB 或公网 HTTP/HTTPS 图片链接，只给图片也可以创作）：

```bash
python3 scripts/yinchao_music.py create \
  --image-file "/绝对路径/scene.png" \
  --prompt "可选的补充风格要求"
```

- 必填条件：`--prompt`、`--lyric`、图片（`--image-file` / `--image-url` / `--image-id`）至少提供一项。
- 参数上限：`--prompt` 最多 3000 字符；`--lyric` 最多 5000 字符；`--title` 最多 100 字符；`--language`、`--gender` 最多 32 字符；`--genre`、`--mood`、`--instruments` 各最多 10 项（可重复传或用逗号分隔），每项最多 50 字符。
- `--lyrics-mode` 可选 `full`（完整歌词，默认）或 `snippet`（约八句副歌片段）；已传 `--lyric` 时不生效。
- 用户明确只要一首时添加 `--n 1`；否则默认生成两个版本。

## 创作纯音乐或 BGM

用户明确要纯音乐、BGM、无人声配乐或伴奏时添加 `--instrumental`（不能传 `--lyric`）：

```bash
python3 scripts/yinchao_music.py create \
  --instrumental \
  --prompt "轻快的原声吉他 BGM，温暖、松弛，适合咖啡馆氛围" \
  --genre "folk" \
  --instruments "acoustic guitar" \
  --mood "warm"
```

- 必填条件：`--prompt`、图片、`--genre`、`--instruments`、`--mood` 至少提供一项（例如只传 `--instrumental --instruments "piano"` 或只传 `--instrumental --image-file ...`）。
- 不要传 `--lyric` 或人声要求；用户明确只要一首时添加 `--n 1`。

## 推荐标签取值（v4.5 原生识别）

以下英文取值可直接进入模型；其他自由值也会受理（按别名归一或自动写入描述）：

- **`--genre`**：`pop`, `rock`, `electronic`, `hiphop`, `rnb`, `soul`, `jazz`, `blues`, `country`, `folk`, `classical`, `opera`, `orchestral`, `soundtrack`, `ambient`, `experimental`, `alternative`, `indie`, `metal`, `punk`, `reggae`, `latin`, `world`, `dance`, `disco`, `funk`, `newage`, `techno`, `house`, `trance`, `dubstep`, `drumandbass`, `triphop`, `electropop`, `8bit`, `lofi`, `chiptune`, `postrock`, `choir`
- **`--instruments`**：`lead vocal`, `backing vocal`, `acoustic guitar`, `electric guitar`, `ukulele`, `mandolin`, `bass`, `synth bass`, `piano`, `electric piano`, `organ`, `accordion`, `harp`, `violin`, `cello`, `strings section`, `flute`, `saxophone`, `harmonica`, `brass section`, `orchestra`, `drum kit`, `percussion`, `mallet percussion`, `synthesizer`, `sound fx`（纯音乐自动忽略人声项）
- **`--mood` / `--language` / `--gender`**：自由文本，如 `--mood "warm"`、`--language "mandarin"` / `"english"` / `"cantonese"` / `"japanese"`、`--gender "Female"` / `"Male"`。

## 只写歌词

仅在用户明确不要音频时运行：

```bash
python3 scripts/yinchao_music.py lyrics \
  --prompt "整理后的歌词创作提示"
```

歌词生成接口的提示词最多 2000 个字符。不要为了生成歌曲而先单独调用歌词接口；完整歌曲结果本身已包含歌词。
