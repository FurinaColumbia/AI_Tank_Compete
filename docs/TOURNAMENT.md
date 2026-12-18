# AI坦克动荡争霸赛 · 双模型盲赛流程

## 赛前

Windows 上使用 64 位 Python 3.13.9 即可。裁判与选手进程都用本机解释器。全程不需要在仓库里放 API Key。先在本机审阅两位选手的代码再运行，建议使用无私人数据的本地标准用户账户并断开网络评测。

```powershell
py -3.13 compete.py plan private/round1
```

`plan` 生成私有的 `hidden.json`、可公开的 `commitment.json` 和一份 `player_kit.zip`。把承诺文件的原件保存到选手无法修改的位置，向双方发同一个 ZIP，分别解压到独立工作区。不要把整个私有目录分给选手。先记录仓库提交号、ZIP 的 SHA-256 和双方的环境信息。文件或裁判改动后使用新目录重新准备。

拟定 A 为 GPT 6.2 Sol High，B 为通过阿里云百炼 Token Plan 使用的 DeepSeek V4.1 Flash 1214 Max。二者均为赛前标签。组织者需单独确认实际模型标识、推理档位、允许的工具和时限。若接入条件不同，请如实记录。裁判不连接模型服务，不校验供应商身份。

## 计时和封卷

向两个独立工作区同时发送 `player_kit/PROMPT.md` 全文，人工计时 30 分钟。两边可练习，不得看对方提交或正式地图。到点停止编辑，保存两份文件，再执行封卷。示例假设把两份文件放在 `submissions` 下。

```powershell
py -3.13 compete.py seal private/round1 submissions/A/bot.py submissions/B/bot.py
py -3.13 compete.py official private/round1 --trust-local --jobs 2 --out results/round1
py -3.13 compete.py verify results/round1
Start-Process results/round1/index.html
```

`seal` 复制提交文件，保存版本、时间和 SHA-256，拒绝覆盖既有封卷。应单独留存 `sealed/seal.json`。正式命令读取封卷后的副本，先用模板检查 Windows 进程限制和通信，然后评 100 张图共 200 局。可用 `--name-a` 与 `--name-b` 设置核实后的名称。`--jobs` 以地图对并行，每个并行任务最多同时启动两个独立的 Bot 进程。先留出足够的 CPU 和内存，避免机器过载导致墙钟超时。

## 赛后核查

- `summary.json` 记录系统、Python 版本和进程内存上限。`identity_verified` 默认为假，名称与渠道不能代替服务端凭据。
- 比较赛前留存的 `commitment.json` 的 `sha256` 和 `summary.json` 中的 `commitment`，同时核对 `seal.json` 摘要。`verify` 检查 `reveal.json` 的承诺值、全部地图、动作、事件、判定和统计。使用与原运行相同的系统、Python 和裁判版本复核，避免不同数学库的浮点末位差异。
- `matches.jsonl` 中键 `winner` 和各数组按物理出生位记录，-1 为平局。`swap` 为真时第 1 号出生位属于 A。网页和 CSV 已换算回选手身份。技术判定可核对已记录的动作前缀和故障类别，无法通过动作记录重现真实 CPU 耗时。
- 使用 `--trust-local` 表示本机运行你已审阅的代码。每局、每方分别建立临时工作目录和新的独立解释器，传入少量运行所需环境变量。Windows 作业对象限制每方一个进程、256 MiB 内存。Python 审计钩子拦截常规网络、子进程和越界读写，工作进程报告 CPU 用时，外层另设通信超时。以上限制可减少程序误操作，无法充分隔离恶意代码或阻止蓄意篡改计时。不要运行未经审阅的提交。
- 不要提交 `private/`、`submissions/`、实际密钥或未公开种子。回放网页不依赖选手源文件，赛后可按需要单独分享。
