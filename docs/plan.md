# 当前任务计划

更新时间：2026-08-22

## 当前目标

- 已为 Stock Daily 的盘面归因窗口补充 `daily-pack.previous_as_of`，保持一次性、
  只读、无持久化 contract，并通过 CLI / service 全量回归。

- 审计当前项目完成度，明确已经可用的功能面、仍属 MVP 的能力与下一阶段优先级。
- 将配套 `stock-analysis-skill` 从独立仓库整合到
  `.agents/skills/stock-analysis/`，与 API contract 同版本提交和回归。
- 把 Stock Daily 的首批指数 / 收益率直连请求抽到 API 无状态数据层。
- 将 Stock Daily 的中国指数覆盖从上证、沪深 300 扩展到深证成指、中证 500、
  创业板指和科创 50，保持相同截点、fallback 与来源审计。
- 新增 `market_data_query.py daily-pack` 一次性严格 JSON CLI，默认且仅允许
  `persistence=none`，在 FastAPI 未启动时可由 Skill / Agent 调用。
- 保留 Stock Daily 的新闻采集和行业热度算法，先完成低风险的六项行情迁移。
- 优先补齐模拟盘自动交易进入定时轮询前的高 ROI 基础能力：SQLite 持久化 ledger 与内部 dry-run `run_once` CLI
- 补齐模拟盘盘后只读闭环 MVP：从 SQLite ledger 生成每日操作 / 行情摘要，并产出需要人工批准的结构化 `strategy_proposal`
- 补齐显式 opt-in 的 Futu `SIMULATE` broker adapter，默认仍保持 dry-run，禁止真实交易与 `unlock_trade`
- 将 skill / agent 标准化 CLI 能力彻底收口到 `stock-analysis-api`
- 新增内部 `poll_realtime_quotes` CLI，承接原 `stock-analysis-skill` 中的 A 股 / ETF 日内行情轮询逻辑
- 保持 `scripts/stock_analyze.py` 继续作为唯一客观分析 CLI，不改公共 HTTP API
- 启动模拟盘自动交易一期：把 Futu/OpenD 作为 API 内部正式 data provider / broker adapter 接入，先建立确定性 `run_once` 执行闭环
- 迁移 `stock-analysis-skill` `/hkipo` 与 `/research` 已用到的 Futu/OpenD 只读能力到 API 内部 CLI，逐步删除 skill 对 `futuapi` 脚本的运行依赖
- 继续补齐高 ROI Futu/OpenD 只读 provider 能力，优先支持盘口、逐笔、分时、期权链、账户、资金、持仓、订单、成交和流水查询，保持禁止写入、订阅、交易解锁和真实交易
- 已按用户要求统一路线图路径为 `PLAN/ROADMAP.md`，规划自动盯盘、Alpha 挖掘、因子评估、策略版本治理、人工审批和自我迭代路线；后续实施仍需同步维护本文档作为当前状态入口
- 已落地 P1 Alpha 扫描 MVP、P2 因子评估 MVP、P4 策略 registry MVP、P6 Alpha 日报 MVP、P5 自动盯盘 worker MVP、独立 evaluator / judge gate MVP 和离线 agent teams research loop MVP；Alpha 自挖掘 / 自迭代的离线 proposal 链路已能串起来，日内 worker 可读取 active strategy 做只读 watch summary，但策略生效仍必须人工 approve / activate
- 已明确治理原则：模型在达到评估门槛前可以自动研究迭代；进入候选策略审核前应由独立 evaluator / judge 角色复核，避免同一个 Agent 既开发、回测又最终评估
- 当前优先级调整：Tushare 过期期间优先跑通 Futu 驱动的港股 / 美股 Alpha 研究链路；HK / US 的 `universe all` 已改为只扫描本地已有日线覆盖的标的，显式 `--symbols` 仍保留缺口暴露用于排障
- 本轮补齐 HK / US 显式多标的日线补库入口：`sync-market-data --scope symbol --symbols ...` 复用 Futu 只读日 K，一次性扩充本地 Alpha universe 覆盖
- 本轮新增 tracked Alpha universe seed：`config/alpha_universe_seeds.json` 提供 `hk_core` / `us_core`，`sync-market-data --universe-seed ...` 可直接按种子补本地日线仓
- 本轮新增 Alpha universe seed 运行状态面：`scripts/alpha_universe_seed_status.py` 只读检查 tracked seed 在本地日线仓中的 missing / incomplete / stale 覆盖缺口
- 本轮继续补齐 MarketSpec 与策略评估机制：把 CN / HK / US 的最小市场规则独立成 contract，并让 judge 支持 active champion vs challenger 增量评估
- 本轮补齐 Alpha 自迭代的组合级回测 evidence：Qlib 只作为框架组织思路参考，不接入其旧因子库；策略是否进入人工审核必须看 native backtest、模拟盘 ledger 和独立 judge gate
- 本轮继续补齐成熟评估窗口：当请求日期落在最新交易日时，Alpha evaluate / backtest 自动剔除 forward return 尚未成熟的尾部样本，避免日常运行被误判为数据缺口
- 本轮新增港股 IPO 暗盘 / OTC 只读 watch 入口：通过 API 内部 `grey_market_watch.py` 支持暗盘时段定时查询；Futu 为正式 provider，Tiger / Fosun 等未接入正式授权 API 时明确返回 `unsupported`
- 本轮补齐 `/otc` skill 调用所需的 API contract：`grey_market_watch.py --once` 支持暗盘时段内单次查询，不受 scheduler tick 节流状态影响；默认 tick 模式继续服务 `--loop=300s` 这类定时轮询。
- 本轮开始补齐更真实市场规则：新增 `futu_market_data.py symbol-rules`，从 Futu snapshot 暴露逐标的 `lot_size` / `price_spread`，缺失时回退到 `MarketSpec` 默认值。
- 本轮开始落实 Alpha / 模拟盘自迭代任务链：新增持久化 task-chain worker，先跑通 due task、lease、防重入、append-only run log、小时汇报和日终纠偏 review 结构。
- 本轮收紧 task-chain 策略迭代门槛：KOL 预检返回 `agent_required` 时只代表需要 Agent 生成最终报告，不能触发 `strategy_iteration`；策略迭代必须等到 KOL 情报正文落地后才消费新闻 / KOL / 板块输入。

## 当前进展（2026-07-30）

- Daily market pack 已从 6 项扩展为 10 项：新增深证成指、中证 500、创业板指和
  科创 50，沿用腾讯证券优先、东方财富与 Yahoo Finance fallback 的无状态读取
  contract；真实 2026-07-30 收盘查询返回 `10 succeeded / 0 failed`。
- 本轮回归通过：daily market pack 定向测试 `7 passed`，API / Skill 全量测试
  `325 passed, 4 subtests passed`；相关 Python 文件已通过 Black 格式化和
  `git diff --check`。
- 已完成本轮仓库基线审计：公共 HTTP 仍严格限定为
  `GET /health`、`POST /stock/analyze`、`POST /watch/poll`；内部 CLI 已覆盖行情仓、
  Futu/OpenD 只读查询、港股 IPO/暗盘、模拟盘、Alpha 研究、策略治理和 task-chain。
- 迁移前基线验证通过：API `261 passed`，独立 skill `59 tests OK`；迁移后的
  统一回归和格式门禁见下方完成记录。
- 已将独立 skill 的本地最新 HEAD（包含尚未推送的 daily market pack 路由提交）
  整合到 `.agents/skills/stock-analysis/`；不迁入独立 `AGENTS.md`、`PLANS/`、
  README、requirements、`.env` 或虚拟环境。
- skill executor 已支持从 `.agents/skills/stock-analysis/` 自动发现当前 API
  monorepo 根目录，同时保留 `STOCK_ANALYSIS_API_ROOT` 显式覆盖和旧 sibling 安装兼容。
- 根仓库 pytest 配置已纳入 skill tests，API 与 skill contract 可在同一回归命令验证。
- 迁移后统一回归通过：`324 passed, 4 subtests passed`；skill 定向 Black、py_compile、
  `git diff --check` 和迁移资产清单比对均通过。
- 原独立目录 `/Users/ryan/projects/stock-analysis-skill` 已移动到 macOS 废纸篓
  `stock-analysis-skill-standalone-20260729`，可恢复但不再作为活跃仓库维护。
- 已彻底移除当前主链路禁用的 Qlib / Alpha158 兼容层：删除 analyzer、初始化参数、
  报告字段、normalizer / formatter 分支和 `pyqlib` 依赖；同时删除未引用的
  `src/model/storage.py` ORM 占位。
- 已从 `pyproject.toml` 重新生成 `requirements.txt`，锁定包数量由 219 个降至
  73 个，并补齐此前仅存在于项目依赖声明中的 `futu-api` 锁定项。
- 全量质量门禁已收口：`324 passed, 4 subtests passed`，Black 检查覆盖整个仓库
  194 个 Python 文件且通过；全新 Python 3.12 虚拟环境安装后，34 项核心 HTTP /
  contract 测试通过。
- 已按用户确认完成 `main` 全历史身份修正：将改写前 143 个提交的 author /
  committer 邮箱统一为 `ryan.pro.1024@gmail.com`，保留原 tree、日期和标题；
  远端通过 `--force-with-lease` 替换为等价的新历史，commit hash 变化属于预期。
- 已新增 `docs/specs/daily-market-pack/`，固化需求、设计与实施任务。
- 已实现无状态 market-series provider、daily market pack service 与严格 JSON CLI；
  Stock Daily 已改为通过 Skill contract 单次调用，不要求 FastAPI 常驻且固定
  `persistence=none`。
- 已用真实 2026-07-29 evening collection 验证：SPX、IXIC、DJI 截至
  2026-07-28，SSE、CSI300 截至 2026-07-29；DGS10 按 FRED 最新已发布值截至
  2026-07-27。
- 回归验证通过：API 261 项、Skill 59 项、Stock Daily 23 项测试。
- 后续优先复用 `stock_analyze.py --mode base` 为已核验股票增加 Stock Lens
  （研究策略、技术面、业绩、催化剂、估值与证据），数据在日报生成时快照。
- 行业基准行情可作为下一批迁移对象；行业评分、Top 3、连续上榜等日报展示逻辑继续
  留在 Stock Daily。
- 盘口、逐笔、期权、账户、模拟盘与 Alpha 内部能力不进入公开归档日报，避免引入
  日内噪声、敏感状态和不可复现数据。
- 本轮将 `PLAN/ROADMAP.md` 从旧 Alpha / 回测路线图更新为 agentic strategy loop 路线图：P0 当前事实核查、P1 agent handoff queue、P2 Cli Claw scheduled-agent bridge、P3 KOL / news / sector / daily report semantic review、P4 strategy proposal human review / registry gate、P5 de-hardcode watchlist / thresholds、P6 observability / replay / eval。
- 本轮新增 `docs/specs/agentic-strategy-loop.md`，明确第一阶段只做可审计 handoff queue 和 CLI contract；不自动运行 agent、不自动下单、不自动 approve、不自动 activate。
- 本轮新增 `/hkipo` workflow 所需的二级热度采集内部 CLI：`scripts/hkipo_heat_scan.py`，用于接收 Futu IPO 池并输出孖展、公开认购、一手中签率、暗盘等多源 heat evidence；该入口只服务内部 agent / skill workflow，不新增公共 HTTP API。
- 本轮修复 `/hkipo` workflow 线上超时暴露的 heat scan 执行预算问题：单只 IPO 的公开来源采集改为有界并发，默认每来源 6 秒超时，单来源失败只写入 `source_errors` 并保留其他来源证据。
- 本轮修复 `/hkipo` workflow 报告中文名缺失问题：Futu/OpenD IPO 池仍保留原始英文 `name`，但对当前港股 IPO 池补充 `display_name`、`name_zh`、`name_zh_hant`、`name_en` 和 `name_source=hkipo_alias_map`，供 workflow 节点和热度采集优先使用中文展示名。
- 本轮继续修复 `/hkipo` 当前池中文名缺失问题：补齐 01779 天辰生物-B、02290 龙丰集团、01081 大金重工，以及 `/hkipo --all` 可能覆盖的 02553 首钢朗泽 alias，避免 Futu/OpenD 只返回英文简称时最终报告显示“中文名待核”。
- 本轮新增 `/hkipo` 官方数据源文件解析内部 CLI：`scripts/hkipo_official_docs.py`，从 IPO pool 定位 HKEX 招股章程、配发结果、定价公告、稳定价格公告等文件，标题搜索无静态结果时回退解析 HKEX “新上市资料” Main Board / GEM 表格，下载并解析正文，输出绿鞋/超额配股权、稳定价格操作人、基石投资者、保荐人、公开发售/回拨、发行后市值、所得款用途与核心业务 evidence。该入口只服务内部 workflow，不新增公共 HTTP API。
- 本轮修复 `/hkipo` 核心因子可用性：`hkipo_heat_scan.py` 改用 `requests` 获取公开网页、默认每来源 12 秒超时，并新增致富证券新股详情页解析，能从真实页面补齐同日 `subscription_multiple`、保荐人、主营业务、发行市值和 PE；无同日认购/孖展 evidence 时 `subscription_heat.score=0`、`score_status=not_scorable`，禁止后续报告输出虚假的热度分。
- 本轮收紧 `/hkipo` 官方文件结构解析：绿鞋只从高置信超额配股权语境提取，过滤 `1.0%` 经纪佣金、发行前股本比例、规则豁免和角色标签误报；拿不准时保留缺失，不把费用或免责声明误写成绿鞋/基石/稳价人。
- 本轮修复 `/hkipo` IPO 池发现阶段的 Futu/OpenD 静默挂起问题：`scripts/futu_market_data.py` 的 Futu 调用默认 30 秒内部超时，超时后输出结构化 failed JSON；Agent Fabric 可展示真实超时原因，不再只记录空 stderr 的 generic command failure。

## 最近完成项

- 已将 Stock Daily 使用的中国主要指数从上证、沪深 300 扩展为上证、深证、
  沪深 300、中证 500、创业板和科创 50；统一返回点位、涨跌幅、方向、交易日、
  来源与 provider attempts，不新增持久化或公共 HTTP 接口。
- 已修复 Futu/OpenD CLI 超时 contract：
  - `FUTU_OPEND_CALL_TIMEOUT_SECONDS` 控制单次 Futu/OpenD 查询 deadline，默认 30 秒，覆盖 SDK 查询与清理阶段；设为 `0` 可禁用内部 deadline。
  - OpenD/Futu API 无响应时，CLI 输出 `status=failed / source=futu_opend / error="Futu OpenD call timed out after ..."` 并可靠退出，避免外层 workflow 等到 120 秒进程超时。
  - `futu_market_data_cli` 增加 hanging gateway 回归测试，覆盖 timeout JSON 与 stdout CLI 强制退出路径。
  - package author metadata 已从旧邮箱更新为 `ryan.pro.1024@gmail.com`，tracked 文件中不再残留旧邮箱。
- 已保留并稳定运行：
  - `POST /stock/analyze`
  - `POST /watch/poll`
  - `scripts/stock_analyze.py`
- 已确认公共 HTTP API 不需要为本次 skill 对接新增路由
- 已新增内部：
  - `src/services/realtime_quote_polling_service.py`
  - `src/services/realtime_quote_polling_cli.py`
  - `scripts/poll_realtime_quotes.py`
- 已为新 CLI 补充首批 contract 测试，覆盖普通股票、ETF、invalid symbol、legacy realtime 降级与纯 JSON stdout
- `scripts/stock_analyze.py` 已在 CLI 层支持股票名 / 公司名解析；唯一匹配后传标准代码给分析服务，多候选返回 `identity_conflict`。
- 已明确模拟盘自动交易边界：轮询和下单由确定性 worker 执行，Agent 只产出结构化策略迭代建议。
- 已新增 `docs/specs/simulated-trading-automation.md`，约束一期不新增公共 HTTP API、只支持 Futu `SIMULATE`、不直接调用外部 `futuskill` 脚本。
- 已新增 `FutuMarketDataProvider`，通过 Futu OpenD snapshot 标准化输出 `MarketSnapshot`，且 SDK 延迟导入，不影响无 OpenD 环境下的模块 import。
- 已新增交易领域 contract 与 `TradingAutomationService.run_once`，覆盖行情读取、策略信号、最大订单金额风控、`SIMULATE` 订单请求和 idempotency key 去重。
- 已修复全量 pytest 暴露的两个日期漂移问题：日线覆盖晚于目标交易日的 current 判定、yfinance 分红 TTM 使用系统日期导致的不稳定归一化。
- 已新增内部 `scripts/futu_market_data.py`，覆盖 `/hkipo` 与 `/research` 已用到的 Futu/OpenD 只读能力：`global-state`、`ipo-list`、`kline`、`snapshot`。
- 已将 `futu-api>=10.4.6408` 纳入 API 仓库依赖，真实 CLI 调用不再依赖外部 skill 的 Python 环境。
- 已将 `src.services` package import 改为 lazy export，避免 `scripts/futu_market_data.py` 导入 Futu CLI 时初始化无关 SQLite 行情仓。
- 已新增 `SqliteTradingLedger`，持久化 trading run、risk decision、order request/result 和 `idempotency_key`。
- 已新增内部 `scripts/trading_run_once.py`，默认 dry-run broker，支持 `--snapshots-json` 离线行情注入与 SQLite ledger 复用。
- 已补充持久化 ledger 和 dry-run CLI contract 测试，覆盖跨 service 实例重复执行不重复提交订单。
- 已更新 `docs/specs/skill-cli-contract.md`，补齐 `trading_run_once.py` 的输入、输出、降级和幂等语义。
- 已补充真实调用链路验证：`trading_run_once.py` 新增 subprocess 级入口测试，覆盖真实脚本入口、stdout JSON、SQLite ledger 跨进程去重。
- 已修复 Futu/OpenD CLI 真实链路输出污染：SDK stdout 日志和 DeprecationWarning 不再污染 CLI 输出；Futu `NaN` / `Infinity` 原始值统一归一化为 `null`。
- 已用真实 OpenD 验证 `scripts/futu_market_data.py global-state --json` 与 `scripts/trading_run_once.py` 无 `--snapshots-json` 路径，stdout 可被严格 JSON parser 解析且 stderr 为空。
- 已为 `trading_run_once.py` 增加默认 SQLite 调度锁；并发触发时返回 `status=skipped / reason=lock_unavailable`，不会继续读取行情或提交 dry-run broker。
- 已新增 `scripts/trading_scheduler_tick.py`，作为 cron / launchd / Agent 高频调用入口；支持 active window、执行间隔、state key、`--force`，到点后复用 `trading_run_once.py`。
- 已同步 `stock-analysis-skill` 对 dry-run 单轮执行和 scheduler tick 的路由说明；skill 只指向 API CLI，不放开真实交易、交易解锁或订阅能力。
- 已新增 `scripts/trading_daily_summary.py`，只读 SQLite trading ledger 汇总当日 run、order、risk decision 和 snapshot 首末变化。
- 已新增 `scripts/trading_strategy_review.py`，基于 ledger summary 输出 `ledger_snapshot_replay` 指标和需人工批准的结构化 `strategy_proposal`，不自动应用策略。
- 已补充盘后真实脚本链路测试：`trading_run_once.py` 写 ledger 后，`trading_daily_summary.py` 与 `trading_strategy_review.py` 读取同一 ledger 并输出严格 JSON。
- 已将 `scripts/trading_daily_summary.py` 默认输出改为 summary-only：只保留关键信息，`orders` / `risk_decisions` / `runs` 明细必须显式 `--include-details` 才输出。
- 已新增 `FutuSimulateBroker` 与 `FutuOpenDTradeGateway`，`trading_run_once.py --broker futu-simulate` 可显式启用 Futu `SIMULATE` broker；默认仍是 dry-run，且 `futu-simulate` 禁止与 `--snapshots-json` 混用。
- `trading_scheduler_tick.py` 已支持透传 `--broker`，因此显式 opt-in 的 Futu `SIMULATE` 也能接入 cron / launchd / Agent 调度 tick。
- 已新增 `scripts/trading_strategy_backtest.py`，支持注入 K 线 JSON 或 Futu 历史 K 线，对固定 threshold 策略做离线回测；该入口不读写 ledger、不触发 broker。
- 已扩展 `scripts/futu_market_data.py` Futu/OpenD 只读查询能力，新增 `symbol-rules`、`order-book`、`ticker`、`rt-data`、`option-expirations`、`option-chain`、`account`、`positions`、`orders`、`deals`、`cash-flow` 子命令。
- 已补充 Futu 只读 CLI contract 与安全回归测试，覆盖新增命令 stdout JSON、Futu `SIMULATE` 账户类只读查询，以及 CLI 不暴露写入类子命令。
- 已新增 `PLAN/ROADMAP.md`，基于 vectorbt、Alphalens 方法论、NautilusTrader、LEAN、Backtrader、OpenBB 和 vn.py 等成熟开源项目调研，沉淀自动盯盘与 Alpha 自我迭代的阶段路线；Qlib 仅保留框架组织思路参考，不作为因子库或集成目标。
- 已完成 `PLAN/ROADMAP.md` P0：新增 `docs/specs/alpha-research-loop.md`、`src/model/alpha.py`、`src/model/strategy.py` 与共享 `src/model/serialization.py`，锁定 Alpha 候选、因子评估、策略 proposal、策略版本治理和 JSON 安全序列化 contract。
- 已完成 P1 Alpha 扫描 MVP：
  - 新增 `src/services/alpha_universe_service.py`、`src/services/alpha_feature_service.py`、`src/services/alpha_scan_service.py`、`src/services/alpha_scan_cli.py`
  - 新增内部入口 `scripts/alpha_scan.py`
  - 支持 `--market cn/us`、`--universe all/stock/etf/watchlist`、`--symbols`、`--top`、`--as-of`
  - 从本地 SQLite 日线仓提取首批趋势 / 动量 / 波动 / 成交额 / 估值因子，输出严格 JSON `AlphaCandidate`
  - 数据不足返回 `data_quality=partial` 与 `data_gaps`，不伪造 score
- 已完成 P2 因子评估 MVP：
  - 新增 `src/services/alpha_evaluation_service.py`、`src/services/alpha_evaluate_cli.py`
  - 新增内部入口 `scripts/alpha_evaluate.py`
  - 支持 `--factor`、`--start`、`--end`、`--forward-windows`、`--quantiles`、`--cost-bps`
  - 从本地 SQLite 日线仓计算 forward returns、IC / RankIC、分组收益、成本调整 spread、换手和 train / validation / out_of_sample 样本切分
  - 数据不足返回 `status=partial` 与 `data_gaps`，不伪造指标
- 已完成 P4 策略 registry MVP：
  - 新增 `src/repositories/strategy_registry_repository.py`、`src/services/strategy_registry_service.py`、`src/services/strategy_registry_cli.py`
  - 新增内部入口 `scripts/strategy_registry.py`
  - 支持 `propose`、`approve`、`activate`、`current`、`list`
  - `propose` 只保存 candidate，不 active；`activate` 必须已有 approval record
  - 激活时保证单 active，旧 active 自动 retired；所有状态变化写入 append-only `strategy_version_events`
- 已完成 P6 Alpha 日报 MVP：
  - 新增 `src/services/alpha_daily_report_service.py`、`src/services/alpha_daily_report_cli.py`
  - 新增内部入口 `scripts/alpha_daily_report.py`
  - 默认 summary-only 串联 `alpha_scan.py` 与 `alpha_evaluate.py` 的核心结果
  - 有候选和评估样本时生成 `StrategyProposal`，固定 `approval_required=true`、`effective_status=candidate_only`、`proposal_not_applied=true`
  - 明细必须显式 `--include-details`
- 已完成 P5 自动盯盘 worker MVP：
  - 新增 `src/services/watch_worker_service.py`、`src/services/watch_worker_cli.py`
  - 新增内部入口 `scripts/watch_worker_tick.py`
  - 新增 `ops/com.ryan.stock-analysis-watch.plist` 调度示例
  - 支持 active window、interval、state key、active strategy 读取和 summary-only watch alerts
  - 当前 MVP 默认 `simulated_execution.status=disabled`，不调用 broker、不写订单
- 已完成独立 evaluator / judge gate MVP：
  - 新增 `src/services/strategy_judge_service.py`、`src/services/strategy_judge_cli.py`
  - 新增内部入口 `scripts/strategy_judge.py`
  - 新增 `StrategyJudgeVerdict` contract
  - `strategy_registry.py record-verdict` 可 append 记录评委结论
  - evaluator 与 researcher 相同会 blocked；verdict passed 只代表 `human_review_ready`，不会自动 approve / activate
- 已完成离线 agent teams research loop MVP：
  - 新增 `src/services/alpha_research_loop_service.py`、`src/services/alpha_research_loop_cli.py`
  - 新增内部入口 `scripts/alpha_research_loop.py`
  - 串联 `alpha_daily_report.py` 与 `strategy_judge.py`，按 factor 多轮尝试
  - researcher / backtester / evaluator 三类 role id 必须互不相同
  - 通过时返回 `human_review_ready` 和候选 proposal；全阻断时返回 `needs_iteration` 与下一步研究动作
  - 默认不写 registry、不 approve、不 activate、不触发 broker；显式 `--record-to-registry` 时只追加 research run 与 judge verdict
- 已补齐 MVP 历史闭环和治理状态机：
  - 新增 `strategy_registry.py research-history`，汇总 research loop run、阻断原因和 factor drift
  - registry 新增 append-only `alpha_research_loop_runs`
  - `approve` 现在要求目标仍是 `candidate` 且已有同 strategy version 的 passed judge verdict
  - `activate` 现在只允许 `approved -> active`，拒绝重复激活 active 或重新激活 retired
  - research loop summary-only verdict 保留 `evaluation_id`，避免评估证据丢失
- 已补齐 MarketSpec 与策略评估机制第一阶段：
  - 新增 `src/model/market.py`，统一 CN / HK / US 的币种、时区、常规交易时段、默认 lot / tick 和估算 round-trip 成本
  - `alpha_evaluate.py` / `alpha_daily_report.py` / `alpha_research_loop.py` 未显式传 `--cost-bps` 时使用 MarketSpec 默认成本，显式传参时保留 fixed bps override
  - `strategy_judge.py` 支持可选 `--champion-json` 和 challenger 增量门槛
  - `alpha_research_loop.py` 持有 registry 且存在 active strategy 时，会自动读取 active strategy 对应的 passed judge verdict 作为 champion
  - 新增测试覆盖 MarketSpec contract、默认成本模型、judge champion/challenger 阻断和 active champion research loop
- 已新增 Alpha 组合回测 MVP：
  - 新增 `src/services/alpha_backtest_service.py`、`src/services/alpha_backtest_cli.py`
  - 新增内部入口 `scripts/alpha_backtest.py`
  - 只读本地 SQLite 日线仓，按 factor 做 long-only top-N equal-weight 回测
  - 输出 `total_return`、`annualized_return`、`max_drawdown`、`sharpe`、`turnover`、`win_rate` 和 `orders_total`
  - 默认 summary-only，逐期明细必须显式 `--include-details`
  - `alpha_daily_report.py` 已把 `alpha_backtest_summary` 写入 proposal evidence
  - `strategy_judge.py` 已把回测证据纳入固定 gate，缺失或不达标会 blocked
- 已修复 Alpha 自迭代日常运行窗口：
  - `alpha_evaluate.py` 根据最大 forward window 自动计算 `summary.effective_end`
  - `evaluation_id` / `evaluation.as_of` 使用真实成熟样本截止日，不再使用未成熟请求 end
  - `alpha_backtest.py` 根据 holding period 自动输出 `summary.effective_end`
  - 最新交易日作为 `--end` 时不再因为尾部 forward return 未生成而误触发 `data_gaps_present`
- 已新增港股暗盘 watch MVP：
  - 新增 `src/services/grey_market_watch_service.py`、`src/services/grey_market_watch_cli.py`
  - 新增内部入口 `scripts/grey_market_watch.py`
  - 支持 `--code`、`--issue-price`、`--providers`、`--active-window`、`--interval-seconds`、`--state-key`
  - 默认暗盘窗口为北京时间 `16:15-18:30`，默认 provider 为 `futu,tiger,fosun`
  - Futu provider 只读使用 OpenD snapshot / order book；Tiger / Fosun 尚未接入正式授权 API 时返回 `unsupported`
- 已明确 `grey_market_watch.py` 的两类消费方式：
  - `--once`：单次查询，仍校验暗盘时间窗，但不读取或写入 scheduler tick 状态。
  - 默认 tick：供 cron / launchd / Agent 轮询使用，按 `--interval-seconds` 做节流并写本地 scheduler tick 状态。
- 已新增 `futu_market_data.py symbol-rules`：
  - 从 Futu snapshot 输出逐标的 `lot_size`、`price_tick`、来源标记和 `MarketSpec` 默认规则。
  - 已用真实 OpenD 验证 `HK.00700` 返回 `lot_size=100`、`price_tick=0.2`，stdout 为严格 JSON。
- 已修复 `poll_realtime_quotes.py` 在盯盘脚本中的市场时段超时问题：
  - 新增 `--fast-realtime` 低延迟模式，跳过每个标的串行 `stock_basic / etf_basic / quotation` 慢查询。
  - fast 模式直接使用旧版实时行情并保留现有 JSON contract，适合 Feishu 盯盘快照这类只需要价格、涨跌幅和名称的热路径。
  - 已用真实行情验证 14 个盯盘标的返回 `14/14`，不再触发外层 60s 调度超时。
- 已新增 task-chain worker MVP：
  - 新增 `src/repositories/task_chain_repository.py`，独立 SQLite task store，避免污染 trading ledger。
  - 新增 `src/services/task_chain_service.py`、`src/services/task_chain_cli.py` 和 `scripts/task_chain.py`。
  - 新增 `ops/com.ryan.stock-analysis-task-chain.plist`，作为 launchd 轻量 tick 示例配置。
  - 支持 `bootstrap` 创建第一颗任务，`tick` 每次只执行一个 due task。
  - 支持 per-task lease、防重入、lease 过期恢复、append-only run log、小时总结和日终纠偏 review 结构。
  - 当前只做元调度和结构化报告；真实 subagents review 后续由 Cli Claw / Agent 层接入。
  - 本地已安装并启动 `com.ryan.stock-analysis-task-chain` LaunchAgent；RunAtLoad / StartInterval 路径已验证，`launchd-task-chain` 自动把 `alpha_mine` 推进到 `judge_review`。
  - 已初始化 `.cache/task_chain.sqlite` 的模拟盘自迭代链路，当前只读 / paper-only。
- 已修正 task-chain 执行节奏：
  - 盘中 `hourly_report` 继续按 1h 排下一轮观察；盘后不再等待 1h。
  - 盘后时段 `hourly_report` 会在 1 分钟后进入 `post_market_research`，随后按分钟级连续执行 `sector_review`、`strategy_analysis`、`daily_report`。
  - `strategy_analysis` 已接入 `AlphaResearchLoopService`，串联 alpha daily report 与 judge gate；只输出候选/阻断结论，不写 registry、不 approve、不 activate、不触发 broker。
  - `daily_report` 会汇总本轮盘后市场/KOL热点、板块复盘和策略分析状态，避免日终报告仍是空壳。
- 已补齐盘后新闻 / KOL 独立扫描节奏：
  - `post_market_research` 并发排出 `news_scan`、`kol_scan` 和主线 `sector_review`，不再把新闻 / KOL 当作空泛报告字段。
  - `news_scan` 默认每 15 分钟自续，优先使用本机 `tvly` 搜索引擎 CLI；也支持通过 `TASK_CHAIN_NEWS_SEARCH_COMMAND` 替换为其他搜索命令。
  - `kol_scan` 默认每 30 分钟自续，复用现有 `stock-kol-intel` skill 的 `/kol --days=...` 预检与 assistant prompt；若 skill 返回的是 `assistant_prompt`，task-chain 标记为 `agent_required`，不把提示词误当最终情报报告。
  - 高频扫描任务 priority 低于主线日报 drain，避免新闻 / KOL 轮询抢占 `sector_review -> strategy_analysis -> daily_report`。
- 已补齐盘后策略自迭代触发点：
  - 新增 `strategy_iteration` task，KOL 扫描完成后如果当前没有 `sector_review / strategy_analysis / daily_report` 主线任务待执行，会在 1 分钟后触发一轮策略迭代。
  - `strategy_iteration` 消费当天最新 `news_scan`、`kol_scan`、`sector_review` 和上一轮 `strategy_analysis` 摘要，再运行只读 Alpha research loop。
  - 该任务不生成新的 `daily_report`，不写 registry、不 approve、不 activate、不触发 broker，避免把 30 分钟循环误扩成实盘自动交易。
- 已启动第一轮真实港股 alpha research loop：
  - run id：`research-loop-20260515T0424189834140000`
  - 范围：`HK.00700,HK.09988,HK.03690,HK.00005`
  - 因子：`momentum_5d,momentum_20d,volatility_5d,volume_change_5d`
  - 结果：`needs_iteration`，4 个候选因子全部被 judge gate 阻断，未产生可人工审核策略。
  - 已落入 `.cache/strategy_registry.sqlite`，用于后续 drift / 对比复盘。
- 已修正 KOL 预检误触发策略迭代的问题：
  - `kol_scan status=agent_required` 不再排出 `strategy_iteration`，避免把 assistant prompt 当作策略输入。
  - 只有 `kol_scan status=collected` 且已有正文内容时，才会在主线 drain 完成后触发后续策略迭代。
- 已补齐 agentic strategy loop 文档规划：
  - `PLAN/ROADMAP.md` 现在聚焦从确定性 task-chain 升级到 agent handoff / review / 回写 / human registry gate 的闭环。
  - 新增 `docs/specs/agentic-strategy-loop.md`，定义 `AgentHandoffItem`、`AgentHandoffEvent`、`AgentHandoffOutput`、role policy、CLI contract、validation rules 和第一阶段验收。
  - 明确 `agent_required` 不是 agent 执行结果，不能当作 KOL 正文、策略输入或 approval evidence。
- 已完成 agent handoff queue P1a MVP：
  - 新增 `task_chain_agent_handoffs` 持久化表与 repository 方法。
  - `kol_scan` 收到 `assistant_prompt` 时创建 pending handoff，并返回 `handoff_id`、`prompt_chars`、`prompt_preview`；完整 prompt 只保存在 handoff 表，不把 prompt preview 当正文。
  - `scripts/task_chain.py handoff list|claim|complete|fail` 输出严格 JSON，供后续 Cli Claw bridge 消费。
- 已完成 agent handoff queue P1b 最小 contract：
  - `task_chain_agent_handoffs` 补齐 role、input payload、`input_hash`、`idempotency_key`、allowed / forbidden actions 和 `lease_expires_at`。
  - 新增 `task_chain_agent_handoff_events` 和 `task_chain_agent_handoff_outputs`，记录 enqueued / claimed / reclaimed / completed / failed 审计事件和结构化 agent output。
  - `scripts/task_chain.py handoff enqueue` 支持幂等；`claim-next` 支持 role filter、owner 和 lease TTL；新 handoff 的 `complete/fail` 必须带 owner；`complete` 校验 owner、lease、input hash、role、schema、forbidden actions 和 allowed actions；`fail` 支持 error type / message / retryable；`replay` 可回放输入、events 和 outputs。
  - 当前仍不自动运行 agent、不写 registry、不 approve、不 activate；P2 才接 Cli Claw scheduled-agent bridge，P3 才把 completed output 转为 validated semantic evidence。
- 已新增 `scripts/hkipo_heat_scan.py`、`src/services/hkipo_heat_scan_cli.py` 与 `src/services/hkipo_heat_scan_service.py`：
  - 接收 `--date`、`--ipos-json`、`--include-closed` 和 `--json`。
  - 输出严格 JSON `status/source/report_date/summary/data/errors`。
  - IPO 名称优先使用 `display_name` / `name_zh` 生成热度检索 query plan，同时保留 `name_en` 作为英文别名，避免 Futu 英文简称污染最终报告主标题。
  - 每条 heat evidence 要求 `source/source_family/field/value/unit/url/confidence/published_at 或 updated_at/staleness_status`；缺失归因时自动降级为“热度未达当日核验门槛”。
  - 本轮扩展同一只读 scanner 输出 `structure_evidence` 与 `valuation_evidence`：绿鞋/超额配股权、稳定价格操作人、基石投资者与占比、保荐人、回拨/公开发售比例、主营业务、核心能力、行业、同类股票 PE/PS/PB、发行市值和合理估值区间。缺少来源时间、URL 或 confidence 的字段不得进入核心判断，只能降级。
  - 每只 IPO 的多来源扫描为有界并发，默认 `HKIPO_HEAT_SCAN_MAX_WORKERS=10`、`HKIPO_HEAT_SCAN_FETCH_TIMEOUT_SECONDS=12`；单个来源超时或结构变化只降级该来源。
  - 真实致富证券新股详情页已覆盖当前池的认购倍数、保荐、主营业务、发行市值和 PE；仅有单一券商来源时报告必须标注证据质量和来源，不能等同多源热度共识。
  - 新增 TradeSmart IPO Tracker 公开孖展脉搏解析：从其页面内嵌的 AiPO margin records 读取 `margin_multiple`、`margin_amount_hkd_yi`、`observed_at` 和上游详情 URL，作为 `multi_broker_aggregate` 证据进入热度核验。该源不是 HKEX 官方数据，且 AiPO 页面提示服务将关闭，因此后续仍需继续观察稳定性并补更多券商/财经站 fallback。
  - CI 通过 fake service / fixture contract 测试，不依赖真实网页。

## 当前状态

- 公共对外协议仍然只有 HTTP REST API
- skill / agent 可消费的内部 CLI 当前为：
  - `scripts/stock_analyze.py`
  - `scripts/poll_realtime_quotes.py`
  - `scripts/futu_market_data.py`
  - `scripts/hkipo_heat_scan.py`
  - `scripts/grey_market_watch.py`
  - `scripts/task_chain.py`
  - `scripts/trading_run_once.py`
  - `scripts/trading_scheduler_tick.py`
  - `scripts/trading_daily_summary.py`
  - `scripts/trading_strategy_review.py`
  - `scripts/trading_strategy_backtest.py`
  - `scripts/alpha_scan.py`
  - `scripts/alpha_evaluate.py`
  - `scripts/alpha_backtest.py`
  - `scripts/alpha_universe_seed_status.py`
  - `scripts/strategy_registry.py`
  - `scripts/alpha_daily_report.py`
  - `scripts/watch_worker_tick.py`
  - `scripts/strategy_judge.py`
  - `scripts/alpha_research_loop.py`
- `scripts/stock_analyze.py` 当前支持代码直传与中文股票名解析，股票名解析只属于内部 CLI contract，不新增公共 HTTP API。
- `scripts/poll_realtime_quotes.py` 当前 contract 固定为轻量 quote payload：
  - `status / computed_at / source / request / summary / items`
- `scripts/poll_realtime_quotes.py` 当前实现固定为 Tushare-only：
  - 默认完整模式：身份信息走 `stock_basic / etf_basic`，实时行情走 `quotation`，失败后降级旧版 `get_realtime_quotes`
  - `--fast-realtime` 低延迟模式：跳过 Pro 元数据与 `quotation`，直接使用旧版 `get_realtime_quotes`，用于定时盯盘快照等超时敏感链路
- 模拟盘自动交易一期已完成最小执行闭环：
  - 已新增 `src/data_provider/sources/futu.py`
  - 已新增 `src/model/trading.py`
  - 已新增 `src/services/trading_automation_service.py`
  - 已新增 `src/repositories/trading_ledger_repository.py`
  - 已新增 `src/services/trading_run_once_cli.py`
  - 已新增 `src/services/futu_simulate_broker.py`
  - 已新增 `src/services/trading_daily_summary_cli.py`
  - 已新增 `src/services/trading_strategy_review_cli.py`
  - 已新增 `src/services/trading_strategy_backtest_cli.py`
- Futu/OpenD hkipo / research 迁移在 API 侧已完成内部 CLI 与 contract 测试：
  - 已新增 `src/services/futu_market_data_cli.py`
  - 已新增 `scripts/futu_market_data.py`
  - 已覆盖 `global-state` / `ipo-list` / `kline` / `snapshot` / `symbol-rules` / `order-book` / `ticker` / `rt-data` / `option-expirations` / `option-chain` / `account` / `positions` / `orders` / `deals` / `cash-flow` JSON contract
- Futu/OpenD 内部 CLI 当前对每次 Futu API 调用和 SDK 清理阶段有内部 deadline：默认 30 秒，OpenD 无响应时输出 failed JSON 并退出；这属于可诊断降级，不伪造 IPO、行情或账户数据。
- Futu CLI import 现在不依赖行情仓可写性；只执行实际 Futu 子命令时才连接 OpenD。
- Futu CLI 只读账户类查询固定使用 Futu `SIMULATE` 环境；CLI 不暴露下单、改单、撤单、交易解锁或订阅子命令。
- `scripts/grey_market_watch.py` 当前作为暗盘 / OTC 查询内部入口，只读拉取 Futu OpenD snapshot / order book；`--once` 用于单次查询且不落 scheduler tick 状态，默认 tick 模式用于定时轮询并做节流；未接入正式 API 的券商 provider 明确返回 `unsupported`，不会用网页抓取或旧数据补编报价。
- `scripts/task_chain.py` 当前作为 Alpha / 模拟盘自迭代元调度入口，负责 due task、lease、run log、summary 和 next task；盘中按小时节奏观察，盘后按分钟级 drain `post_market_research -> news_scan / kol_scan / sector_review -> strategy_analysis -> daily_report`，并在后续 KOL 扫描后追加 `strategy_iteration`；不触发真实下单、不 approve、不 activate。
- `strategy_iteration` 当前只接受可行动 KOL 情报作为触发输入；`agent_required` / degraded / skipped KOL 结果会暂停策略迭代，避免在没有真实策略输入时重复扫描和复跑。
- 当前 agentic strategy loop 第一阶段已落地 P1b handoff queue contract：`kol_scan status=agent_required` 会创建带 role / hash / policy 的 pending handoff，外部 Cli Claw / scheduled agent 后续应通过 `handoff claim-next -> complete/fail -> replay` 审计消费；仍不自动调用 agent、不自动写 registry、不自动 approve / activate。下一步是 P2 bridge：幂等创建 Cli Claw once agent task，并让 agent 用 owner/lease/hash contract 回写结果。
- `ops/com.ryan.stock-analysis-task-chain.plist` 当前只作为高频轻量 tick 的 launchd 配置；真实执行节奏由 task-chain 的 task `due_at` 决定。
- 当前 task-chain 本地状态：LaunchAgent 已启动；`strategy_analysis` 已把真实 `AlphaResearchLoopService` 挂入 task-chain executor，但仍是只读 / paper-only，候选策略不会自动写 registry 或生效。
- `scripts/trading_daily_summary.py` 当前仅做只读盘后汇总，不进入实时交易链路；默认 summary-only，明细输出需显式 opt-in。
- Alpha 研究闭环 P0 contract 已完成：
  - `AlphaCandidate`：候选信号、因子值、分数、排名、原因和数据质量。
  - `AlphaEvaluation`：必须包含 train / validation / out_of_sample 样本切分，并承载 IC / RankIC / 分组收益 / 换手等指标。
  - `StrategyProposal`：默认 `approval_required=true` 且 `effective_status=candidate_only`，Agent 不能直接改运行时策略。
  - `StrategyVersion`：只允许 draft / candidate / approved / active / retired / rejected，approved / active 必须记录批准人。
- Alpha 扫描 P1 MVP 已完成：
  - `alpha_scan.py` 只读本地行情仓，当前不拉外部实时行情、不写 ledger、不触发 broker
  - 空股票池返回 `status=empty`
  - 数据不足返回 `status=partial` 并保留候选缺口说明
  - `score/rank/reasons` 仅基于确定性本地因子计算
  - 非显式股票池会先按本地日线覆盖摘要过滤，避免 HK / US 目录里无日线的标的被全量扫入；显式 `--symbols` 不过滤，缺日线时返回 `missing_daily_history`
- Alpha 因子评估 P2 MVP 已完成：
  - `alpha_evaluate.py` 只读本地行情仓，当前不拉外部实时行情、不写 ledger、不触发 broker
  - 空股票池返回 `status=empty`
  - 数据不足返回 `status=partial` 并保留评估缺口说明
  - `metrics` 固定包含 `rank_ic_mean`、`rank_ic_tstat`、`quantile_spread`、`turnover`
  - `sample_split` 固定包含 `train`、`validation`、`out_of_sample`
  - 未显式传 `--cost-bps` 时使用 MarketSpec 默认 round-trip 成本；显式传参时保持 fixed bps override
  - 请求 `end` 晚于成熟样本日时自动向前截断，`summary.effective_end` / `evaluation.as_of` 表示真实评估截止日
- Alpha 组合回测 P3 native MVP 已完成：
  - `alpha_backtest.py` 只读本地行情仓，当前不拉外部实时行情、不写 registry、不写 ledger、不触发 broker
  - 当前组合模型为 long-only top-N equal-weight，按 `holding_period` 使用 forward return 估算再平衡收益
  - 未显式传 `--cost-bps` 时使用 MarketSpec 默认 round-trip 成本，显式传参时保持 fixed bps override
  - 默认只输出 summary；逐期持仓、收益和换手需要显式 `--include-details`
  - 请求 `end` 晚于持有期成熟日时自动向前截断，`summary.effective_end` 表示真实回测截止日
  - 当前 Alpha 自迭代主链路不使用 Qlib / Alpha158 / 外部因子库
- 策略 registry P4 MVP 已完成：
  - `strategy_registry.py` 写独立 SQLite registry，不写 trading ledger、不触发 broker
  - `strategy_versions` 保存当前策略版本状态；`strategy_version_events` 保存 append-only 状态事件
  - `strategy_approvals` 保存人工审批记录；`strategy_activation_history` 保存激活历史
  - 未审批策略不能 active；同一时间只能有一个 active strategy
- Alpha 日报 P6 MVP 已完成：
  - `alpha_daily_report.py` 默认只输出 summary-only 盘后报告
  - 报告串联候选扫描、因子评估和候选 proposal 生成
  - 报告不写 registry、不 approve、不 activate、不触发 broker
  - 空股票池或无评估样本时不生成 proposal
- 自动盯盘 worker P5 MVP 已完成：
  - `watch_worker_tick.py` 读取已审批 active strategy，按窗口和间隔运行
  - outside window / not due 返回 `skipped`
  - report/provider 异常返回 `degraded`
  - 当前只生成 alpha watch summary 和候选 alerts，不触发模拟交易
- 独立 judge gate MVP 已完成：
  - `strategy_judge.py` 根据固定评估门槛输出 `passed` / `blocked`
  - `evaluator_id == researcher_id` 会阻断，避免同一 Agent 自评
  - 提供 champion verdict 时，challenger 必须满足配置的 RankIC / quantile spread 增量，否则 blocked
  - `strategy_registry.py record-verdict` 只追加 verdict，不创建 approval，不 activate
- 离线 agent teams research loop MVP 已完成：
  - `alpha_research_loop.py` 默认 summary-only 串联候选生成、因子评估和 judge gate
  - researcher / backtester / evaluator 三类 role id 必须独立
  - `status=human_review_ready` 只代表可交给人审；`status=needs_iteration` 表示继续研究，不写入生效策略
  - 显式 `--record-to-registry` 会记录 research loop run 和 verdict；`strategy_registry.py research-history` 可查询历史 run、阻断原因和 factor drift
  - 人工审批必须已有 passed judge verdict；策略激活必须保持 `candidate -> approved -> active` 状态机
  - 持有 registry 且存在 active strategy 时，会把 active strategy 对应 passed judge verdict 作为 champion 传给 evaluator；CLI 传 `--registry-db` 即可只读使用 champion，不要求写 registry
- 已完成港股 / 美股 Futu EOD warehouse 第一阶段：
  - `sync-market-data --market hk/us --scope symbol --symbol ...` 可通过 Futu daily kline 写入单标的本地仓
  - `sync-market-data --market hk/us --scope symbol --symbols ...` 支持显式多标的批量补库，便于扩充本地 Alpha universe 覆盖
  - `sync-market-data --market hk/us --scope symbol --universe-seed hk_core/us_core` 支持从 tracked seed 读取显式 symbols 后批量补库
  - `alpha_universe_seed_status.py --universe-seed ...` 可只读输出 seed 覆盖缺口，区分 missing / incomplete / stale
  - 新增 `hk_symbols` / `hk_daily`，HK symbol 保留 `HK.00700` 这类 Futu 原生前缀
  - `alpha_scan.py`、`alpha_evaluate.py`、`alpha_daily_report.py`、`alpha_research_loop.py` 和 `watch_worker_tick.py` 已接受 `--market hk`
  - HK / US 非显式 `universe all` 当前以本地 `daily_start_date` / `daily_end_date` 覆盖摘要为准，只扫描已补齐日线的子集
  - 显式 US/HK symbol resolve 不再触发 Tushare 目录刷新；US/HK 日线优先使用 Futu OpenD
  - 已用真实 OpenD 验证 HK.00700 / HK.09988 / HK.03690 与 US.AAPL / US.NVDA / US.MSFT 入库，并跑通 HK/US alpha scan 与 research loop
- `MarketSpec` 当前已提供评估 / 回测最小规则：
  - CN：CNY / Asia-Shanghai / SSE-SZSE session / 100 股 lot / 0.01 tick / 估算成本
  - HK：HKD / Asia-Hong_Kong / HKEX session / 默认 100 股 lot / 0.01 tick / 估算成本；`futu_market_data.py symbol-rules` 已可暴露逐标的 lot size / tick，后续接入回测和模拟盘执行规则
  - US：USD / America-New_York / NYSE-NASDAQ regular session / 1 股 lot / 0.01 tick / 估算成本

## 下一步计划

- 下一步把 `symbol-rules` 的逐标的 HK lot size / tick 接入回测和模拟盘执行规则，并继续补交易日历、公司行动 / 分红复权和更真实组合级回测
- 继续迁移剩余 Futu 只读 provider 能力：窝轮 / 牛熊证、资金流、资金分布、经纪队列、板块与成分股、条件选股、期货资料等尚未覆盖查询
- 后续若要增强 self-iteration，需要补更真实的组合级回测、参数搜索、调度状态面和失败归因策略生成；最终给人审核的是 evaluator 通过后的候选，而不是每一轮研究草稿
- 后续如需更真实的回测，再补交易成本、滑点、成交量约束和分钟线 / tick 级执行模型
- 按 `PLAN/ROADMAP.md` 继续推进 P3 快速回测引擎升级；native MVP 已落地，后续补参数搜索、滑点 / 成交约束和模拟盘 ledger 对照；保持默认只读或 dry-run，不允许真实交易
- task-chain 下一步需要让 `sector_review` 消费 `news_scan` / `kol_scan` 的可信条目，输出可跟踪股票方向及典型标的/ETF。
- `judge_review` / `daily_report` 后续接入 Cli Claw subagents 的独立 review 汇总。
- 小时汇报下一步需要改成用户报告形态：本小时操作、持仓现状、板块观点和下一步计划。
- 将 blocked run 的 `next_research_actions` 反向生成下一颗探索任务，优先扩 universe / 因子方向，而不是重复同一批因子。
- 接入 Cli Claw / Agent 层执行 `stock-kol-intel` 返回的 assistant prompt，把 `agent_required` 转成可落库的 KOL 情报报告；否则策略迭代应继续暂停。
- 部署后继续观察 `/hkipo` workflow：若 OpenD 不可用，预期表现是快速返回可解释的 `futu_opend` timeout，而不是静默挂起或空 stderr；如需更高可用性，再补 IPO 池的非 Futu fallback 数据源。

## 已知风险与阻塞

- `docs/specs/` 与 `PLAN/ROADMAP.md` 仍保留较多已完成阶段内容，和“只保留未完成
  specs、`docs/plan.md` 为唯一状态入口”的治理目标存在历史债务，需要专项清理而不是
  继续叠加阶段文档。
- 标准化 fundamental context 的 `capital_flow`、`dragon_tiger`、`boards` 当前固定
  `not_supported`；如果这些事实要进入公共分析，需要先补 provider、contract 和来源追踪。
- Tushare `quotation` 可能受源端权限或可用性影响，因此 legacy realtime 降级语义必须保持真实，不得伪装成完整 realtime
- `TushareDataSource.get_pro()` 当前仍可能打印初始化信息；CLI 层必须继续保证 stdout 纯 JSON
- `stock-analysis-skill` 将不再保留本地 wrapper，文档必须明确调用入口在 API 仓库，避免使用方继续假设 skill 根目录存在同名脚本
- 股票名解析依赖 `cn_symbols/us_symbols` 本地目录和必要时的目录刷新；多候选时必须由调用方提示用户澄清，不得猜测。
- Futu/OpenD 依赖本机 OpenD 进程、端口和权限；单元测试必须使用 fake gateway / broker，不能依赖真实网络或真实账户。
- Futu/OpenD timeout 只能把无响应转换成可解释失败，不能保证外部 OpenD 服务可用；`/hkipo` 上层 workflow 必须把该错误当作数据源不可用处理，不能编造 IPO 池。
- 自动交易一期仅允许 `SIMULATE`，不实现真实交易、交易解锁、订阅推送或 OpenD 配置写入。
- 策略迭代必须先落结构化 proposal 和回测门槛，不能让 Agent 在轮询链路里直接决定下单。
- KOL 预检不是 KOL 情报本身；`agent_required` 期间继续触发策略迭代只会重复消费占位输入，必须先由 Agent 生成最终 KOL 报告。
- SQLite ledger 已能跨进程复用 `idempotency_key` 去重，`trading_run_once.py` 默认调度锁已覆盖单机并发 worker；后续若多机部署，需要替换为共享锁或集中式调度。
- P1 `alpha_scan.py` 的 score 只是首批确定性因子排序；P2 `alpha_evaluate.py` 也只是历史样本统计，不代表策略已可生效。P6 `alpha_daily_report.py` 只生成候选 proposal，不写 registry、不生效策略；P5 worker 当前只读 active strategy 和生成 watch summary。`alpha_research_loop.py` 只做离线编排，不等于真实多 Agent 运行时。Judge verdict passed 只代表可进入人工审核，不等于 approval；策略进入 active 前仍必须经过 P4 人工审批记录。
- MarketSpec 当前成本仍是估算默认值，不等于券商真实费率、完整滑点模型或交易所完整规则；生产回测前需要补逐标的 HK lot size、tick ladder、费用明细、交易日历和 corporate action。
- Alpha 组合回测当前仍是低频日线、等权 top-N、简单换手成本模型；尚未覆盖滑点、成交量容量、停牌 / 涨跌停、复权口径和模拟盘实盘差异，不能单独作为策略有效结论。
