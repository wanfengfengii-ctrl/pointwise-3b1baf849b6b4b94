# 榆桥社区口述史馆共听服务

访谈整理员登记单声道整数 PCM，馆员预听并定版，放音员办理同室共听与按席补播，交班员按实际听毕及原声出处封册。每次推进以样本为单位。这个服务的现场出样通过回环 JSON HTTP 接口重跑。

## 运行

使用 Python 3.11 标准库。在项目目录运行 `python3 -B check_project.py` 执行完整回归，运行 `python3 -B demo.py` 走一遍工作日。演示使用临时数据库和动态回环端口。

```sh
python3 -B -m room.http_api --db workday.sqlite3 --port 8000 --demo-recording examples/workday.json
```

此命令只监听 `127.0.0.1`，启动时输出包含实际端口的 JSON。加 `--init-only` 可在不启动服务时初始化。同一数据库由一个值班进程使用，可停机后重开。只有显式提供 `--demo-recording` 才加载样例。重复初始化保留既有录段、定版和房间。若样例使用的录段号已经存在且内容不同，装载失败并保留原录段。

## HTTP 接口

向下列路径 POST 一个 JSON 对象。房号、席号、录段号和请求号是非空字符串。讲段号和册号是正整数。各类原请求号按房间及操作分别登记。

| 路径 | 请求字段 | 成功结果 |
| --- | --- | --- |
| `/recording` | `recording_id, samples` | 原录段号及登记的样本，201 |
| `/preview` | `recording_id, start, stop` | 精确切片和原出处 |
| `/publish` | `recording_id, start, stop` | 固定讲段及其样本、出处，201 |
| `/clip` | `clip_id` | 原固定讲段 |
| `/open` | `room_id, clip_id, seats` | 开放房间及登记席，201 |
| `/room` | `room_id` | 房间、固定讲段号、席位及开闭状态 |
| `/join` | `room_id, seat_id, clip_id, request_id` | 原领听号和本单当前结果 |
| `/leave` | `room_id, seat_id, order_id, request_id` | 原任次的断开确认及当时的实播位置 |
| `/advance` | `room_id, request_id, steps` | 实播号、区间起点、下一待发位置、实际样本和末样标记，或空闲；失答时为 202 `pending` |
| `/query` | `room_id, order_id` | `pending`、`owed`、`interrupted` 或 `completed`；只有听毕有 `receipt` |
| `/seal` | `room_id, request_id` | 固定交班册 |
| `/read_seal` | `seal_id` | 原交班册 |

例如样例装载后可请求预听。

```sh
curl -sS -H 'Content-Type: application/json' -d '{"recording_id":"r1","start":1,"stop":3}' http://127.0.0.1:8000/preview
```

录段是非空整数序列。预听和定版使用左闭右开的 `[start, stop)`，保留原样本值。房间只启用一个已定版讲段，登记席位互不重复。同一席一次只能接通一个领听。关耳机按原领听任次生效，新打开须用新号。重复领听号读取原单，重复关耳机号复领当时的断开确认。关闭后的房间拒绝新领听，既有办理仍可查回。

推进步数是正整数。接通、断开和出样按服务实际处理顺序生效；接通后的下一待发样本即开始到席。推进到当遍末样时停止，超出的步数不进入下一遍。已有实播可在无人接通时继续到末样。空闲房间只在仍有接通欠听时开播，已听毕而仍接通的席可以跟听。首执只认同一实播从首样至末样的同一领听，且永远保留首次完成的实播号。

播放提交与领听结清分别进行。失答时先返回待查。按原领听号查询可核对已提交的证据；推进正本未提交时，由原推进号继续办理，同室其他新推进返回 `advance_pending`。已提交的推进原号只复领原返回值。测试启动可启用 `--test-cuts`，在 `/advance` 传 `X-Workday-Cut: before_playback_commit` 或 `X-Workday-Cut: after_playback_commit`，分别在提交前回滚出样和在实际提交后扣留向控制端的回包。这两个切点都通过公开接口返回待查。

错误返回 `{"error": "错误码"}`。非法参数为 400，未知资源为 404，状态冲突为 409。接通欠听或待查均会阻止交班，其中待查也包括已断开的席。交班失败可重新办理。成功的封册请求复领同一册；册页按实播号和席号排序，保存领听号、讲段号、原录段和区间。后续定版及进程重开后仍可凭原册号读取。
