# 安全策略

## 报告安全问题

如果发现可能泄露 API Key、绕过认证、访问他人任务或造成其他安全影响的问题，请不要创建公开 Issue，也不要提交包含真实密钥或私人音频的复现材料。

请通过[音潮开放平台](https://platform.yinchaoyongxian.com/?register_channel=github)的官方联系渠道私下报告，并提供：

- 受影响的 Skill 版本
- 问题影响与触发条件
- 已去除密钥、个人信息和私人内容的最小复现说明
- 建议的联系方式

我们不会要求你通过聊天或 Issue 提供完整 API Key。

## 使用者注意事项

- 在 SkillHub、ClawHub、skills.sh、Codex、Claude Code 等本地 Agent 中，优先通过环境变量 `YINCHAO_API_KEY` 提供密钥；需要持久化配置时推荐使用 `~/.config/yinchao/.env`，需要按项目隔离时可使用当前目录 `.env`，也支持 `YINCHAO_API_KEY_FILE` 和显式 `--env-file`。
- 将所有凭据文件权限设为 `0600`，只在 `YINCHAO_API_KEY_FILE` 指向的文件中存放单行原始密钥；dotenv 文件使用 `YINCHAO_API_KEY=...`。不要把密钥本身放进命令行参数。
- Python 脚本只读取目标密钥，不会把 dotenv 的其他字段导入进程环境；已设置的进程环境变量始终覆盖文件来源。
- 在 DeepSeek Harness 中，优先通过 `$DSH_HOME/.credentials.yaml` 的 `refs.YINCHAO_API_KEY` 提供密钥，并将文件权限设为 `0600`；启动环境和 `.env` 仅作为兼容来源。
- DSH Plugin 在进程内解析凭据，只将密钥显式传给音潮 Python 子进程；不要把密钥放进工具参数、命令行或 `cordis.patch.yml`。
- 不要提交 `.env` 文件、终端日志或包含密钥的截图。
- 公开反馈前，移除任务 ID、私人音频地址和未发布歌词。
- 使用本地参考音频或创作图片时，脚本会将所选文件上传至音潮开放平台。歌曲续写已下线，旧 `extend` 命令不会上传文件。
- 上传前确认有权使用和分享所选文件，避免上传不必要的个人信息、机密录音或私密图片。
- 如果怀疑密钥泄露，请立即在音潮开放平台撤销并重新创建。
