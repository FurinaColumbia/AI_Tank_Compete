# AI坦克动荡争霸赛 · 选手包

在当前目录阅读 [统一题面](player_kit/PROMPT.md)、[竞赛规则](RULES.md) 和 [接口说明](player_kit/API.md)。使用 Python 3.13.9，只需标准库。根目录的 `bot.py` 是可以直接运行的提交模板。

```powershell
python compete.py check-kit
python compete.py practice --a bot.py --b easy --maps 3 --trust-local
python compete.py practice --a bot.py --b medium --maps 10 --trust-local
python compete.py practice --a bot.py --b hard --maps 10 --trust-local
```

命令行最后一行给出回放文件路径。双击该 `index.html` 即可离线观看。默认每批结果写入一个新的 `results` 子目录。

`--trust-local` 直接在本机运行代码，请只运行自己的 Bot 或已经审阅的代码。`check-kit` 可检查初始工具文件是否被意外修改，允许修改根目录的 `bot.py`。只提交这一个文件。第三方许可见 [THIRD_PARTY.md](THIRD_PARTY.md)。
