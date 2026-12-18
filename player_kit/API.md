# Python Bot 接口

提交 UTF-8 编码的单个 `bot.py`，不超过 512 KiB，只用 Python 3.13 标准库。裁判在新进程加载它，依次调用两个顶层函数。见可运行的 [bot_template.py](bot_template.py)。

```python
def reset(config, seed):
    global cfg
    cfg = config

def decide(observation):
    return {"move": 1, "turn": -1, "shoot": False}
```

`move` 为整数 -1、0、1，分别是倒车、停止、前进。`turn` 为整数 -1、0、1，分别是逆时针、保持、顺时针。`shoot` 必须是真正的布尔值。恰好返回这三个键。请勿使用标准输入或修改进程环境。调试时可在练习命令末尾增加 `--debug`。

### reset(config, seed)

每局调用一次。`seed` 是提供给 Bot 的随机种子，推荐用 `random.Random(seed)`。不提供未来补给表。`config` 为普通字典。

| 键 | 含义 |
| --- | --- |
| `seat` | 物理出生位 0 或 1，换边时改变 |
| `width, height` | 本局宽、高，以格为单位，切勿写死 |
| `walls` | 所有实心墙，包括外墙。每项为 `[xmin, ymin, xmax, ymax]`，已含厚度 |
| `hz, stride, limit, grace` | 物理频率、每决策步数、常规总步数、单车生存期 |
| `radius, shot_radius, pickup_radius` | 车、弹、道具半径 |
| `forward, reverse, turn, speed` | 前进、倒车、角速度、普通弹速度的正数大小，单位为格/秒或弧度/秒 |
| `life, cooldown, cap, power_time, powers` | 普通弹寿命、开火间隔、主弹上限、效果持续步数、道具名列表 |

### decide(observation)

存活时每 3 个物理步调用一次。`tick` 从 0 开始。位置、朝向、速度可为浮点数。所有剩余时长均以物理步计。协议通过 JSON 传递，对输入的修改不影响裁判。

- `me` 和 `enemy` 均含 `x, y, angle, alive, cooldown, power, remaining, slots`。无道具时 `power` 为空字符串。`slots` 是剩余主弹位。
- `bullets` 中每项含 `id, x, y, vx, vy, life, kind, own, armed`。`own` 表示自己的弹。`armed` 为真时可击中发射者。光束在一帧内结算。
- `pickups` 中每项含 `x, y, kind`。代码名与效果见 [规则](../RULES.md)。
- `survival_left` 在双方存活时为 `None`，否则为剩余生存步数。

`practice_maps.json` 是 `--seed 3107 --maps 10` 的公开练习地图清单。实际地图由裁判生成。可以在选手包内离线测试或自行编写模拟器。正式进程中只能访问提交的单个源文件及标准库，不可依赖练习包模块、工作区文件或网络。
