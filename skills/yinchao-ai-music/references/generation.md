# 创作歌曲、纯音乐和歌词

用 `create` 调用 YinChao v5.0 的 `POST /api/v1/song/create`。默认生成两个版本，用户只要一首时加 `--n 1`。旧命令 `song`、`instrumental` 仍可用。

## 人声歌曲

提示词、歌词、图片至少提供一项。只有曲风、声部、音色或参考音频时，先了解用户想唱的内容。把情绪和唱法写入提示词。

```bash
python3 scripts/yinchao_music.py create \
  --prompt "写一首关于老友重逢的歌，主歌像聊天，副歌温暖明亮" \
  --language mandarin --genre 民谣 --instruments 木吉他,钢琴 --gender 男声
```

- 自动写词时省略 `--lyric`。语言可用 `--language mandarin` 等指定，最多 32 字符。默认写完整歌词，需要短副歌和结尾时加 `--lyrics-mode snippet`。
- 已有定稿时原样传入 `--lyric`，保留用字和分行，唱法放在 `--prompt` 中。此时省略自动写词参数。歌词最多 5000 字符，超长先与用户协商。段落标签外至少有一个文字或数字。只有标签、标点或表情时先请用户补充唱词。
- 提示词最多 3000 字符，歌名最多 100 字符。只给歌词也可以创作。

```bash
python3 scripts/yinchao_music.py create \
  --lyric "用户提供的完整歌词" --title "可选歌名" --prompt "普通话演唱，轻声起唱，副歌加入弦乐"
```

## 看图创作

人声或纯音乐都可以只给一张图片。使用 `--image-file`、`--image-url` 或 `--image-id` 之一。支持静态 JPG/JPEG、PNG、WebP，最大 10 MB，链接需为公网 HTTP(S) 直链。

```bash
python3 scripts/yinchao_music.py create \
  --image-file "/绝对路径/scene.png" --prompt "让副歌呼应画面中的色彩"
```

## 纯音乐或 BGM

加 `--instrumental`，提示词、图片、曲风、乐器、[参考音频](reference.md) 中任一项即可。省略歌词、声部、音色、逐字歌词与自动写词参数。

```bash
python3 scripts/yinchao_music.py create --instrumental \
  --prompt "轻快松弛的咖啡馆配乐，给旁白留空间" \
  --genre folk --instruments "acoustic guitar"
```

## 曲风、乐器与主唱

- `--genre` 最多 3 个不同曲风，例如 `流行`、`folk`、`爵士`、`hiphop`、`ambient`。
- `--instruments` 最多 4 件不同乐器，例如 `钢琴`、`木吉他`、`electric bass`、`二胡`、`古筝`。古琴、和声或特殊音效等自由描述写入提示词。
- `--gender` 单选 `male`、`female`、`child`，也支持男声、女声、童声。主唱不占乐器名额。纯音乐省略主唱与和声。

曲风和乐器可重复传参，也可用中英文逗号分隔。兼容旧调用时，每类最多接收 10 项，每项最多 50 字符。脚本按输入顺序转换别名并去重。旧 `--mood`、非标准及超额描述会在 3000 字符内尽量整项补入提示词，保留原提示词全文。重要要求请直接写在提示词里。

## 可选人声功能

仅在用户明确需要时使用，可以组合，也可以和参考音频同时使用。

- `--timbre-id` 使用本账号已有且获准使用的音色 UUID。缺少 ID 时请用户提供，不用歌曲 ID 或上传文件 ID 代替。此命令不提取音色。
- `--lyric-timing` 为新生成的人声歌曲请求逐字歌词 JSON，默认关闭。只查询旧任务无法补打轴。用户只要已有歌词时不要为此重新生成歌曲。

```bash
python3 scripts/yinchao_music.py create \
  --prompt "普通话民谣，轻声唱出雨后的街道" --lyric-timing --n 1
```

按 [交付说明](delivery.md) 逐版返回成品和可用的逐字歌词。

## 只写歌词

仅在用户明确只要歌词、不需要音频时运行。提示词最多 2000 字符。生成歌曲时无需预先调用此接口。

```bash
python3 scripts/yinchao_music.py lyrics --prompt "整理后的歌词创作提示"
```
