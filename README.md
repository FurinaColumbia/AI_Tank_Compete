# 折线对决 · AI Tank Compete

用 Python 写一个能在迷宫中移动、躲避自己回弹、争夺补给的坦克 Bot。裁判离线跑完对局，在一个 HTML 文件里展示积分和精彩回放。所有地图按种子生成，地图与画面均不依赖商业游戏客户端。

## 在 Windows 上看一场练习赛

使用 64 位 Python 3.13，推荐 **3.13.9**。练习赛和正式赛都直接使用 Windows 本机 Python 标准库，无需 pip、密钥或服务器。下载并完整解压本仓库，双击根目录的 `QuickStart.cmd`。脚本用高级对中级跑 100 张图，每图换边一次，核验全部 200 局后打开回放页。每次运行单独创建结果目录。

也可以在根目录打开 PowerShell。没有 `py` 启动器时，把 `py -3.13` 换成 `python`。

```powershell
py -3.13 -V
py -3.13 compete.py practice --a hard --b medium --maps 100 --jobs 4 --seed 3107 --out results/demo
py -3.13 compete.py verify results/demo
Start-Process results/demo/index.html
```

`--maps` 是地图数，局数为它的两倍。为保留历史记录，`--out` 只能指向空目录或新目录。省略时使用 `results/` 下的时间戳。`--highlights` 控制精选局数，默认 12。直接打开结果目录下的 `index.html` 即可，源码目录中的 `web/index.html` 是未填充数据的模板。

- `index.html` 内嵌裁判复算的逐帧轨迹，支持变速、拖动、逐帧、筛选、切换弹道和分尺寸统计。分享这一个文件就能离线观看。空格播放或暂停，方向键逐帧。
- `summary.json` 给出版本、耗时、选手摘要、按图统计和选片编号。`scores.csv` 每行一局，A/B 始终指选手身份。
- `matches.jsonl` 记录种子、换边、动作、关键事件和终局摘要。`verify` 用同一版本的裁判重算全部对局，无需再次运行选手代码。

## 写 Bot

| 对手 | 特点 |
| --- | --- |
| `easy` 初级 | 定期改变移动方向，靠近对手时增加开火概率 |
| `medium` 中级 | 网格寻路、直线视野判断和瞄准 |
| `hard` 高级 | 竞争补给、尝试一次反射射击，预测短期弹道并比较转向和倒车路线 |

生成选手包后解压，进入 `workspace`，只改里面的 `bot.py`。模板可以直接运行。在完整仓库中也可以先把 `player_kit/bot_template.py` 复制为 `bot.py`。`--trust-local` 会运行本机 Python 代码，只用于本人编写或已审阅的程序。

```powershell
py -3.13 compete.py kit
py -3.13 -m zipfile -e out/player_kit.zip out/kit
cd out/kit/workspace
py -3.13 compete.py check-kit
py -3.13 compete.py practice --a bot.py --b easy --maps 3 --trust-local
py -3.13 compete.py practice --a bot.py --b medium --maps 10 --trust-local
py -3.13 compete.py practice --a bot.py --b hard --maps 10 --trust-local
```

完整规则见 [RULES.md](RULES.md)，接口见 [API.md](player_kit/API.md)，统一题面见 [PROMPT.md](player_kit/PROMPT.md)。按 [THIRD_PARTY.md](THIRD_PARTY.md) 保留开源组件的许可与修改说明。

## 在完整仓库组织比赛

选手包只含开发与练习所需文件。组织者在完整仓库阅读 [办赛流程](docs/TOURNAMENT.md)。可执行 `py -3.13 -m unittest discover -s tests -v` 验收。执行 `py -3.13 compare_maps.py` 复测不同尺寸与掩体密度的影响，详见 [地图实验](docs/MAPS.md)。

`engine/` 实现地图、碰撞与物理，`bots/` 存放三档陪练，`arena/` 负责选手进程、判罚、计分和报告，`web/` 存放回放模板。练习和精彩回放都不发起模型请求。
