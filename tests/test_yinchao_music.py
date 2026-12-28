from __future__ import annotations

import importlib.util
import io
import json
import re
import shlex
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from http.client import IncompleteRead, RemoteDisconnected
from itertools import chain, repeat
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError


MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "skills"
    / "yinchao-ai-music"
    / "scripts"
    / "yinchao_music.py"
)
SPEC = importlib.util.spec_from_file_location("yinchao_music", MODULE_PATH)
assert SPEC and SPEC.loader
yinchao_music = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = yinchao_music
SPEC.loader.exec_module(yinchao_music)


class CredentialTests(unittest.TestCase):
    def test_process_environment_has_highest_priority(self) -> None:
        result = yinchao_music._resolve_api_key(
            env_file="/path/that/does/not/exist",
            environ={
                "YINCHAO_API_KEY": "  env-secret  ",
                "YINCHAO_API_KEY_FILE": "/also/missing",
            },
        )

        self.assertEqual("env-secret", result)

    def test_raw_api_key_file_is_supported(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            key_file = Path(temp_dir) / "yinchao.key"
            key_file.write_text("file-secret\n", encoding="utf-8")

            result = yinchao_music._resolve_api_key(
                environ={"YINCHAO_API_KEY_FILE": str(key_file)},
            )

        self.assertEqual("file-secret", result)

    def test_explicit_dotenv_supports_export_quotes_and_comments(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            env_file = Path(temp_dir) / "custom.env"
            env_file.write_text(
                "# only the target key is read\n"
                "UNRELATED=value\n"
                'export YINCHAO_API_KEY="dotenv-secret" # comment\n',
                encoding="utf-8",
            )

            result = yinchao_music._resolve_api_key(
                env_file=str(env_file),
                environ={},
            )

        self.assertEqual("dotenv-secret", result)

    def test_current_directory_dotenv_precedes_user_config(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            cwd = root / "workspace"
            home = root / "home"
            cwd.mkdir()
            user_config = home / ".config" / "yinchao"
            user_config.mkdir(parents=True)
            (cwd / ".env").write_text(
                "YINCHAO_API_KEY=cwd-secret\n",
                encoding="utf-8",
            )
            (user_config / ".env").write_text(
                "YINCHAO_API_KEY=home-secret\n",
                encoding="utf-8",
            )

            result = yinchao_music._resolve_api_key(
                environ={},
                cwd=cwd,
                home=home,
            )

        self.assertEqual("cwd-secret", result)

    def test_user_config_is_the_final_file_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            cwd = root / "workspace"
            home = root / "home"
            cwd.mkdir()
            user_config = home / ".config" / "yinchao"
            user_config.mkdir(parents=True)
            (user_config / ".env").write_text(
                "YINCHAO_API_KEY='home-secret'\n",
                encoding="utf-8",
            )

            result = yinchao_music._resolve_api_key(
                environ={},
                cwd=cwd,
                home=home,
            )

        self.assertEqual("home-secret", result)

    def test_explicit_dotenv_without_key_is_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            env_file = Path(temp_dir) / "custom.env"
            env_file.write_text("OTHER_KEY=value\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "缺少非空"):
                yinchao_music._resolve_api_key(
                    env_file=str(env_file),
                    environ={},
                )

    def test_env_file_option_is_available_after_the_subcommand(self) -> None:
        args = yinchao_music._build_parser().parse_args(
            ["song", "--prompt", "测试", "--env-file", "custom.env"]
        )

        self.assertEqual("custom.env", args.env_file)

    def test_main_uses_explicit_dotenv_without_mutating_environment(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            env_file = Path(temp_dir) / "custom.env"
            env_file.write_text(
                "UNRELATED=value\nYINCHAO_API_KEY=dotenv-secret\n",
                encoding="utf-8",
            )
            environ: dict[str, str] = {}
            stdout = io.StringIO()
            with (
                patch.object(yinchao_music.os, "environ", environ),
                patch.object(
                    yinchao_music.sys,
                    "argv",
                    [
                        "yinchao_music.py",
                        "lyrics",
                        "--prompt",
                        "测试",
                        "--env-file",
                        str(env_file),
                    ],
                ),
                patch.object(
                    yinchao_music,
                    "generate_lyrics",
                    return_value={"title": "测试歌", "lyric": "测试歌词"},
                ) as generate_lyrics,
                redirect_stdout(stdout),
            ):
                exit_code = yinchao_music.main()

        self.assertEqual(0, exit_code)
        self.assertEqual({}, environ)
        generate_lyrics.assert_called_once_with(
            "测试",
            "dotenv-secret",
            base_url=yinchao_music.DEFAULT_BASE_URL,
        )
        self.assertIn('"ok": true', stdout.getvalue())


class SubmitSongTests(unittest.TestCase):
    def test_lyric_only_song_uses_safe_default_prompt_and_default_count(self) -> None:
        with patch.object(
            yinchao_music, "_request_json", return_value={"id": "task-1"}
        ) as request_json:
            result = yinchao_music.submit_song("", "secret", lyric="自定义歌词")

        self.assertEqual({"id": "task-1"}, result)
        payload = request_json.call_args.kwargs["payload"]
        self.assertEqual("v5.0", payload["model"])
        self.assertEqual("/api/v1/song/create", request_json.call_args.args[1])
        self.assertFalse(payload["instrumental"])
        self.assertNotIn("task_type", payload)
        self.assertEqual(yinchao_music.DEFAULT_LYRIC_SONG_PROMPT, payload["prompt"])
        self.assertEqual("自定义歌词", payload["lyric"])
        self.assertEqual(2, payload["n"])

    def test_song_rejects_missing_prompt_and_lyric(self) -> None:
        with self.assertRaisesRegex(ValueError, "不能同时为空"):
            yinchao_music.submit_song("", "secret")

    def test_count_only_accepts_documented_values(self) -> None:
        with self.assertRaisesRegex(ValueError, "只能是 1 或 2"):
            yinchao_music.submit_song("测试", "secret", count=3)

    def test_instrumental_uses_v50_create(self) -> None:
        with patch.object(
            yinchao_music, "_request_json", return_value={"id": "task-instrumental"}
        ) as request_json:
            result = yinchao_music.submit_instrumental(
                "轻快的原声吉他 BGM，适合咖啡馆氛围",
                "secret",
                count=1,
            )

        self.assertEqual({"id": "task-instrumental"}, result)
        request_json.assert_called_once_with(
            "POST",
            "/api/v1/song/create",
            "secret",
            payload={
                "model": "v5.0",
                "instrumental": True,
                "prompt": "轻快的原声吉他 BGM，适合咖啡馆氛围",
                "n": 1,
            },
            base_url=yinchao_music.DEFAULT_BASE_URL,
            timeout=60,
        )

    def test_instrumental_requires_prompt(self) -> None:
        with self.assertRaisesRegex(ValueError, "提示词不能为空"):
            yinchao_music.submit_instrumental("  ", "secret")

    def test_instrumental_parser_defaults_to_two_results(self) -> None:
        args = yinchao_music._build_parser().parse_args(
            ["instrumental", "--prompt", "宁静的钢琴曲"]
        )

        self.assertEqual("instrumental", args.command)
        self.assertEqual(2, args.n)

    def test_main_submits_and_waits_for_instrumental(self) -> None:
        submitted = {"id": "task-instrumental", "choices": []}
        completed = {
            "id": "task-instrumental",
            "choices": [
                {
                    "status": "done",
                    "audio_url": "https://example.com/instrumental.mp3",
                }
            ],
        }
        stdout = io.StringIO()
        with (
            patch.object(yinchao_music, "_resolve_api_key", return_value="secret"),
            patch.object(
                yinchao_music.sys,
                "argv",
                [
                    "yinchao_music.py",
                    "instrumental",
                    "--prompt",
                    "宁静的钢琴曲",
                    "--n",
                    "1",
                    "--quiet",
                ],
            ),
            patch.object(
                yinchao_music,
                "submit_instrumental",
                return_value=submitted,
            ) as submit_instrumental,
            patch.object(
                yinchao_music,
                "wait_for_task",
                return_value=completed,
            ) as wait_for_task,
            redirect_stdout(stdout),
        ):
            exit_code = yinchao_music.main()

        self.assertEqual(0, exit_code)
        submit_instrumental.assert_called_once_with(
            "宁静的钢琴曲",
            "secret",
            count=1,
            base_url=yinchao_music.DEFAULT_BASE_URL,
        )
        self.assertEqual(1, wait_for_task.call_args.kwargs["expected_count"])
        payload = json.loads(stdout.getvalue())
        self.assertTrue(payload["ok"])
        self.assertEqual(
            "https://example.com/instrumental.mp3",
            payload["songs"][0]["audio_url"],
        )

    def test_legacy_reference_url_is_uploaded_before_creation(self) -> None:
        url = "https://example.com/reference.mp3"
        with patch.object(
            yinchao_music,
            "_request_json",
            side_effect=[{"id": "file-1"}, {"id": "task-ref"}],
        ) as request_json:
            result = yinchao_music.submit_reference(
                {"audio_type": "audio_url", "audio_content": url},
                "secret",
                prompt="温暖的民谣氛围",
                count=1,
                base_url="https://test.example.com",
            )
        self.assertEqual({"id": "task-ref"}, result)
        upload, create = request_json.call_args_list
        self.assertEqual("/api/v1/file/upload-url", upload.args[1])
        self.assertEqual({"upload_type": "audio", "url": url}, upload.kwargs["payload"])
        self.assertEqual("/api/v1/song/create", create.args[1])
        for call in (upload, create):
            self.assertEqual("https://test.example.com", call.kwargs["base_url"])
        self.assertEqual(
            {
                "model": "v5.0",
                "instrumental": False,
                "prompt": "温暖的民谣氛围",
                "reference_audio": {"audio_type": "upload_id", "audio_content": "file-1"},
                "n": 1,
            },
            create.kwargs["payload"],
        )

    def test_reference_cli_accepts_all_sources(self) -> None:
        for flag, value, kind, content in (
            ("--audio-url", "https://files.example.com/ref.mp3", "upload_id", "file-1"),
            ("--audio-file", "reference.wav", "upload_id", "file-1"),
            ("--audio-upload-id", "file-2", "upload_id", "file-2"),
            ("--audio-id", "song-1", "audio_id", "song-1"),
        ):
            argv = ["yinchao_music.py", "reference", flag, value, "--no-wait", "--quiet"]
            with (
                self.subTest(flag=flag),
                patch.object(yinchao_music.sys, "argv", argv),
                patch.object(yinchao_music, "_resolve_api_key", return_value="secret"),
                patch.object(yinchao_music, "upload_audio_file", return_value="file-1") as local,
                patch.object(yinchao_music, "upload_media_url", return_value="file-1") as remote,
                patch.object(yinchao_music, "_request_json", return_value={"id": "task-1"}) as create,
                redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(0, yinchao_music.main())
                for uploader, source in ((local, "--audio-file"), (remote, "--audio-url")):
                    if flag == source:
                        uploader.assert_called_once()
                        self.assertEqual("audio", uploader.call_args.kwargs["upload_type"])
                    else:
                        uploader.assert_not_called()
                create.assert_called_once()
                self.assertEqual("/api/v1/song/create", create.call_args.args[1])
                payload = create.call_args.kwargs["payload"]
                self.assertEqual("v5.0", payload["model"])
                self.assertEqual(
                    {"audio_type": kind, "audio_content": content},
                    payload["reference_audio"],
                )
                self.assertTrue(payload["prompt"])
                self.assertNotIn("similarity", payload)
                self.assertNotIn("task_type", payload)

    def test_invalid_reference_stops_before_upload(self) -> None:
        for extra, explanation in (
            (["--similarity", "0.8"], "--similarity"),
            (["--lyric", "词" * 5001], "5000"),
            (["--prompt", "曲" * 3001], "3000"),
        ):
            argv = ["yinchao_music.py", "reference", "--audio-file", "ref.wav", *extra]
            with (
                self.subTest(flag=extra[0]),
                patch.object(yinchao_music.sys, "argv", argv),
                patch.object(yinchao_music, "_resolve_api_key", return_value="secret"),
                patch.object(yinchao_music, "upload_audio_file") as upload,
                patch.object(yinchao_music, "_request_json") as network,
                redirect_stdout(io.StringIO()) as stdout,
            ):
                self.assertEqual(1, yinchao_music.main())
                self.assertIn(explanation, stdout.getvalue())
                upload.assert_not_called()
                network.assert_not_called()

    def test_model_specific_limits_accept_boundary_and_reject_overflow(self) -> None:
        source = {"audio_type": "audio_id", "audio_content": "song-1"}
        cases = (
            (yinchao_music.submit_song, {}, 3000, 5000),
            (yinchao_music.submit_instrumental, {}, 3000, None),
            (yinchao_music.submit_reference, {"reference_audio": source}, 3000, 5000),
            (yinchao_music.generate_lyrics, {}, 2000, None),
        )
        for submit, extra, prompt_limit, lyric_limit in cases:
            payload_args = {**extra, "prompt": "曲" * prompt_limit}
            if lyric_limit:
                payload_args["lyric"] = "歌" * lyric_limit
            with self.subTest(operation=submit.__name__), patch.object(
                yinchao_music, "_request_json", return_value={"id": "task-1"}
            ) as request_json:
                submit(api_key="secret", **payload_args)
                request_json.assert_called_once()
                payload = request_json.call_args.kwargs["payload"]
                self.assertEqual(payload_args["prompt"], payload["prompt"])
                if lyric_limit:
                    self.assertEqual(payload_args["lyric"], payload["lyric"])
                request_json.reset_mock()
                with self.assertRaisesRegex(ValueError, str(prompt_limit)):
                    submit(
                        api_key="secret",
                        **{**payload_args, "prompt": "曲" * (prompt_limit + 1)},
                    )
                if lyric_limit:
                    with self.assertRaisesRegex(ValueError, str(lyric_limit)):
                        submit(
                            api_key="secret",
                            **{**payload_args, "lyric": "歌" * (lyric_limit + 1)},
                        )
                request_json.assert_not_called()

    def test_reference_without_prompt_or_lyrics_supplies_default_prompt(self) -> None:
        source = {"audio_type": "audio_id", "audio_content": "song-1"}
        with patch.object(yinchao_music, "_request_json") as request_json:
            yinchao_music.submit_reference(source, "secret", prompt="")
        payload = request_json.call_args.kwargs["payload"]
        self.assertEqual("v5.0", payload["model"])
        self.assertEqual(source, payload["reference_audio"])
        self.assertEqual(yinchao_music.DEFAULT_REFERENCE_PROMPT, payload["prompt"])
        self.assertNotIn("lyric", payload)

    def test_extend_is_rejected_without_request(self) -> None:
        source = {"audio_type": "audio_id", "audio_content": "song-1"}
        with patch.object(yinchao_music, "_request_json") as request_json:
            with self.assertRaisesRegex(ValueError, "已下线"):
                yinchao_music.submit_extend(source, "secret", extend_at=60)
        request_json.assert_not_called()

    def test_extend_cli_stops_before_credentials_upload_or_network(self) -> None:
        cases = (
            ["extend"],
            ["extend", "--audio-file", "/missing.mp3", "--extend-at", "60", "--no-wait"],
        )
        for argv in cases:
            stdout = io.StringIO()
            with (
                self.subTest(argv=argv),
                patch.object(yinchao_music.sys, "argv", ["yinchao_music.py", *argv]),
                patch.object(yinchao_music, "_resolve_api_key") as credentials,
                patch.object(yinchao_music, "prepare_create_reference") as prepare,
                patch.object(yinchao_music, "urlopen") as network,
                redirect_stdout(stdout),
            ):
                self.assertEqual(1, yinchao_music.main())
                payload = json.loads(stdout.getvalue())
                self.assertFalse(payload["ok"])
                self.assertIn("已下线", stdout.getvalue())
                credentials.assert_not_called()
                prepare.assert_not_called()
                network.assert_not_called()

    def test_extend_upload_type_is_rejected_without_reading_file(self) -> None:
        with (
            patch.object(yinchao_music.Path, "read_bytes") as read,
            patch.object(yinchao_music, "urlopen") as network,
        ):
            with self.assertRaisesRegex(ValueError, "已下线"):
                yinchao_music.upload_audio_file(
                    "/missing.mp3", "secret", upload_type="extend"
                )
            read.assert_not_called()
            network.assert_not_called()


class SubmitCreateTests(unittest.TestCase):
    def test_create_submits_full_v50_payload_without_clap(self) -> None:
        ref = {"audio_type": "upload_id", "audio_content": "ref-file-1"}
        with patch.object(
            yinchao_music, "_request_json", return_value={"id": "task-create"}
        ) as request_json:
            result = yinchao_music.submit_create(
                "secret",
                prompt=" 海边民谣 ",
                lyric="[verse]\n风吹过",
                title=" 晚风 ",
                image_id=" img-1 ",
                lyrics_mode="snippet",
                language=" mandarin ",
                genre=[" pop , folk ", ""],
                mood=["warm", "healing"],
                instruments=["piano, acoustic guitar"],
                gender=" Female ",
                reference_audio=ref,
                count=1,
            )

        self.assertEqual({"id": "task-create"}, result)
        request_json.assert_called_once_with(
            "POST",
            "/api/v1/song/create",
            "secret",
            payload={
                "model": "v5.0",
                "instrumental": False,
                "n": 1,
                "prompt": "海边民谣\n情绪为 warm、healing",
                "lyric": "[verse]\n风吹过",
                "title": "晚风",
                "image_id": "img-1",
                "genre": ["pop", "folk"],
                "instruments": ["piano", "acoustic guitar"],
                "gender": "female",
                "reference_audio": ref,
            },
            base_url=yinchao_music.DEFAULT_BASE_URL,
            timeout=60,
        )

    def test_create_supports_image_only_vocal_and_label_only_instrumental(self) -> None:
        with patch.object(
            yinchao_music, "_request_json", return_value={"id": "task-1"}
        ) as request_json:
            yinchao_music.submit_create("secret", image_id="img-1")
            self.assertEqual(
                {
                    "model": "v5.0",
                    "instrumental": False,
                    "n": 2,
                    "image_id": "img-1",
                },
                request_json.call_args.kwargs["payload"],
            )
            yinchao_music.submit_create(
                "secret",
                instrumental=True,
                instruments=["piano"],
            )
            self.assertEqual(
                {
                    "model": "v5.0",
                    "instrumental": True,
                    "n": 2,
                    "instruments": ["piano"],
                },
                request_json.call_args.kwargs["payload"],
            )

    def test_create_validation_rejects_invalid_combinations_and_limits(self) -> None:
        cases = (
            ({}, "提示词、歌词或图片"),
            ({"genre": ["pop"]}, "提示词、歌词或图片"),
            ({"instrumental": True}, "提示词、图片、曲风、乐器或参考音频"),
            ({"instrumental": True, "prompt": "钢琴", "lyric": "唱词"}, "不能传歌词"),
            ({"prompt": "曲" * 3001}, "3000"),
            ({"lyric": "歌" * 5001}, "5000"),
            ({"prompt": "民谣", "title": "名" * 101}, "100"),
            ({"prompt": "民谣", "language": "a" * 33}, "32"),
            ({"prompt": "民谣", "gender": "a" * 33}, "32"),
            ({"prompt": "民谣", "lyrics_mode": "short"}, "full 或 snippet"),
            ({"prompt": "民谣", "genre": ["pop"] * 11}, "最多 10 项"),
            ({"prompt": "民谣", "mood": ["a" * 51]}, "50 个字符"),
            ({"prompt": "民谣", "lyric_timing": "false"}, "布尔值"),
            ({"instrumental": True, "instruments": ["男声", "backing vocal"]}, "参考音频"),
            ({"mood": ["明快"], "gender": "duet"}, "提示词、歌词或图片"),
        )
        for kwargs, pattern in cases:
            with self.subTest(kwargs=kwargs):
                with self.assertRaisesRegex(ValueError, pattern):
                    yinchao_music.submit_create("secret", **kwargs)

    def test_reference_file_sends_audio_in_multipart_body(self) -> None:
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(yinchao_music, "urlopen") as urlopen,
        ):
            path = Path(tmp) / "sample.wav"
            path.write_bytes(b"test audio")
            urlopen.return_value.__enter__.return_value.read.return_value = b'{"id":"file-1"}'
            ref = yinchao_music.prepare_create_reference(
                audio_file=str(path), audio_url=None, audio_id=None,
                api_key="secret", progress=False,
            )
        self.assertEqual({"audio_type": "upload_id", "audio_content": "file-1"}, ref)
        request = urlopen.call_args.args[0]
        self.assertTrue(request.full_url.endswith("/api/v1/file/upload"))
        self.assertIn(b'name="upload_type"\r\n\r\naudio\r\n', request.data)

    def test_upload_media_url_and_prepare_sources(self) -> None:
        with patch.object(
            yinchao_music, "_request_json", return_value={"id": "file-123"}
        ) as request_json:
            image_id = yinchao_music.prepare_image_source(
                image_file=None,
                image_url="https://files.example.com/cover.png",
                image_id=None,
                api_key="secret",
                progress=False,
            )
            ref = yinchao_music.prepare_create_reference(
                audio_file=None,
                audio_url="https://files.example.com/ref.mp3",
                audio_id=None,
                api_key="secret",
                progress=False,
            )
        self.assertEqual("file-123", image_id)
        self.assertEqual({"audio_type": "upload_id", "audio_content": "file-123"}, ref)
        self.assertEqual(2, request_json.call_count)
        self.assertEqual("/api/v1/file/upload-url", request_json.call_args_list[0].args[1])
        self.assertEqual(
            {"upload_type": "image", "url": "https://files.example.com/cover.png"},
            request_json.call_args_list[0].kwargs["payload"],
        )
        self.assertEqual(
            {"upload_type": "audio", "url": "https://files.example.com/ref.mp3"},
            request_json.call_args_list[1].kwargs["payload"],
        )

    def test_main_create_validates_before_uploading_files(self) -> None:
        stdout = io.StringIO()
        with (
            patch.object(yinchao_music, "_resolve_api_key", return_value="secret"),
            patch.object(
                yinchao_music.sys,
                "argv",
                [
                    "yinchao_music.py",
                    "create",
                    "--instrumental",
                    "--lyric",
                    "不能传歌词",
                    "--image-file",
                    "/tmp/does-not-matter.png",
                ],
            ),
            patch.object(yinchao_music, "prepare_image_source") as prepare_img,
            patch.object(yinchao_music, "prepare_create_reference") as prepare_ref,
            redirect_stdout(stdout),
        ):
            exit_code = yinchao_music.main()

        self.assertEqual(1, exit_code)
        self.assertIn("纯音乐不能传歌词", stdout.getvalue())
        prepare_img.assert_not_called()
        prepare_ref.assert_not_called()

    def test_main_create_submits_and_waits(self) -> None:
        submitted = {"id": "task-create", "choices": []}
        completed = {
            "id": "task-create",
            "choices": [
                {
                    "status": "done",
                    "title": "晚风",
                    "audio_url": "https://example.com/create.mp3",
                    "lyric": "[verse]\n风吹过",
                }
            ],
        }
        stdout = io.StringIO()
        with (
            patch.object(yinchao_music, "_resolve_api_key", return_value="secret"),
            patch.object(
                yinchao_music.sys,
                "argv",
                [
                    "yinchao_music.py",
                    "create",
                    "--prompt",
                    "海边民谣",
                    "--genre",
                    "folk",
                    "--image-id",
                    "img-1",
                    "--audio-id",
                    "song-9",
                    "--n",
                    "1",
                    "--quiet",
                ],
            ),
            patch.object(
                yinchao_music, "submit_create", return_value=submitted
            ) as submit_create,
            patch.object(
                yinchao_music, "wait_for_task", return_value=completed
            ) as wait_for_task,
            redirect_stdout(stdout),
        ):
            exit_code = yinchao_music.main()

        self.assertEqual(0, exit_code)
        submit_create.assert_called_once_with(
            "secret",
            prompt="海边民谣",
            lyric="",
            instrumental=False,
            title="",
            image_id="img-1",
            lyrics_mode="full",
            language="",
            genre=["folk"],
            mood=[],
            instruments=[],
            gender="",
            timbre_id=None,
            lyric_timing=False,
            reference_audio={"audio_type": "audio_id", "audio_content": "song-9"},
            count=1,
            base_url=yinchao_music.DEFAULT_BASE_URL,
        )
        self.assertEqual(1, wait_for_task.call_args.kwargs["expected_count"])
        payload = json.loads(stdout.getvalue())
        self.assertTrue(payload["ok"])
        self.assertEqual("https://example.com/create.mp3", payload["songs"][0]["audio_url"])


class CreationV50Tests(unittest.TestCase):
    TIMBRE_ID = "11111111-1111-4111-8111-111111111111"

    def setUp(self) -> None:
        # 所有调用只检查提交的 JSON，不访问真实凭据、文件或网络。
        self.request = self._mock("_request_json", {"id": "task-1"})
        self.local = self._mock("upload_audio_file", "audio-1")
        self.remote = self._mock("upload_media_url", "audio-1")
        self.image = self._mock("upload_image_file", "image-1")
        self._mock("_resolve_api_key", "mock")

    def _mock(self, name, value):
        patcher = patch.object(yinchao_music, name, return_value=value)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def create(self, *args):
        argv = ["yinchao_music.py", "create", *args, "--no-wait", "--quiet"]
        with patch.object(sys, "argv", argv), redirect_stdout(io.StringIO()) as output:
            self.assertEqual(yinchao_music.main(), 0, output.getvalue())
        self.assertEqual(json.loads(output.getvalue())["task_id"], "task-1")
        self.assertEqual(self.request.call_args.args[1], "/api/v1/song/create")
        payload = self.request.call_args.kwargs["payload"]
        self.assertEqual(payload["model"], "v5.0")
        self.assertNotIn("mood", payload)
        return payload

    def test_documented_commands_send_valid_styles(self) -> None:
        references = MODULE_PATH.parents[1] / "references"
        for name in ("generation.md", "reference.md"):
            text = (references / name).read_text(encoding="utf-8")
            commands = re.findall(
                r"```bash\npython3 scripts/yinchao_music\.py create (.*?)\n```",
                text,
                re.S,
            )
            self.assertTrue(commands)
            for command in commands:
                with self.subTest(name=name, command=command):
                    args = shlex.split(command.replace("\\\n", " "))
                    payload = self.create(*args)
                    self.assertLessEqual(len(payload.get("prompt", "")), 3000)
                    for key, maximum, labels in (
                        ("genre", 3, yinchao_music.GENRES),
                        ("instruments", 4, yinchao_music.INSTRUMENTS),
                    ):
                        items = payload.get(key, [])
                        self.assertLessEqual(len(items), maximum)
                        self.assertEqual(len(items), len(set(items)))
                        self.assertTrue(set(items) <= labels.keys())
                    if "gender" in payload:
                        self.assertIn(payload["gender"], {"male", "female", "child"})

    def test_aliases_keep_order_and_move_free_text_to_prompt(self) -> None:
        payload = self.create(
            "--prompt",
            "黄昏",
            "--mood",
            "治愈,warm",
            "--mood",
            "治愈",
            "--genre",
            "国风,POP,流行,R&B,hip-hop,folk,民谣",
            "--instruments",
            "钢琴，Piano,木吉他,bass,电贝斯,二胡,长笛,古琴,lead vocal male",
            "--gender",
            "女声",
        )
        self.assertEqual(payload["genre"], ["pop", "rnb", "hiphop"])
        self.assertEqual(
            payload["instruments"],
            ["piano", "acoustic guitar", "electric bass", "erhu"],
        )
        self.assertEqual(payload["gender"], "female")
        self.assertEqual(
            payload["prompt"],
            "黄昏\n情绪为 治愈、warm\n曲风为 国风、folk\n乐器为 长笛、古琴",
        )
        self.assertNotIn("lyric_timing", payload)
        self.assertNotIn("timbre_id", payload)

    def test_canonical_labels_and_chinese_translations_match(self) -> None:
        for field, labels in (
            ("genre", yinchao_music.GENRES),
            ("instruments", yinchao_music.INSTRUMENTS),
        ):
            for key, display in labels.items():
                with self.subTest(label=key):
                    yinchao_music.submit_create(
                        "mock", prompt="雪", **{field: [display, key]}
                    )
                    body = self.request.call_args.kwargs["payload"]
                    self.assertEqual(body[field], [key])
                    self.assertEqual(body["prompt"], "雪")

    def test_prompt_boundary_keeps_only_whole_extra_labels(self) -> None:
        suffix = "\n情绪为 warm"
        for free in (0, len(suffix) - 1, len(suffix)):
            prompt = "风" * (3000 - free)
            body = self.create("--prompt", prompt, "--mood", "warm")
            self.assertEqual(
                body["prompt"], prompt + (suffix if free == len(suffix) else "")
            )

    def test_instrumental_removes_vocals_and_accepts_legacy_mood(self) -> None:
        payload = self.create(
            "--instrumental",
            "--mood",
            "安静",
            "--gender",
            "Female",
            "--instruments",
            "童声,backing vocal,和声",
            "--language",
            "english",
            "--lyrics-mode",
            "snippet",
        )
        self.assertEqual(
            payload,
            {
                "model": "v5.0",
                "instrumental": True,
                "n": 2,
                "prompt": "情绪为 安静",
            },
        )

    def test_reference_only_bgm_accepts_all_sources(self) -> None:
        for flag, value, kind in (
            ("--audio-id", "song-2", "audio_id"),
            ("--audio-upload-id", "audio-1", "upload_id"),
            ("--audio-file", "ref.wav", "upload_id"),
            ("--audio-url", "https://example.com/ref.mp3", "upload_id"),
        ):
            with self.subTest(flag=flag):
                payload = self.create("--instrumental", flag, value, "--n", "1")
                self.assertNotIn("prompt", payload)
                self.assertEqual(
                    payload["reference_audio"],
                    {
                        "audio_type": kind,
                        "audio_content": "song-2" if kind == "audio_id" else "audio-1",
                    },
                )
        self.local.assert_called_once()
        self.remote.assert_called_once()

    def test_optional_vocal_features_with_reference_and_lyrics(self) -> None:
        words = "[verse]\n星光照进来\n[chorus]\n数到 3"
        payload = self.create(
            "--lyric",
            words,
            "--timbre-id",
            self.TIMBRE_ID,
            "--lyric-timing",
            "--audio-id",
            "song-1",
            "--instruments",
            "童声,钢琴",
            "--n",
            "1",
        )
        self.assertEqual(payload["timbre_id"], self.TIMBRE_ID)
        self.assertIs(payload["lyric_timing"], True)
        self.assertEqual(payload["lyric"], words)
        self.assertEqual(payload["gender"], "child")
        self.assertEqual(payload["instruments"], ["piano"])
        self.assertEqual(payload["reference_audio"]["audio_content"], "song-1")
        self.assertNotIn("prompt", payload)

    def test_auto_lyrics_and_free_voice_preserve_description(self) -> None:
        body = self.create(
            "--prompt",
            "重逢",
            "--gender",
            "合唱",
            "--language",
            "mandarin",
            "--lyrics-mode",
            "snippet",
            "--lyric-timing",
        )
        self.assertNotIn("gender", body)
        self.assertIn("合唱", body["prompt"])
        self.assertEqual(body["language"], "mandarin")
        self.assertEqual(body["lyrics_mode"], "snippet")
        self.assertTrue(body["lyric_timing"])

    def test_invalid_inputs_stop_before_any_upload_or_submission(self) -> None:
        for args, error in (
            (["--instrumental", "--timbre-id", self.TIMBRE_ID], "音色"),
            (["--instrumental", "--lyric-timing"], "打轴"),
            (["--prompt", "城市", "--timbre-id", "oops"], "UUID"),
            (["--prompt", "城市", "--lyric", "[verse]\n【副歌】♪🎵！！"], "唱词"),
            (["--lyric", "〔前奏〕［Intro］〖verse〗"], "唱词"),
            (["--mood", "轻快"], "提示词、歌词或图片"),
            (["--prompt", "春", "--timeout", "0"], "--timeout"),
        ):
            argv = ["yc", "create", "--audio-file", "ref.wav", *args]
            if error != "提示词、歌词或图片":
                argv += ["--image-file", "scene.png"]
            with (
                self.subTest(args=args),
                patch.object(sys, "argv", argv),
                redirect_stdout(io.StringIO()) as output,
            ):
                self.assertEqual(yinchao_music.main(), 1)
                self.assertIn(error, output.getvalue())
                self.local.assert_not_called()
                self.image.assert_not_called()
                self.request.assert_not_called()

    def test_empty_media_source_never_silently_generates_without_it(self) -> None:
        for flag in (
            "--image-id",
            "--image-file",
            "--image-url",
            "--audio-id",
            "--audio-upload-id",
            "--audio-file",
            "--audio-url",
        ):
            argv = ["yc", "create", "--prompt", "夜晚", flag, "", "--no-wait"]
            with (
                self.subTest(flag=flag),
                patch.object(sys, "argv", argv),
                redirect_stdout(io.StringIO()) as output,
            ):
                self.assertEqual(yinchao_music.main(), 1)
                self.assertIn("来源不能为空", output.getvalue())
        self.local.assert_not_called()
        self.remote.assert_not_called()
        self.image.assert_not_called()
        self.request.assert_not_called()

    def test_second_version_id_survives_failure_and_can_be_reused(self) -> None:
        result = yinchao_music._normalize_song(
            {
                "id": "task-1",
                "choices": [
                    {"status": "fail", "id": "song-1"},
                    {
                        "status": "done",
                        "id": "song-2",
                        "audio_url": "https://example.com/2.mp3",
                    },
                ],
            }
        )
        self.assertEqual(result["status"], "partial")
        (song,) = result["songs"]
        self.assertEqual(song["index"], 2)
        self.assertEqual(song["song_id"], "song-2")
        body = self.create("--instrumental", "--audio-id", song["song_id"], "--n", "1")
        self.assertEqual(
            body["reference_audio"],
            {"audio_type": "audio_id", "audio_content": "song-2"},
        )
        self.local.assert_not_called()
        self.remote.assert_not_called()

    def test_timing_result_is_per_song_and_failure_keeps_audio(self) -> None:
        choices = [
            {
                "status": "done",
                "id": f"song-{i}",
                "audio_url": f"https://example.com/{i}.mp3",
                "lyric": "原文",
                "lyric_timing_status": status,
                "lyric_timing_url": f"https://example.com/{i}.json",
            }
            for i, status in enumerate(("ready", "failed"), start=1)
        ]
        task = {"id": "task-1", "choices": choices}
        self.request.return_value = task
        argv = ["yc", "status", "--task-id", "task-1", "--quiet"]
        with patch.object(sys, "argv", argv), redirect_stdout(io.StringIO()) as output:
            self.assertEqual(yinchao_music.main(), 0)
        self.request.assert_called_once()
        self.assertEqual(self.request.call_args.args[:2], ("GET", "/api/v1/task/query"))
        result = json.loads(output.getvalue())
        self.assertTrue(result["ok"])
        first, second = result["songs"]
        self.assertEqual(first["song_id"], "song-1")
        self.assertEqual(first["lyric_timing_status"], "ready")
        self.assertEqual(first["lyric_timing_url"], "https://example.com/1.json")
        self.assertEqual(second["lyric_timing_status"], "failed")
        self.assertNotIn("lyric_timing_url", second)
        self.assertEqual(second["audio_url"], "https://example.com/2.mp3")
        self.assertEqual(second["lyric"], "原文")
        human = yinchao_music._format_song(task)
        self.assertIn("https://example.com/1.json", human)
        self.assertNotIn("https://example.com/2.json", human)
        self.assertIn("逐字歌词暂不可用", human)

    def test_missing_timing_info_is_not_fabricated(self) -> None:
        self.request.return_value = {
            "id": "task-1",
            "choices": [{"status": "done", "audio_url": "https://example.com/1.mp3"}],
        }
        argv = [
            "yc",
            "create",
            "--prompt",
            "春",
            "--lyric-timing",
            "--human",
            "--n",
            "1",
            "--quiet",
        ]
        with patch.object(sys, "argv", argv), redirect_stdout(io.StringIO()) as output:
            self.assertEqual(yinchao_music.main(), 0)
        self.request.assert_called_once()
        self.assertIn("https://example.com/1.mp3", output.getvalue())
        self.assertIn("逐字歌词暂不可用", output.getvalue())
        self.assertNotIn(".json", output.getvalue())


class RecoveryTests(unittest.TestCase):
    def _cli(self, *args: str) -> dict:
        with (
            patch.object(sys, "argv", ["yc", *args, "--quiet"]),
            patch.object(yinchao_music, "_resolve_api_key", return_value="mock"),
            patch.object(yinchao_music.time, "sleep"),
            redirect_stdout(io.StringIO()) as output,
        ):
            yinchao_music.main()
        return json.loads(output.getvalue())

    def test_broken_poll_response_can_resume_without_resubmitting(self) -> None:
        pending = {"id": "task-1", "choices": [{"status": "running"}]}
        done = {"status": "done", "audio_url": "https://example.com/song.mp3"}
        errors = (IncompleteRead(b"{"), RemoteDisconnected(), ConnectionResetError())
        for error in errors:
            with (
                self.subTest(error=type(error)),
                patch.object(yinchao_music, "urlopen") as http,
            ):
                read = http.return_value.__enter__.return_value.read
                read.side_effect = chain([json.dumps(pending).encode()], repeat(error))
                result = self._cli("create", "--prompt", "雨", "--n", "1")
                self.assertEqual(result["status"], "processing")
                self.assertEqual(result["task_id"], "task-1")
                self.assertGreater(http.call_count, 1)

                complete = {"id": "task-1", "choices": [done]}
                read.side_effect = [json.dumps(complete).encode()]
                resumed = self._cli("status", "--task-id", result["task_id"])
                self.assertEqual(resumed["songs"][0]["audio_url"], done["audio_url"])
                requests = [call.args[0] for call in http.call_args_list]
                self.assertEqual(requests[0].get_method(), "POST")
                for request in requests[1:]:
                    self.assertEqual(request.get_method(), "GET")
                    self.assertIn("task_id=task-1", request.full_url)

    def test_broken_submission_response_does_not_retry(self) -> None:
        with patch.object(yinchao_music, "urlopen") as http:
            read = http.return_value.__enter__.return_value.read
            read.side_effect = IncompleteRead(b"{")
            result = self._cli("create", "--prompt", "雨", "--no-wait")
        http.assert_called_once()
        self.assertEqual(http.call_args.args[0].get_method(), "POST")
        self.assertFalse(result["ok"])
        message = result["error"]["message"]
        self.assertIn("无法确认", message)
        self.assertIn("核对", message)
        self.assertIn("不要重复提交", message)

    def test_http_error_with_truncated_body_keeps_status_and_does_not_resubmit(self) -> None:
        for code in (400, 503):
            with self.subTest(code=code), patch.object(yinchao_music, "urlopen") as http:
                error = HTTPError("https://example.com", code, "error", {}, io.BytesIO())
                with patch.object(error, "read", side_effect=IncompleteRead(b"{")):
                    http.side_effect = error
                    result = self._cli("create", "--prompt", "雨")
                http.assert_called_once()
                self.assertFalse(result["ok"])
                message = result["error"]["message"]
                self.assertIn(f"HTTP {code}", message)
                self.assertEqual("不要重复提交" in message, code == 503)

    def _no_wait(self, response: dict, count: int = 1) -> dict:
        with patch.object(
            yinchao_music, "_request_json", return_value=response
        ) as request:
            result = self._cli(
                "create", "--prompt", "雨", "--n", str(count), "--no-wait"
            )
        request.assert_called_once()
        return result

    def test_no_wait_requires_task_id(self) -> None:
        for response in ({}, {"id": "  "}, {"id": None}, {"id": []}):
            with self.subTest(response=response):
                result = self._no_wait(response)
                self.assertFalse(result["ok"])
                self.assertIn("任务 ID", result["error"]["message"])

    def test_no_wait_does_not_finish_early_when_one_version_is_missing(self) -> None:
        done = {"status": "done", "audio_url": "https://example.com/song.mp3"}
        task = {"id": "task-2", "choices": [done]}
        result = self._no_wait(task, count=2)
        self.assertEqual(result["status"], "processing")
        self.assertEqual(result["task_id"], task["id"])
        self.assertEqual(result["songs"][0]["audio_url"], done["audio_url"])

    def test_no_wait_preserves_immediate_results(self) -> None:
        done = {"status": "done", "audio_url": "https://example.com/song.mp3"}
        failed = {"status": "fail", "error": "COMPOSE_SUBMIT_ERROR"}
        running = {"status": "running"}
        for choices, status in (
            ([done], "done"),
            ([failed], "failed"),
            ([{"status": "cancelled"}], "failed"),
            ([failed, done], "partial"),
            ([failed, running], "processing"),
            ([done, running], "processing"),
            ([running], "submitted"),
        ):
            with self.subTest(choices=choices):
                task = {"id": "task-1", "choices": choices}
                result = self._no_wait(task, len(choices))
                self.assertEqual(result.get("status", "done"), status)
                self.assertEqual(result["ok"], status in ("done", "submitted"))
                self.assertEqual(result["task_id"], task["id"])
                if done in choices:
                    self.assertEqual(result["songs"][0]["audio_url"], done["audio_url"])
                if failed in choices:
                    self.assertEqual(result["errors"][0]["message"], failed["error"])

    def test_no_wait_human_shows_failure_and_id_for_remaining_song(self) -> None:
        task = {
            "id": "task-1",
            "choices": [{"status": "fail", "error": "提交失败"}, {"status": "running"}],
        }
        argv = ["yc", "create", "--prompt", "雨", "--n", "2", "--no-wait", "--human"]
        with (
            patch.object(sys, "argv", argv),
            patch.object(yinchao_music, "_resolve_api_key", return_value="mock"),
            patch.object(yinchao_music, "_request_json", return_value=task),
            redirect_stdout(io.StringIO()) as output,
        ):
            yinchao_music.main()
        self.assertIn("提交失败", output.getvalue())
        self.assertIn("task-1", output.getvalue())

    def test_polling_error_preserves_task_id_for_resume(self) -> None:
        pending = {"id": "task-resume", "choices": [{"status": "running"}]}
        with (
            patch.object(
                yinchao_music.time,
                "monotonic",
                side_effect=[0.0, 0.0, 0.0],
            ),
            patch.object(yinchao_music.time, "sleep"),
            patch.object(
                yinchao_music,
                "query_task",
                side_effect=yinchao_music.YinchaoAPIError(None, "temporary"),
            ),
        ):
            result = yinchao_music.wait_for_task(
                pending,
                "secret",
                timeout=10,
                interval=1,
                progress=False,
            )

        self.assertEqual("task-resume", result["id"])
        self.assertTrue(result["polling_error"])
        self.assertIn("继续查询", result["message"])

    def test_processing_json_contains_resume_information(self) -> None:
        payload = yinchao_music._normalize_song(
            {
                "id": "task-resume",
                "polling_timeout": True,
                "choices": [{"status": "running"}],
            }
        )
        self.assertFalse(payload["ok"])
        self.assertEqual("processing", payload["status"])
        self.assertEqual("task-resume", payload["task_id"])

    def test_waits_for_all_expected_choices(self) -> None:
        first_choice_only = {
            "id": "task-two",
            "choices": [
                {"status": "done", "audio_url": "https://example.com/one.mp3"}
            ],
        }
        complete = {
            "id": "task-two",
            "choices": [
                {"status": "done", "audio_url": "https://example.com/one.mp3"},
                {"status": "done", "audio_url": "https://example.com/two.mp3"},
            ],
        }
        with (
            patch.object(yinchao_music.time, "monotonic", return_value=0.0),
            patch.object(yinchao_music.time, "sleep"),
            patch.object(yinchao_music, "query_task", return_value=complete) as query,
        ):
            result = yinchao_music.wait_for_task(
                first_choice_only,
                "secret",
                timeout=10,
                interval=1,
                progress=False,
                expected_count=2,
            )

        self.assertEqual(2, len(result["choices"]))
        query.assert_called_once_with(
            "task-two", "secret", base_url=yinchao_music.DEFAULT_BASE_URL
        )


class OutputTests(unittest.TestCase):
    def test_normalized_song_hides_internal_fields(self) -> None:
        payload = yinchao_music._normalize_song(
            {
                "id": "task-1",
                "create_at": 123,
                "choices": [
                    {
                        "status": "done",
                        "title": "测试歌曲",
                        "audio_url": "https://example.com/song.mp3",
                        "lyric": "[VERSE]\n测试",
                        "duration": 120,
                        "size": 1024,
                    }
                ],
            }
        )
        self.assertEqual(
            {
                "ok": True,
                "type": "song",
                "songs": [
                    {
                        "title": "测试歌曲",
                        "audio_url": "https://example.com/song.mp3",
                        "lyric": "[VERSE]\n测试",
                    }
                ],
            },
            payload,
        )

    def test_done_choice_without_audio_is_reported_as_failure(self) -> None:
        payload = yinchao_music._normalize_song(
            {
                "id": "task-missing-audio",
                "choices": [{"status": "done", "title": "没有音频"}],
            }
        )

        self.assertFalse(payload["ok"])
        self.assertEqual("failed", payload["status"])
        self.assertIn("音频地址", payload["errors"][0]["message"])

    def test_empty_lyrics_response_is_reported_as_failure(self) -> None:
        payload = yinchao_music._normalize_lyrics({"title": "只有标题"})

        self.assertFalse(payload["ok"])
        self.assertIn("歌词", payload["error"]["message"])

    def test_missing_api_key_returns_safe_json_error(self) -> None:
        stdout = io.StringIO()
        with (
            patch.object(yinchao_music, "_resolve_api_key", return_value=""),
            patch.object(yinchao_music.sys, "argv", ["yinchao_music.py", "song", "--prompt", "测试"]),
            redirect_stdout(stdout),
        ):
            exit_code = yinchao_music.main()

        self.assertEqual(1, exit_code)
        output = stdout.getvalue()
        self.assertIn("YINCHAO_API_KEY", output)
        self.assertNotIn("secret", output)


if __name__ == "__main__":
    unittest.main()
