# Futu 内部 CLI Contract

更新时间：2026-12-06

## 目标

把 `stock-analysis-skill` 中 `/hkipo` 和 `/research` 已用到的 Futu 只读能力迁移到 `stock-analysis-api`，底层通过官方 `futu` CLI（OAuth，`--format json`）接入云端 OpenAPI，不再依赖本地 OpenD、`futu-api` Python SDK 或外部 `futuapi` skill 脚本。

## 范围

新增内部 CLI：

```bash
uv run python scripts/futu_market_data.py <command> --json
```

第一阶段覆盖已被 `/hkipo` / `/research` / HK IPO 回测实际使用的能力：

- `global-state`：`futu auth status` 行情与登录状态预检，替代 `futuapi/scripts/quote/get_global_state.py`
- `ipo-list --market HK`：港股 IPO 当前池，替代 `futuapi/scripts/quote/get_ipo_list.py HK`
- `kline --code HK.00700 --start YYYY-MM-DD --end YYYY-MM-DD --ktype 1d --rehab none`：历史日 K，替代 HK IPO 回测里直接调用 Futu SDK
- `snapshot --codes HK.00700,US.AAPL`：港股 `/research` prompt 中需要的只读行情快照入口
- `symbol-rules --codes HK.00700,US.AAPL`：逐标的交易规则，只读输出 Futu snapshot 中的 `lot_size` / `price_spread`，缺失时回退到 `MarketSpec` 默认值

第二阶段补齐高频只读查询能力：

- `order-book --code HK.00700 --num 10`：盘口查询
- `ticker --code HK.00700 --num 500`：逐笔成交查询
- `rt-data --code HK.00700 [--section NORMAL|HK_DARK|...]`：分时数据查询
- `option-expirations --code US.AAPL`：期权到期日查询
- `option-chain --code US.AAPL --start YYYY-MM-DD --end YYYY-MM-DD --option-type CALL|PUT|ALL`：期权链查询
- `account --market HK --currency HKD`：Futu `SIMULATE` 账户资金只读查询
- `positions --market HK --code HK.00700`：Futu `SIMULATE` 持仓只读查询
- `orders --market HK --code HK.00700 --start YYYY-MM-DD --end YYYY-MM-DD --history`：Futu `SIMULATE` 订单只读查询
- `deals --market HK --code HK.00700 --start YYYY-MM-DD --end YYYY-MM-DD --history`：Futu `SIMULATE` 已成交订单映射的成交只读查询
- `cash-flow`：模拟盘云端 CLI 暂不支持，显式返回未支持错误（实盘账户对应 `futu account cash-logs`）

灰市 / 暗盘 watch 能力独立为 `scripts/grey_market_watch.py`，不塞进通用 Futu 查询 CLI。它复用 `FutuCliGateway` snapshot / order book，并额外处理暗盘时间窗、provider capability 状态、单次查询和调度节流；详见 `docs/specs/grey-market-watch.md`。

## 运行依赖

- 不再依赖 `futu-api` Python SDK 与本地 OpenD（`127.0.0.1:11111`）。
- 依赖本机安装官方 `futu` CLI（`~/.futu/bin/futu`，可通过 `FUTU_CLI_BIN` / `FUTU_CLI_TOKEN_FILE` 覆盖路径）。
- 内部 CLI 单次 Futu CLI 查询默认 30 秒超时，可通过 `FUTU_CLI_CALL_TIMEOUT_SECONDS`（兼容旧环境变量 `FUTU_OPEND_CALL_TIMEOUT_SECONDS`）覆盖；deadline 覆盖调用与清理阶段，设为 `0` 时禁用内部 deadline。
- skill 侧只解析 API root 与绝对 `uv`，不再调用外部 `futuapi` skill 脚本或其 Python venv。

## 非范围

- 不新增公共 HTTP API。
- 不实现真实交易、交易解锁、订阅推送或 OpenD 配置写入。
- 不在 `futu_market_data.py` 暴露下单、改单、撤单、交易解锁、订阅、提醒、自选股或配置写入类子命令。
- 不从 API 仓库反向调用外部 `futuapi` skill 脚本。

## 输出

所有命令 stdout 只输出 JSON：

```json
{
  "status": "ok",
  "source": "futu_cli",
  "data": []
}
```

失败时：

```json
{
  "status": "failed",
  "source": "futu_cli",
  "error": "..."
}
```

输出约束：

- stdout 必须是可被严格 JSON parser 解析的标准 JSON，不允许混入非 JSON 文本或调试日志。
- 成功路径不向 stderr 输出无关噪声。
- 原始数据里的 `NaN` / `Infinity` 等非有限数值统一归一化为 `null`。
- `ipo-list --market HK` 保留原始英文 `name`，同时可补充 `display_name`、`name_zh`、`name_zh_hant`、`name_en`、`english_name` 和 `name_source`，供上层 workflow 使用中文展示名与英文别名分离。
- 账户、持仓、订单和成交查询固定使用 Futu 模拟交易（`SIMULATE`），且只读展示最小必要信息；不得触发 `place_order`、`modify_order`、`cancel_order`、`unlock_trade`、`subscribe` 或其他写操作。
