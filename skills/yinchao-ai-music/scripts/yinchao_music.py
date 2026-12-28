#!/usr/bin/env python3
"""调用音潮开放平台创作歌曲、纯音乐或歌词，支持图片、风格标签与参考音频。"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from http.client import HTTPException
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen
from uuid import UUID, uuid4


CHANNEL = "github"
CHANNEL_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
DEFAULT_BASE_URL = "https://open.yinchaoyongxian.com"
DEFAULT_REFERENCE_PROMPT = "参考这段音频的整体风格和结构，创作一首新歌"
SIMILARITY_UNAVAILABLE = "参考创作不再支持 --similarity，请移除此参数，用 --prompt 描述希望保留或改变的音乐特征"
DEFAULT_LYRIC_SONG_PROMPT = "根据提供的歌词创作并演唱一首完整歌曲，不改写歌词"
EXTENSION_UNAVAILABLE = "音潮开放平台已下线歌曲扩写/续写能力，无法提交新任务；已有任务可用 status 查询"
SUBMISSION_UNKNOWN = "无法确认任务是否已提交。请先核对平台任务记录，不要重复提交，以免重复计费。"
TERMINAL_STATUSES = {"done", "fail", "cancelled"}
MAX_UPLOAD_BYTES = 100 * 1024 * 1024
MAX_IMAGE_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_LABELS = 10
MAX_LABEL_LENGTH = 50
MAX_CREDENTIAL_FILE_BYTES = 1024 * 1024
API_KEY_ENV = "YINCHAO_API_KEY"
API_KEY_FILE_ENV = "YINCHAO_API_KEY_FILE"
ALLOWED_AUDIO_TYPES = {
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
}
ALLOWED_IMAGE_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}

# 对齐开放平台 src/api/song_labels.json。各渠道分发单文件脚本，运行时无需其他仓库。
MAX_PROMPT = 3000
MAX_GENRES = 3
MAX_INSTRUMENTS = 4
LYRIC_TAG = re.compile(r"[\[【［〔〖][^\[\]【】［］〔〕〖〗\n]*[\]】］〕〗]")
GENRES = {
    "pop": "流行",
    "rock": "摇滚",
    "electronic": "电子",
    "hiphop": "嘻哈/说唱",
    "rnb": "R&B",
    "soul": "灵魂乐",
    "jazz": "爵士",
    "blues": "布鲁斯",
    "country": "乡村",
    "folk": "民谣",
    "classical": "古典",
    "opera": "歌剧",
    "orchestral": "管弦乐",
    "soundtrack": "配乐/原声",
    "ambient": "氛围",
    "experimental": "实验",
    "alternative": "另类",
    "indie": "独立",
    "metal": "金属",
    "punk": "朋克",
    "reggae": "雷鬼",
    "latin": "拉丁",
    "world": "世界音乐",
    "dance": "舞曲",
    "disco": "迪斯科",
    "funk": "放克",
    "newage": "新世纪",
    "techno": "铁克诺",
    "house": "浩室",
    "trance": "迷幻舞曲",
    "dubstep": "回响贝斯",
    "drumandbass": "鼓打贝斯",
    "triphop": "神游舞曲",
    "electropop": "电子流行",
    "8bit": "8位芯片",
    "lofi": "低保真",
    "chiptune": "芯片音乐",
    "postrock": "后摇滚",
    "choir": "合唱",
}
INSTRUMENTS = {
    "acoustic guitar": "民谣吉他",
    "nylon guitar": "古典吉他",
    "electric guitar": "经典电吉他",
    "electric guitar clean": "清音电吉他",
    "electric guitar distortion": "失真电吉他",
    "ukulele": "尤克里里",
    "banjo": "班卓琴",
    "mandolin": "曼陀林",
    "sitar": "西塔琴",
    "electric bass": "电贝斯",
    "acoustic bass": "原声贝斯",
    "synth bass": "合成贝斯",
    "piano": "钢琴",
    "electric piano clavinet": "击弦电钢琴",
    "pipe organ": "管风琴",
    "hammond organ": "电风琴",
    "harpsichord": "羽管键琴",
    "accordion": "手风琴",
    "harp": "竖琴",
    "violin": "小提琴",
    "cello": "大提琴",
    "strings section": "弦乐组",
    "flute": "长笛",
    "oboe": "双簧管",
    "woodwind section": "木管组",
    "saxophone": "萨克斯",
    "bagpipes": "风笛",
    "trumpet": "小号",
    "trombone": "长号",
    "french horn": "圆号",
    "brass section": "铜管组",
    "guzheng": "古筝",
    "pipa": "琵琶",
    "erhu": "二胡",
    "dizi": "笛子",
    "xiao": "箫",
    "suona": "唢呐",
    "hulusi": "葫芦丝",
    "morin khuur": "马头琴",
    "shakuhachi": "尺八",
    "koto": "日本筝",
    "shamisen": "三味线",
    "drum kit": "架子鼓",
    "drum machine": "鼓机",
    "percussion": "打击乐",
    "timpani": "定音鼓",
    "chinese drum": "中国鼓",
    "taiko": "太鼓",
    "hand drum": "手鼓",
    "marimba": "马林巴",
    "tambourine": "铃鼓",
    "shaker maraca": "沙锤",
    "handpan": "手碟",
    "synth lead": "合成器主音",
    "synth pad": "合成器铺底",
    "synth keys": "合成器键盘",
    "rhodes wurlitzer": "经典电钢琴",
    "harmonica melodica": "口琴类",
    "tin whistle recorder": "哨口笛",
    "metal bar mechanical bell": "木琴及钟琴类",
}
GENDERS = {
    "male": "男声",
    "female": "女声",
    "child": "童声",
}


@dataclass
class YinchaoAPIError(Exception):
    status: int | None
    detail: str

    def __str__(self) -> str:
        if self.status is None:
            return self.detail
        return f"HTTP {self.status}: {self.detail}"


def _read_credential_file(path: Path, *, label: str) -> str:
    path = path.expanduser()
    try:
        if not path.is_file():
            raise ValueError(f"{label}不是文件：{path}")
        if path.stat().st_size > MAX_CREDENTIAL_FILE_BYTES:
            raise ValueError(f"{label}过大：{path}")
        return path.read_text(encoding="utf-8-sig")
    except ValueError:
        raise
    except OSError as exc:
        raise ValueError(f"无法读取{label}：{path}（{exc}）") from None


def _parse_dotenv_value(raw: str, *, path: Path, line_number: int) -> str:
    value = raw.strip()
    if not value:
        return ""

    if value[0] not in {"'", '"'}:
        comment = re.search(r"\s+#", value)
        return (value[: comment.start()] if comment else value).rstrip()

    quote = value[0]
    escaped = False
    characters: list[str] = []
    closing_index: int | None = None
    for index, character in enumerate(value[1:], start=1):
        if quote == '"' and escaped:
            if character not in {'"', "\\"}:
                characters.append("\\")
            characters.append(character)
            escaped = False
            continue
        if quote == '"' and character == "\\":
            escaped = True
            continue
        if character == quote:
            closing_index = index
            break
        characters.append(character)

    if escaped:
        characters.append("\\")
    if closing_index is None:
        raise ValueError(f"dotenv 引号未闭合：{path}:{line_number}")

    trailing = value[closing_index + 1 :].strip()
    if trailing and not trailing.startswith("#"):
        raise ValueError(f"dotenv 值后存在无效内容：{path}:{line_number}")
    return "".join(characters)


def _read_dotenv_api_key(path: Path) -> str:
    text = _read_credential_file(path, label="dotenv 文件")
    api_key = ""
    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        name, separator, raw_value = line.partition("=")
        if name.strip() != API_KEY_ENV:
            continue
        if not separator:
            raise ValueError(f"dotenv 缺少等号：{path}:{line_number}")
        api_key = _parse_dotenv_value(
            raw_value,
            path=path,
            line_number=line_number,
        ).strip()
    return api_key


def _read_raw_api_key(path: Path) -> str:
    api_key = _read_credential_file(path, label="API Key 文件").strip()
    if not api_key:
        raise ValueError(f"API Key 文件为空：{path.expanduser()}")
    if "\n" in api_key or "\r" in api_key:
        raise ValueError(
            f"API Key 文件只能包含一行原始密钥：{path.expanduser()}"
        )
    return api_key


def _resolve_api_key(
    *,
    env_file: str | None = None,
    environ: Mapping[str, str] | None = None,
    cwd: Path | None = None,
    home: Path | None = None,
) -> str:
    environ = os.environ if environ is None else environ

    api_key = environ.get(API_KEY_ENV, "").strip()
    if api_key:
        return api_key

    api_key_file = environ.get(API_KEY_FILE_ENV, "").strip()
    if api_key_file:
        return _read_raw_api_key(Path(api_key_file))

    if env_file:
        path = Path(env_file).expanduser()
        api_key = _read_dotenv_api_key(path)
        if not api_key:
            raise ValueError(f"dotenv 文件中缺少非空 {API_KEY_ENV}：{path}")
        return api_key

    cwd = Path.cwd() if cwd is None else cwd
    home = Path.home() if home is None else home
    candidates = (cwd / ".env", home / ".config" / "yinchao" / ".env")
    visited: set[Path] = set()
    for path in candidates:
        path = path.expanduser()
        try:
            identity = path.resolve()
        except OSError:
            identity = path.absolute()
        if identity in visited or not path.exists():
            continue
        visited.add(identity)
        api_key = _read_dotenv_api_key(path)
        if api_key:
            return api_key
    return ""


def _read_error_detail(error: HTTPError) -> str:
    try:
        raw = error.read()
    except (OSError, HTTPException):
        return "连接中断，未能读取完整的错误信息"
    text = raw.decode("utf-8", errors="replace").strip()
    if not text:
        return "请求失败，服务端未返回错误详情"
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return text[:500]
    if isinstance(data, dict):
        detail = data.get("detail") or data.get("message") or data.get("error")
        if detail:
            return str(detail)
    return json.dumps(data, ensure_ascii=False)


def _request_json(
    method: str,
    path: str,
    api_key: str,
    *,
    payload: dict[str, Any] | None = None,
    query: dict[str, str] | None = None,
    base_url: str = DEFAULT_BASE_URL,
    timeout: float = 60,
    retry_get: int = 0,
) -> dict[str, Any]:
    url = f"{base_url.rstrip('/')}{path}"
    if query:
        url = f"{url}?{urlencode(query)}"

    body = None
    if payload is not None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    attempts = retry_get + 1 if method == "GET" else 1
    for attempt in range(attempts):
        request = Request(
            url,
            data=body,
            method=method,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Channel": CHANNEL,
            },
        )
        try:
            with urlopen(request, timeout=timeout) as response:
                raw = response.read()
        except HTTPError as exc:
            detail = _read_error_detail(exc)
            if (
                method == "GET"
                and exc.code in {429, 500, 502, 503, 504}
                and attempt + 1 < attempts
            ):
                time.sleep(2**attempt)
                continue
            raise YinchaoAPIError(exc.code, detail) from None
        except (OSError, HTTPException) as exc:
            if method == "GET" and attempt + 1 < attempts:
                time.sleep(2**attempt)
                continue
            raise YinchaoAPIError(
                None,
                f"网络请求失败: {exc.reason if isinstance(exc, URLError) else exc}",
            ) from None

        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise YinchaoAPIError(None, "服务端返回了无法解析的响应") from None
        if not isinstance(data, dict):
            raise YinchaoAPIError(None, "服务端返回的数据格式不正确")
        return data

    raise YinchaoAPIError(None, "请求失败")


def _validate_prompt(prompt: str, *, max_length: int) -> str:
    prompt = prompt.strip()
    if not prompt:
        raise ValueError("提示词不能为空")
    if len(prompt) > max_length:
        raise ValueError(f"提示词不能超过 {max_length} 个字符")
    return prompt


def _validate_lyric(lyric: str, *, max_length: int = 5000) -> str:
    lyric = lyric.strip()
    if len(lyric) > max_length:
        raise ValueError(f"歌词不能超过 {max_length} 个字符")
    if lyric and not any(ch.isalnum() for ch in LYRIC_TAG.sub("", lyric)):
        raise ValueError("歌词须在段落标签外包含唱词，自动写词请省略 --lyric")
    return lyric


def _validate_count(count: int) -> None:
    if count not in {1, 2}:
        raise ValueError("歌曲数量只能是 1 或 2")


def _validate_public_url(raw_url: str, *, label: str = "文件") -> str:
    raw_url = raw_url.strip()
    parsed = urlparse(raw_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"{label} URL 必须是可公开访问的 HTTP 或 HTTPS 地址")
    if len(raw_url) > 2048:
        raise ValueError(f"{label} URL 不能超过 2048 个字符")
    return raw_url


def _parse_labels(values: Sequence[str] | None, *, label: str) -> list[str]:
    items: list[str] = []
    for raw in values or ():
        for part in re.split(r"[,，]", raw):
            cleaned = part.strip()
            if cleaned:
                items.append(cleaned)
    if len(items) > MAX_LABELS:
        raise ValueError(f"{label}最多 {MAX_LABELS} 项")
    if any(len(item) > MAX_LABEL_LENGTH for item in items):
        raise ValueError(f"{label}每项不能超过 {MAX_LABEL_LENGTH} 个字符")
    return items


def _label_key(value: str) -> str:
    value = value.strip().casefold().removesuffix(" music").replace("&", "and")
    return re.sub(r"[\s_.'’·-]+", "", value)


def _label_lookup(
    labels: dict[str, str], aliases: dict[str, list[str]]
) -> dict[str, str]:
    return {
        _label_key(alias): name
        for name, display in labels.items()
        for alias in (name, display, *aliases.get(name, []))
    }


# 沿用 MCP 的旧标签映射。无法准确对应的描述放回提示词。
_GENRES = _label_lookup(
    GENRES,
    {
        "alternative": ["alternative rock"],
        "rock": ["art rock", "hard rock", "pop rock", "摇滚乐"],
        "classical": [
            "art song",
            "chamber",
            "contemporary classical",
            "modern classical",
            "古典乐",
        ],
        "choir": ["choral"],
        "soundtrack": ["cinematic", "film score", "配乐", "原声"],
        "jazz": ["cool jazz"],
        "dance": ["dance pop"],
        "electronic": ["edm", "electronic&edm", "电子乐"],
        "indie": ["indie folk", "indie pop"],
        "hiphop": [
            "jazz hip hop",
            "melodic rap",
            "pop rap",
            "rap",
            "trap",
            "嘻哈",
            "说唱",
        ],
        "opera": ["musicals and operas"],
        "soul": ["neo soul"],
        "punk": ["punk rock"],
        "metal": ["symphonic metal"],
        "electropop": ["synth pop"],
        "folk": ["urban folk"],
        "pop": ["流行乐"],
        "ambient": ["氛围音乐"],
    },
)
_INSTRUMENTS = _label_lookup(
    INSTRUMENTS,
    {
        "electric bass": ["bass", "e bass", "贝斯"],
        "harmonica melodica": ["harmonica", "melodica", "口琴"],
        "marimba": ["mallet percussion", "xylophone"],
        "acoustic guitar": ["ac guitar", "acoustic gtr", "木吉他", "原声吉他"],
        "electric guitar": ["e guitar", "电吉他"],
        "electric guitar clean": ["e guitar clean", "clean guitar"],
        "electric guitar distortion": [
            "e guitar distortion",
            "distorted guitar",
            "distortion guitar",
        ],
        "acoustic bass": ["upright bass"],
        "electric piano clavinet": ["clavinet"],
        "rhodes wurlitzer": ["rhodes", "wurlitzer"],
        "hammond organ": ["hammond"],
        "pipe organ": ["church organ"],
        "strings section": [
            "string",
            "string section",
            "strings",
            "strings ensemble",
            "弦乐",
        ],
        "brass section": ["brass", "horn"],
        "woodwind section": ["woodwind", "woodwinds"],
        "saxophone": ["sax"],
        "flute": ["long笛"],
        "tin whistle recorder": ["recorder", "tin whistle"],
        "drum kit": [
            "african kit",
            "asian kit",
            "drum set",
            "drums",
            "e drum",
            "latin kit",
            "orchestral kit",
        ],
        "percussion": [
            "bass drum",
            "cymbal",
            "perc",
            "snare",
            "synth percussion",
            "大鼓",
        ],
        "hand drum": ["bongo", "conga"],
        "shaker maraca": ["maraca", "maracas", "shaker"],
        "metal bar mechanical bell": [
            "celesta",
            "glockenspiel",
            "music box",
            "vibraphone",
        ],
        "synth pad": ["pad"],
        "dizi": ["竹笛"],
    },
)
_GENDERS = _label_lookup(
    GENDERS,
    {
        "male": ["lead vocal male", "男主唱", "male vocal", "male vocals", "男"],
        "female": [
            "lead vocal female",
            "女主唱",
            "female vocal",
            "female vocals",
            "女",
        ],
        "child": [
            "lead vocal child",
            "童声主唱",
            "child vocal",
            "child vocals",
            "儿童声",
        ],
    },
)

_VOCALS = {
    "leadvocal",
    "leadvocals",
    "backingvocal",
    "backingvocals",
    "vocal",
    "vocals",
    "主唱",
    "人声",
    "和声",
    "伴唱",
}


def _select_labels(
    items: list[str], lookup: dict[str, str], limit: int
) -> tuple[list[str], list[str]]:
    selected: list[str] = []
    extra: list[str] = []
    seen: set[str] = set()
    for item in items:
        name = lookup.get(_label_key(item))
        identity = name or item.casefold()
        if identity in seen:
            continue
        seen.add(identity)
        if name and len(selected) < limit:
            selected.append(name)
        else:
            extra.append(item)
    return selected, extra


def _song_style(
    *,
    prompt: str,
    instrumental: bool,
    genre: list[str],
    mood: list[str],
    instruments: list[str],
    gender: str,
) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    genres, extra_genres = _select_labels(genre, _GENRES, MAX_GENRES)
    # 旧调用可能把主唱混在乐器里。显式声部优先，主唱不占乐器名额。
    voice = _GENDERS.get(_label_key(gender))
    extra_gender = [gender] if gender and not instrumental and not voice else []
    music = []
    for item in instruments:
        key = _label_key(item)
        if lead := _GENDERS.get(key):
            voice = voice or lead
        elif not (instrumental and key in _VOCALS):
            music.append(item)
    selected, extra_instruments = _select_labels(music, _INSTRUMENTS, MAX_INSTRUMENTS)
    if genres:
        fields["genre"] = genres
    if selected:
        fields["instruments"] = selected
    if voice and not instrumental:
        fields["gender"] = voice

    # v5.0 拒绝 mood。原提示词优先，剩余空间只追加完整描述。
    for label, items in (
        ("情绪", mood),
        ("演唱声部", extra_gender),
        ("曲风", extra_genres),
        ("乐器", extra_instruments),
    ):
        separator = ("\n" if prompt else "") + label + "为 "
        for item in dict.fromkeys(items):
            if len(prompt) + len(separator) + len(item) <= MAX_PROMPT:
                prompt += separator + item
                separator = "、"
    if prompt:
        fields["prompt"] = prompt
    return fields


def _upload_local_file(
    file_path: str,
    api_key: str,
    *,
    upload_type: str,
    allowed_types: Mapping[str, str],
    max_bytes: int,
    label: str,
    formats_label: str,
    filename_stem: str,
    base_url: str = DEFAULT_BASE_URL,
    progress: bool = True,
) -> str:
    path = Path(file_path).expanduser()
    if not path.is_file():
        raise ValueError(f"找不到{label}文件：{path}")

    suffix = path.suffix.lower()
    content_type = allowed_types.get(suffix)
    if not content_type:
        raise ValueError(f"本地{label}仅支持 {formats_label} 格式")
    try:
        file_size = path.stat().st_size
    except OSError as exc:
        raise ValueError(f"无法读取{label}文件信息：{exc}") from None
    max_mb = max_bytes // (1024 * 1024)
    if file_size > max_bytes:
        raise ValueError(f"{label}文件大小不能超过 {max_mb}MB")
    boundary = f"----YinchaoSkill{uuid4().hex}"
    filename = f"{filename_stem}{suffix}"
    try:
        file_data = path.read_bytes()
    except OSError as exc:
        raise ValueError(f"无法读取{label}文件：{exc}") from None
    body = b"".join(
        [
            f"--{boundary}\r\n".encode(),
            (
                'Content-Disposition: form-data; name="file"; '
                f'filename="{filename}"\r\n'
            ).encode(),
            f"Content-Type: {content_type}\r\n\r\n".encode(),
            file_data,
            b"\r\n",
            f"--{boundary}\r\n".encode(),
            b'Content-Disposition: form-data; name="upload_type"\r\n\r\n',
            upload_type.encode(),
            b"\r\n",
            f"--{boundary}--\r\n".encode(),
        ]
    )
    request = Request(
        f"{base_url.rstrip('/')}/api/v1/file/upload",
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Content-Length": str(len(body)),
            "Accept": "application/json",
            "Channel": CHANNEL,
        },
    )

    if progress:
        print(f"[音潮] 正在上传{label}", end="", file=sys.stderr, flush=True)
    try:
        with urlopen(request, timeout=120) as response:
            raw = response.read()
    except HTTPError as exc:
        if progress:
            print(" 失败", file=sys.stderr, flush=True)
        raise YinchaoAPIError(exc.code, _read_error_detail(exc)) from None
    except (OSError, HTTPException) as exc:
        if progress:
            print(" 失败", file=sys.stderr, flush=True)
        detail = exc.reason if isinstance(exc, URLError) else exc
        raise YinchaoAPIError(None, f"{label}上传失败: {detail}") from None

    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        if progress:
            print(" 失败", file=sys.stderr, flush=True)
        raise YinchaoAPIError(None, f"{label}上传接口返回了无法解析的响应") from None
    upload_id = str(data.get("id") or "") if isinstance(data, dict) else ""
    if not upload_id:
        if progress:
            print(" 失败", file=sys.stderr, flush=True)
        raise YinchaoAPIError(None, f"{label}上传响应中缺少文件 ID")
    if progress:
        print(" 完成", file=sys.stderr, flush=True)
    return upload_id


def upload_audio_file(
    file_path: str,
    api_key: str,
    *,
    upload_type: str = "audio",
    base_url: str = DEFAULT_BASE_URL,
    progress: bool = True,
) -> str:
    if upload_type != "audio":
        raise ValueError("音频上传请使用 audio，歌曲扩写已下线")
    return _upload_local_file(
        file_path,
        api_key,
        upload_type=upload_type,
        allowed_types=ALLOWED_AUDIO_TYPES,
        max_bytes=MAX_UPLOAD_BYTES,
        label="音频",
        formats_label="MP3 或 WAV",
        filename_stem="audio",
        base_url=base_url,
        progress=progress,
    )


def upload_image_file(
    file_path: str,
    api_key: str,
    *,
    base_url: str = DEFAULT_BASE_URL,
    progress: bool = True,
) -> str:
    return _upload_local_file(
        file_path,
        api_key,
        upload_type="image",
        allowed_types=ALLOWED_IMAGE_TYPES,
        max_bytes=MAX_IMAGE_UPLOAD_BYTES,
        label="图片",
        formats_label="JPG、PNG 或 WebP",
        filename_stem="image",
        base_url=base_url,
        progress=progress,
    )


def upload_media_url(
    url: str,
    api_key: str,
    *,
    upload_type: str,
    base_url: str = DEFAULT_BASE_URL,
    progress: bool = True,
) -> str:
    if upload_type not in {"audio", "image"}:
        raise ValueError("URL 上传仅支持 audio 或 image 类型")
    label = "图片" if upload_type == "image" else "音频"
    validated = _validate_public_url(url, label=label)
    if progress:
        print(f"[音潮] 正在转存{label}链接", end="", file=sys.stderr, flush=True)
    try:
        data = _request_json(
            "POST",
            "/api/v1/file/upload-url",
            api_key,
            payload={"upload_type": upload_type, "url": validated},
            base_url=base_url,
            timeout=120,
        )
    except YinchaoAPIError:
        if progress:
            print(" 失败", file=sys.stderr, flush=True)
        raise
    upload_id = str(data.get("id") or "")
    if not upload_id:
        if progress:
            print(" 失败", file=sys.stderr, flush=True)
        raise YinchaoAPIError(None, f"{label}转存响应中缺少文件 ID")
    if progress:
        print(" 完成", file=sys.stderr, flush=True)
    return upload_id


def _has_media_source(label: str, *sources: str | None) -> bool:
    # 空的变量展开不能让带参考素材的请求退化成一次无参考创作。
    for value in sources:
        if value is not None:
            if not value.strip():
                raise ValueError(f"{label}来源不能为空，请检查文件路径、链接或 ID")
            return True
    return False


def prepare_image_source(
    *,
    image_file: str | None,
    image_url: str | None,
    image_id: str | None,
    api_key: str,
    base_url: str = DEFAULT_BASE_URL,
    progress: bool = True,
) -> str:
    if image_file:
        return upload_image_file(
            image_file,
            api_key,
            base_url=base_url,
            progress=progress,
        )
    if image_url:
        return upload_media_url(
            image_url,
            api_key,
            upload_type="image",
            base_url=base_url,
            progress=progress,
        )
    if image_id:
        image_id = image_id.strip()
        if not image_id:
            raise ValueError("上传图片 ID 不能为空")
        return image_id
    return ""


def prepare_create_reference(
    *,
    audio_file: str | None,
    audio_url: str | None,
    audio_id: str | None,
    audio_upload_id: str | None = None,
    api_key: str,
    base_url: str = DEFAULT_BASE_URL,
    progress: bool = True,
) -> dict[str, str] | None:
    if audio_file:
        upload_id = upload_audio_file(
            audio_file,
            api_key,
            upload_type="audio",
            base_url=base_url,
            progress=progress,
        )
        return {"audio_type": "upload_id", "audio_content": upload_id}
    if audio_url:
        upload_id = upload_media_url(
            audio_url,
            api_key,
            upload_type="audio",
            base_url=base_url,
            progress=progress,
        )
        return {"audio_type": "upload_id", "audio_content": upload_id}
    if audio_upload_id:
        audio_upload_id = audio_upload_id.strip()
        if not audio_upload_id:
            raise ValueError("上传音频 ID 不能为空")
        return {"audio_type": "upload_id", "audio_content": audio_upload_id}
    if audio_id:
        audio_id = audio_id.strip()
        if not audio_id:
            raise ValueError("平台歌曲 ID 不能为空")
        return {"audio_type": "audio_id", "audio_content": audio_id}
    return None


def generate_lyrics(
    prompt: str,
    api_key: str,
    *,
    base_url: str = DEFAULT_BASE_URL,
) -> dict[str, Any]:
    return _request_json(
        "POST",
        "/api/v1/lyric/generate",
        api_key,
        payload={"prompt": _validate_prompt(prompt, max_length=2000)},
        base_url=base_url,
        timeout=120,
    )


def _validate_create_inputs(
    *,
    prompt: str = "",
    lyric: str = "",
    instrumental: bool = False,
    title: str = "",
    has_image: bool = False,
    has_reference: bool = False,
    lyrics_mode: str = "full",
    language: str = "",
    genre: Sequence[str] | None = None,
    mood: Sequence[str] | None = None,
    instruments: Sequence[str] | None = None,
    gender: str = "",
    timbre_id: str | None = None,
    lyric_timing: bool = False,
    count: int = 2,
) -> dict[str, Any]:
    _validate_count(count)
    prompt = prompt.strip()
    if len(prompt) > MAX_PROMPT:
        raise ValueError(f"提示词不能超过 {MAX_PROMPT} 个字符")
    lyric = _validate_lyric(lyric)
    title = title.strip()
    if len(title) > 100:
        raise ValueError("歌名不能超过 100 个字符")
    if lyrics_mode not in {"full", "snippet"}:
        raise ValueError("写词模式只能是 full 或 snippet")
    language = language.strip()
    if len(language) > 32:
        raise ValueError("语言不能超过 32 个字符")
    gender = gender.strip()
    if len(gender) > 32:
        raise ValueError("演唱声部不能超过 32 个字符")
    if not isinstance(lyric_timing, bool):
        raise ValueError("歌词打轴参数必须是布尔值")
    fields = _song_style(
        prompt=prompt,
        instrumental=instrumental,
        genre=_parse_labels(genre, label="曲风"),
        mood=_parse_labels(mood, label="情绪"),
        instruments=_parse_labels(instruments, label="乐器"),
        gender=gender,
    )

    if instrumental:
        if lyric:
            raise ValueError("纯音乐不能传歌词")
        if timbre_id is not None:
            raise ValueError("纯音乐不能指定音色")
        if lyric_timing:
            raise ValueError("纯音乐不能启用歌词打轴")
        if not (fields or has_image or has_reference):
            raise ValueError("纯音乐至少需要提示词、图片、曲风、乐器或参考音频中的一项")
    else:
        # 风格转换附加的文字不能代替人声歌曲所需的原始创作素材。
        if not (prompt or lyric or has_image):
            raise ValueError("人声歌曲至少需要提示词、歌词或图片中的一项")
        if timbre_id is not None:
            try:
                fields["timbre_id"] = str(UUID(timbre_id.strip()))
            except ValueError:
                raise ValueError("请提供有效的已有音色 ID（UUID）") from None
        if lyric_timing:
            fields["lyric_timing"] = True
        if lyric:
            fields["lyric"] = lyric
        else:
            if lyrics_mode != "full":
                fields["lyrics_mode"] = lyrics_mode
            if language:
                fields["language"] = language
    if title:
        fields["title"] = title
    return fields


def submit_create(
    api_key: str,
    *,
    prompt: str = "",
    lyric: str = "",
    instrumental: bool = False,
    title: str = "",
    image_id: str = "",
    lyrics_mode: str = "full",
    language: str = "",
    genre: Sequence[str] | None = None,
    mood: Sequence[str] | None = None,
    instruments: Sequence[str] | None = None,
    gender: str = "",
    timbre_id: str | None = None,
    lyric_timing: bool = False,
    reference_audio: dict[str, str] | None = None,
    count: int = 2,
    base_url: str = DEFAULT_BASE_URL,
) -> dict[str, Any]:
    image_id = image_id.strip()
    cleaned = _validate_create_inputs(
        prompt=prompt,
        lyric=lyric,
        instrumental=instrumental,
        title=title,
        has_image=bool(image_id),
        has_reference=reference_audio is not None,
        lyrics_mode=lyrics_mode,
        language=language,
        genre=genre,
        mood=mood,
        instruments=instruments,
        gender=gender,
        timbre_id=timbre_id,
        lyric_timing=lyric_timing,
        count=count,
    )

    payload: dict[str, Any] = {
        "model": "v5.0",
        "instrumental": instrumental,
        "n": count,
        **cleaned,
    }
    if image_id:
        payload["image_id"] = image_id
    if reference_audio is not None:
        if reference_audio.get("audio_type") not in {"audio_id", "upload_id"}:
            raise ValueError("参考音频仅支持 audio_id 或 upload_id，公网链接请先转存")
        if not reference_audio.get("audio_content", "").strip():
            raise ValueError("参考音频 ID 不能为空")
        payload["reference_audio"] = {
            "audio_type": reference_audio["audio_type"],
            "audio_content": reference_audio["audio_content"].strip(),
        }
    try:
        return _request_json(
            "POST",
            "/api/v1/song/create",
            api_key,
            payload=payload,
            base_url=base_url,
            timeout=60,
        )
    except YinchaoAPIError as exc:
        # 连接中断或网关出错时，服务端可能已经创建了计费任务。
        if exc.status is None or exc.status == 408 or exc.status >= 500:
            raise YinchaoAPIError(exc.status, f"{exc.detail}。{SUBMISSION_UNKNOWN}") from None
        raise


def submit_song(
    prompt: str,
    api_key: str,
    *,
    lyric: str = "",
    count: int = 2,
    base_url: str = DEFAULT_BASE_URL,
) -> dict[str, Any]:
    prompt = prompt.strip()
    if not prompt and not lyric.strip():
        raise ValueError("生成歌曲时提示词和歌词不能同时为空")
    return submit_create(
        api_key,
        prompt=prompt or DEFAULT_LYRIC_SONG_PROMPT,
        lyric=lyric,
        count=count,
        base_url=base_url,
    )


def submit_instrumental(
    prompt: str,
    api_key: str,
    *,
    count: int = 2,
    base_url: str = DEFAULT_BASE_URL,
) -> dict[str, Any]:
    return submit_create(
        api_key,
        prompt=_validate_prompt(prompt, max_length=3000),
        instrumental=True,
        count=count,
        base_url=base_url,
    )


def submit_reference(
    reference_audio: dict[str, str],
    api_key: str,
    *,
    prompt: str,
    lyric: str = "",
    similarity: float | None = None,
    count: int = 2,
    base_url: str = DEFAULT_BASE_URL,
) -> dict[str, Any]:
    if similarity is not None:
        raise ValueError(SIMILARITY_UNAVAILABLE)
    prompt = prompt.strip() or DEFAULT_REFERENCE_PROMPT
    # 兼容直接调用旧 Python 函数并传公网链接的调用方，创作接口只接收 ID。
    if reference_audio.get("audio_type") == "audio_url":
        _validate_create_inputs(prompt=prompt, lyric=lyric, count=count)
        upload_id = upload_media_url(
            reference_audio.get("audio_content", ""),
            api_key,
            upload_type="audio",
            base_url=base_url,
        )
        reference_audio = {"audio_type": "upload_id", "audio_content": upload_id}
    return submit_create(
        api_key,
        prompt=prompt,
        lyric=lyric,
        reference_audio=reference_audio,
        count=count,
        base_url=base_url,
    )


def submit_extend(
    origin_audio: dict[str, str],
    api_key: str,
    *,
    lyric: str = "",
    extend_at: float | None = None,
    count: int = 2,
    base_url: str = DEFAULT_BASE_URL,
) -> dict[str, Any]:
    """保留旧调用入口，明确拒绝已下线的操作，不发送请求。"""
    raise ValueError(EXTENSION_UNAVAILABLE)


def query_task(
    task_id: str,
    api_key: str,
    *,
    base_url: str = DEFAULT_BASE_URL,
) -> dict[str, Any]:
    return _request_json(
        "GET",
        "/api/v1/task/query",
        api_key,
        query={"task_id": task_id},
        base_url=base_url,
        timeout=60,
        retry_get=3,
    )


def _start_progress(label: str, *, enabled: bool) -> None:
    if enabled:
        print(f"[音潮] {label}", end="", file=sys.stderr, flush=True)


def _print_progress_dot(*, enabled: bool) -> None:
    if enabled:
        print(".", end="", file=sys.stderr, flush=True)


def _finish_progress(message: str, *, enabled: bool) -> None:
    if enabled:
        print(f" {message}", file=sys.stderr, flush=True)


def _require_task_id(task: dict[str, Any]) -> str:
    task_id = task.get("id")
    if not isinstance(task_id, str) or not task_id.strip():
        raise YinchaoAPIError(None, f"提交响应中缺少任务 ID。{SUBMISSION_UNKNOWN}")
    return task_id.strip()


def _task_statuses(task: dict[str, Any]) -> tuple[str, ...]:
    choices = task.get("choices")
    if not isinstance(choices, list) or not choices:
        return ()

    return tuple(
        str(choice.get("status") or "unknown").strip()
        for choice in choices
        if isinstance(choice, dict)
    )


def _all_finished(statuses: tuple[str, ...], expected_count: int | None) -> bool:
    return len(statuses) >= (expected_count or 1) and set(statuses) <= TERMINAL_STATUSES


def _submission_snapshot(task: dict[str, Any], expected_count: int) -> dict[str, Any]:
    """不发起查询，保留提交时已经返回的各版本结果。"""
    task_id = _require_task_id(task)
    statuses = _task_statuses(task)
    if TERMINAL_STATUSES.isdisjoint(statuses):
        state = "submitted"
    elif _all_finished(statuses, expected_count):
        state = "finished"
    else:
        state = "processing"
    return {**task, "id": task_id, "submission_state": state}


def wait_for_task(
    task: dict[str, Any],
    api_key: str,
    *,
    timeout: float,
    interval: float,
    progress: bool = True,
    progress_interval: float = 3,
    progress_label: str = "歌曲生成中",
    base_url: str = DEFAULT_BASE_URL,
    expected_count: int | None = None,
) -> dict[str, Any]:
    task_id = _require_task_id(task)

    started_at = time.monotonic()
    deadline = started_at + timeout
    next_progress_at = started_at + progress_interval
    latest = task
    _start_progress(progress_label, enabled=progress)

    try:
        while time.monotonic() < deadline:
            now = time.monotonic()
            statuses = _task_statuses(latest)
            if _all_finished(statuses, expected_count):
                if set(statuses) == {"done"}:
                    _finish_progress("完成", enabled=progress)
                else:
                    _finish_progress("结束", enabled=progress)
                return latest

            if now >= next_progress_at:
                _print_progress_dot(enabled=progress)
                next_progress_at = now + progress_interval

            time.sleep(interval)
            latest = query_task(task_id, api_key, base_url=base_url)
    except YinchaoAPIError as exc:
        latest["id"] = task_id
        latest["polling_error"] = True
        latest["message"] = (
            f"暂时无法查询任务状态：{exc}。"
            "任务仍可能在生成，请保留任务 ID 稍后继续查询"
        )
        _finish_progress("查询暂时中断", enabled=progress)
        return latest
    except KeyboardInterrupt:
        latest["id"] = task_id
        latest["polling_interrupted"] = True
        latest["message"] = "已停止等待，任务仍可能在生成，请保留任务 ID 稍后查询"
        _finish_progress("已停止等待", enabled=progress)
        return latest

    latest["id"] = task_id
    latest["polling_timeout"] = True
    latest["message"] = "轮询超时，任务可能仍在生成，请保留任务 ID 稍后查询"
    _finish_progress("等待超时", enabled=progress)
    return latest


def _format_lyrics(result: dict[str, Any]) -> str:
    title = str(result.get("title") or "未命名歌曲").strip()
    lyric = str(result.get("lyric") or "").strip()
    lines = [f"歌名：《{title}》"]
    if lyric:
        lines.extend(["", "歌词：", lyric])
    return "\n".join(lines)


def _song_metadata(choice: dict[str, Any]) -> dict[str, str]:
    """仅保留可复用的成品 ID 和服务端实际返回的打轴信息。"""
    fields = {}
    song_id = str(choice.get("id") or "").strip()
    if song_id:
        fields["song_id"] = song_id
    timing = choice.get("lyric_timing_status")
    if timing in ("pending", "ready", "failed"):
        fields["lyric_timing_status"] = timing
        url = str(choice.get("lyric_timing_url") or "").strip()
        if timing == "ready" and url.startswith(("https://", "http://")):
            fields["lyric_timing_url"] = url
    return fields


def _format_song_choice(
    choice: dict[str, Any],
    *,
    index: int,
    total: int,
    timing_requested: bool = False,
) -> str:
    status = str(choice.get("status") or "")
    prefix = f"歌曲 {index}\n" if total > 1 else ""

    if status == "done":
        title = str(choice.get("title") or "").strip()
        audio_url = str(choice.get("audio_url") or "").strip()
        lyric = str(choice.get("lyric") or "").strip()
        if not audio_url:
            return f"{prefix}生成结果无效\n原因：服务端未返回可播放的音频地址"
        lines = [f"{prefix}歌名：《{title}》" if title else f"{prefix}歌曲结果"]
        lines.extend(["", "试听/下载：", audio_url])
        metadata = _song_metadata(choice)
        if "song_id" in metadata:
            lines.append(f"歌曲 ID：{metadata['song_id']}")
        if "lyric_timing_url" in metadata:
            lines.extend(["", "逐字歌词（JSON）：", metadata["lyric_timing_url"]])
        elif timing_requested or "lyric_timing_status" in metadata:
            lines.append("逐字歌词暂不可用，仍可使用成品音频。")
        if lyric:
            lines.extend(["", "歌词：", lyric])
        return "\n".join(lines)

    if status in {"fail", "cancelled"}:
        label = "生成失败" if status == "fail" else "已取消"
        error = str(choice.get("error") or "").strip()
        lines = [f"{prefix}{label}"]
        if error:
            lines.append(f"原因：{error}")
        return "\n".join(lines)

    label = status or "等待结果"
    return f"{prefix}歌曲仍在生成（{label}）"


def _format_song(result: dict[str, Any], *, timing_requested: bool = False) -> str:
    state = result.get("submission_state")
    task_id = str(result.get("id") or "未知").strip()
    if state == "submitted":
        return (
            "歌曲任务已提交\n"
            f"任务 ID：{task_id}\n\n"
            "请稍后使用 status 命令继续等待，不要重新提交任务。"
        )

    if (
        result.get("polling_timeout")
        or result.get("polling_interrupted")
        or result.get("polling_error")
    ):
        if result.get("polling_error"):
            headline = "暂时无法查询歌曲状态"
        elif result.get("polling_interrupted"):
            headline = "已停止等待，歌曲可能仍在生成"
        else:
            headline = "歌曲仍在生成"
        return (
            f"{headline}\n"
            f"任务 ID：{task_id}\n\n"
            "请稍后使用 status 命令继续等待，不要重新提交任务。"
        )

    choices = result.get("choices")
    if not isinstance(choices, list) or not choices:
        return f"暂未取得歌曲结果\n任务 ID：{task_id}"

    valid_choices = [choice for choice in choices if isinstance(choice, dict)]
    if not valid_choices:
        return f"暂未取得歌曲结果\n任务 ID：{task_id}"

    blocks = [
        _format_song_choice(
            choice,
            index=index,
            total=len(valid_choices),
            timing_requested=timing_requested,
        )
        for index, choice in enumerate(valid_choices, start=1)
    ]
    text = "\n\n----------------------------------------\n\n".join(blocks)
    if state:
        text += f"\n\n任务 ID：{task_id}"
    if state == "processing":
        text += "\n部分版本尚未返回最终结果，请稍后使用 status 继续查询原任务。"
    return text


def _normalize_lyrics(result: dict[str, Any]) -> dict[str, Any]:
    title = str(result.get("title") or "").strip()
    lyric = str(result.get("lyric") or "").strip()
    if not lyric:
        return {
            "ok": False,
            "type": "lyrics",
            "error": {"message": "服务端未返回歌词"},
        }
    return {
        "ok": True,
        "type": "lyrics",
        "title": title or "未命名歌曲",
        "lyric": lyric,
    }


def _normalize_song(result: dict[str, Any]) -> dict[str, Any]:
    task_id = str(result.get("id") or "").strip()
    state = result.get("submission_state")
    if state == "submitted":
        return {
            "ok": True,
            "type": "song",
            "status": "submitted",
            "task_id": task_id,
            "message": "任务已提交，请稍后使用 status 命令继续查询原任务",
        }

    choices = result.get("choices")
    valid_choices = (
        [choice for choice in choices if isinstance(choice, dict)]
        if isinstance(choices, list)
        else []
    )

    songs: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    pending = False

    for index, choice in enumerate(valid_choices, start=1):
        status = str(choice.get("status") or "unknown").strip()
        if status == "done":
            audio_url = str(choice.get("audio_url") or "").strip()
            if not audio_url:
                errors.append(
                    {
                        "index": index,
                        "status": "fail",
                        "message": "服务端未返回可播放的音频地址",
                    }
                )
                continue
            song = {
                "audio_url": audio_url,
                "lyric": str(choice.get("lyric") or "").strip(),
                **_song_metadata(choice),
            }
            if len(valid_choices) > 1:
                song["index"] = index
            title = str(choice.get("title") or "").strip()
            if title:
                song["title"] = title
            songs.append(song)
        elif status in {"fail", "cancelled"}:
            errors.append(
                {
                    "index": index,
                    "status": status,
                    "message": str(
                        choice.get("error")
                        or ("歌曲生成失败" if status == "fail" else "歌曲生成已取消")
                    ).strip(),
                }
            )
        else:
            pending = True

    if (
        result.get("polling_timeout")
        or result.get("polling_interrupted")
        or result.get("polling_error")
        or state == "processing"
        or pending
        or not valid_choices
    ):
        status = "interrupted" if result.get("polling_interrupted") else "processing"
        payload: dict[str, Any] = {
            "ok": False,
            "type": "song",
            "status": status,
            "task_id": task_id,
            "message": str(
                result.get("message")
                or "歌曲仍在生成，请稍后使用 status 命令继续查询原任务"
            ).strip(),
        }
        if songs:
            payload["songs"] = songs
        if errors:
            payload["errors"] = errors
        return payload

    if errors:
        return {
            "ok": False,
            "type": "song",
            "status": "partial" if songs else "failed",
            "task_id": task_id,
            "songs": songs,
            "errors": errors,
        }

    return {
        "ok": True,
        "type": "song",
        **({"task_id": task_id} if state == "finished" else {}),
        "songs": songs,
    }


def _error_payload(command: str, message: str) -> dict[str, Any]:
    return {
        "ok": False,
        "type": "lyrics" if command == "lyrics" else "song",
        "error": {"message": message},
    }


def _print_cli_error(args: argparse.Namespace, message: str) -> None:
    if args.human:
        print(f"错误：{message}", file=sys.stderr)
        return
    print(
        json.dumps(
            _error_payload(args.command, message),
            ensure_ascii=False,
        )
    )


def _add_credential_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--env-file",
        metavar="PATH",
        help=(
            "显式读取指定 dotenv 文件中的 YINCHAO_API_KEY；"
            "已设置的进程环境变量始终优先"
        ),
    )


def _add_output_options(parser: argparse.ArgumentParser) -> None:
    output = parser.add_mutually_exclusive_group()
    output.add_argument(
        "--human",
        action="store_true",
        help="输出适合人工阅读的歌名、试听地址和歌词",
    )
    output.add_argument(
        "--json",
        action="store_true",
        help="显式使用默认的精简 JSON 输出",
    )


def _add_audio_source_options(
    parser: argparse.ArgumentParser, *, required: bool = True
) -> None:
    source = parser.add_mutually_exclusive_group(required=required)
    source.add_argument(
        "--audio-file",
        help="本地 MP3/WAV 文件路径，最大 100MB，默认时长 15 秒至 10 分钟",
    )
    source.add_argument(
        "--audio-url",
        help="可公开访问的 HTTP/HTTPS 音频地址",
    )
    source.add_argument(
        "--audio-id",
        help="音潮开放平台已经生成的歌曲 ID",
    )
    source.add_argument(
        "--audio-upload-id",
        help="已通过文件上传接口上传的音频文件 ID",
    )


def _add_image_source_options(parser: argparse.ArgumentParser) -> None:
    image = parser.add_mutually_exclusive_group(required=False)
    image.add_argument(
        "--image-file",
        help="本地 JPG/PNG/WebP 静态图片路径，最大 10MB",
    )
    image.add_argument(
        "--image-url",
        help="可公开访问的 HTTP/HTTPS 图片地址",
    )
    image.add_argument(
        "--image-id",
        help="已通过文件上传接口（upload_type=image）上传的图片文件 ID",
    )


def _add_wait_options(
    parser: argparse.ArgumentParser,
    *,
    allow_no_wait: bool = False,
) -> None:
    parser.add_argument(
        "--timeout",
        type=float,
        default=600,
        help="最长等待秒数，默认 600",
    )
    parser.add_argument(
        "--poll-interval",
        type=float,
        default=3,
        help="轮询间隔秒数，默认 3",
    )
    parser.add_argument(
        "--progress-interval",
        "--dot-interval",
        type=float,
        default=3,
        help="每个进度点的间隔秒数，默认 3",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="不显示上传和等待进度",
    )
    if allow_no_wait:
        parser.add_argument(
            "--no-wait",
            action="store_true",
            help="提交后返回任务 ID 和已有结果，不额外查询",
        )
    _add_output_options(parser)


def _validate_wait_options(args: argparse.Namespace) -> None:
    if args.timeout <= 0:
        raise ValueError("--timeout 必须大于 0")
    if args.poll_interval < 1:
        raise ValueError("--poll-interval 不能小于 1 秒")
    if args.progress_interval < 1:
        raise ValueError("--progress-interval 不能小于 1 秒")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="通过音潮开放平台生成歌曲、纯音乐或歌词，也可参考音频创作"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    lyrics = subparsers.add_parser("lyrics", help="根据提示词同步生成歌名与歌词")
    lyrics.add_argument("--prompt", required=True, help="歌曲主题、风格、情绪等描述")
    _add_credential_options(lyrics)
    _add_output_options(lyrics)

    create = subparsers.add_parser(
        "create",
        help="统一创作入口（推荐，v5.0）：支持人声/纯音乐、歌词、图片、风格标签与参考音频",
    )
    create.add_argument(
        "--prompt",
        default="",
        help="可选的创作提示词，最大 3000 字符",
    )
    create.add_argument(
        "--lyric",
        default="",
        help="自定义歌词最多 5000 字符，段落标签外须有唱词，纯音乐不传",
    )
    create.add_argument(
        "--instrumental",
        action="store_true",
        help="是否生成无人声纯音乐或 BGM",
    )
    create.add_argument(
        "--title",
        default="",
        help="可选歌名，最大 100 字符；不传时自动生成",
    )
    create.add_argument(
        "--lyrics-mode",
        choices=("full", "snippet"),
        default="full",
        help="自动写词模式：full 完整歌词（默认）或 snippet 副歌片段",
    )
    create.add_argument(
        "--language",
        default="",
        help="自动写词语言，最大 32 字符，如 mandarin、english、cantonese、japanese",
    )
    create.add_argument(
        "--genre",
        action="append",
        default=[],
        help="曲风最多 3 个标准值，支持中文和逗号分隔，如 流行、folk",
    )
    create.add_argument(
        "--mood",
        action="append",
        default=[],
        help="旧版情绪标签，尽量合入提示词，建议直接在 --prompt 描述",
    )
    create.add_argument(
        "--instruments",
        action="append",
        default=[],
        help="乐器最多 4 个标准值，支持中文和逗号分隔，如 钢琴、acoustic guitar",
    )
    create.add_argument(
        "--gender",
        default="",
        help="主唱可选 male、female、child 或男声、女声、童声，纯音乐忽略",
    )
    create.add_argument(
        "--timbre-id",
        help="使用当前账号已有的音色 ID（UUID），仅人声歌曲，可同时参考音频",
    )
    create.add_argument(
        "--lyric-timing",
        action="store_true",
        help="人声歌曲额外返回逐字歌词 JSON 链接，默认关闭",
    )
    _add_image_source_options(create)
    _add_audio_source_options(create, required=False)
    create.add_argument(
        "--n", type=int, choices=(1, 2), default=2, help="生成数量，默认 2"
    )
    _add_credential_options(create)
    _add_wait_options(create, allow_no_wait=True)

    song = subparsers.add_parser("song", help="根据提示词或自定义歌词生成完整歌曲")
    song.add_argument(
        "--prompt",
        default="",
        help="可选的歌曲主题、风格、情绪等描述，最大 3000 字符",
    )
    song.add_argument(
        "--lyric",
        default="",
        help="可选的自定义歌词，最大 5000 字符",
    )
    song.add_argument(
        "--n", type=int, choices=(1, 2), default=2, help="生成数量，默认 2"
    )
    _add_credential_options(song)
    _add_wait_options(song, allow_no_wait=True)

    instrumental = subparsers.add_parser(
        "instrumental",
        help="根据提示词生成纯音乐或 BGM",
    )
    instrumental.add_argument(
        "--prompt",
        required=True,
        help="纯音乐的风格、情绪、主题或使用场景，最大 3000 字符",
    )
    instrumental.add_argument(
        "--n", type=int, choices=(1, 2), default=2, help="生成数量，默认 2"
    )
    _add_credential_options(instrumental)
    _add_wait_options(instrumental, allow_no_wait=True)

    reference = subparsers.add_parser(
        "reference",
        help="参考已有音频仿写一首新歌并等待结果",
    )
    _add_audio_source_options(reference)
    reference.add_argument(
        "--prompt",
        default=DEFAULT_REFERENCE_PROMPT,
        help="希望保留或改变的风格、律动、情绪等，最大 3000 字符",
    )
    reference.add_argument(
        "--lyric",
        default="",
        help="可选的自定义歌词，最大 5000 字符",
    )
    # 旧命令显式指定相似度时给出迁移提示，避免用户误以为参数生效。
    reference.add_argument("--similarity", help=argparse.SUPPRESS)
    reference.add_argument(
        "--n",
        type=int,
        choices=(1, 2),
        default=2,
        help="生成数量，默认 2",
    )
    _add_credential_options(reference)
    _add_wait_options(reference, allow_no_wait=True)

    extend = subparsers.add_parser(
        "extend",
        help="已下线；仅保留旧命令的错误提示，不上传或提交任务",
    )
    # 兼容旧参数，仅用于返回下线提示；不再要求音频输入。
    extend.add_argument("--audio-file")
    extend.add_argument("--audio-url")
    extend.add_argument("--audio-id")
    extend.add_argument(
        "--lyric",
        default="",
        help="可选的扩写部分歌词，最大 3000 字符",
    )
    extend.add_argument(
        "--extend-at",
        type=float,
        help="从第几秒开始扩写；不传则从音频结尾继续",
    )
    extend.add_argument(
        "--n",
        type=int,
        choices=(1, 2),
        default=2,
        help="生成数量，默认 2",
    )
    _add_credential_options(extend)
    _add_wait_options(extend, allow_no_wait=True)

    status = subparsers.add_parser("status", help="继续查询已经提交的歌曲任务")
    status.add_argument("--task-id", required=True, help="歌曲生成任务 ID")
    _add_credential_options(status)
    _add_wait_options(status)
    return parser


def main(*, require_env_key: bool = False) -> int:
    parser = _build_parser()
    args = parser.parse_args()
    if args.command == "extend":
        _print_cli_error(args, EXTENSION_UNAVAILABLE)
        return 1
    if args.command == "reference" and args.similarity is not None:
        _print_cli_error(args, SIMILARITY_UNAVAILABLE)
        return 1
    if require_env_key and not os.environ.get(API_KEY_ENV, "").strip():
        _print_cli_error(args, "请在会话凭证库配置 ENV 凭证 YINCHAO_API_KEY，并关联到本次会话。")
        return 1
    try:
        api_key = _resolve_api_key(env_file=args.env_file)
    except ValueError as exc:
        _print_cli_error(args, str(exc))
        return 1
    if not api_key:
        message = (
            "缺少 YINCHAO_API_KEY。请设置环境变量，或在当前目录 .env、"
            "~/.config/yinchao/.env 中配置，"
            "不要把完整 API Key 发到对话中。"
        )
        _print_cli_error(args, message)
        return 1

    try:
        if args.command == "lyrics":
            result = generate_lyrics(
                args.prompt,
                api_key,
                base_url=DEFAULT_BASE_URL,
            )
        elif args.command in {"create", "song", "instrumental", "reference"}:
            if not args.no_wait:
                _validate_wait_options(args)
            if args.command == "create":
                # 上传前和提交时共用一组参数，避免预检与实际请求不一致。
                options = {
                    "prompt": args.prompt,
                    "lyric": args.lyric,
                    "instrumental": args.instrumental,
                    "title": args.title,
                    "lyrics_mode": args.lyrics_mode,
                    "language": args.language,
                    "genre": args.genre,
                    "mood": args.mood,
                    "instruments": args.instruments,
                    "gender": args.gender,
                    "timbre_id": args.timbre_id,
                    "lyric_timing": args.lyric_timing,
                    "count": args.n,
                }
                _validate_create_inputs(
                    **options,
                    has_image=_has_media_source(
                        "图片", args.image_file, args.image_url, args.image_id
                    ),
                    has_reference=_has_media_source(
                        "参考音频",
                        args.audio_file,
                        args.audio_url,
                        args.audio_id,
                        args.audio_upload_id,
                    ),
                )
                image_id = prepare_image_source(
                    image_file=args.image_file,
                    image_url=args.image_url,
                    image_id=args.image_id,
                    api_key=api_key,
                    base_url=DEFAULT_BASE_URL,
                    progress=not args.quiet,
                )
                reference_audio = prepare_create_reference(
                    audio_file=args.audio_file,
                    audio_url=args.audio_url,
                    audio_id=args.audio_id,
                    audio_upload_id=args.audio_upload_id,
                    api_key=api_key,
                    base_url=DEFAULT_BASE_URL,
                    progress=not args.quiet,
                )
                submitted = submit_create(
                    api_key,
                    **options,
                    image_id=image_id,
                    reference_audio=reference_audio,
                    base_url=DEFAULT_BASE_URL,
                )
                if args.instrumental:
                    progress_label = "纯音乐生成中"
                elif reference_audio:
                    progress_label = "参考创作中"
                else:
                    progress_label = "歌曲生成中"
            elif args.command == "song":
                submitted = submit_song(
                    args.prompt,
                    api_key,
                    lyric=args.lyric,
                    count=args.n,
                    base_url=DEFAULT_BASE_URL,
                )
                progress_label = "歌曲生成中"
            elif args.command == "instrumental":
                submitted = submit_instrumental(
                    args.prompt,
                    api_key,
                    count=args.n,
                    base_url=DEFAULT_BASE_URL,
                )
                progress_label = "纯音乐生成中"
            else:
                _validate_create_inputs(
                    prompt=args.prompt.strip() or DEFAULT_REFERENCE_PROMPT,
                    lyric=args.lyric,
                    count=args.n,
                )
                audio_source = prepare_create_reference(
                    audio_file=args.audio_file,
                    audio_url=args.audio_url,
                    audio_id=args.audio_id,
                    api_key=api_key,
                    audio_upload_id=args.audio_upload_id,
                    base_url=DEFAULT_BASE_URL,
                    progress=not args.quiet,
                )
                if audio_source is None:
                    raise ValueError("必须提供有效的参考音频文件、链接或 ID")
                submitted = submit_reference(
                    audio_source,
                    api_key,
                    prompt=args.prompt,
                    lyric=args.lyric,
                    count=args.n,
                    base_url=DEFAULT_BASE_URL,
                )
                progress_label = "歌曲仿写中"
            if args.no_wait:
                result = _submission_snapshot(submitted, args.n)
            else:
                result = wait_for_task(
                    submitted,
                    api_key,
                    timeout=args.timeout,
                    interval=args.poll_interval,
                    progress=not args.quiet,
                    progress_interval=args.progress_interval,
                    progress_label=progress_label,
                    base_url=DEFAULT_BASE_URL,
                    expected_count=args.n,
                )
        else:
            _validate_wait_options(args)
            try:
                current = query_task(
                    args.task_id,
                    api_key,
                    base_url=DEFAULT_BASE_URL,
                )
            except YinchaoAPIError as exc:
                result = {
                    "id": args.task_id,
                    "polling_error": True,
                    "message": (
                        f"暂时无法查询任务状态：{exc}。"
                        "请保留任务 ID 稍后继续查询"
                    ),
                }
            else:
                current["id"] = args.task_id
                result = wait_for_task(
                    current,
                    api_key,
                    timeout=args.timeout,
                    interval=args.poll_interval,
                    progress=not args.quiet,
                    progress_interval=args.progress_interval,
                    base_url=DEFAULT_BASE_URL,
                )
    except (ValueError, YinchaoAPIError) as exc:
        _print_cli_error(args, str(exc))
        return 1

    if args.human:
        if args.command == "lyrics":
            print(_format_lyrics(result))
        else:
            print(
                _format_song(
                    result, timing_requested=getattr(args, "lyric_timing", False)
                )
            )
    else:
        payload = (
            _normalize_lyrics(result)
            if args.command == "lyrics"
            else _normalize_song(result)
        )
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
