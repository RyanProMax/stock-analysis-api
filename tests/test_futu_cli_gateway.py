from __future__ import annotations

import json
import os
from pathlib import Path
import pytest

from src.data_provider.sources.futu import (
    FutuCliGateway,
    FutuCliTradeGateway,
    FutuMarketDataProvider,
    FutuProviderError,
    _resolve_futu_cli_home,
    _resolve_futu_token_file,
)
from src.model.trading import OrderRequest, OrderSide


class ScriptedCliRunner:
    def __init__(self, responses: list[tuple[int, str, str]]) -> None:
        self._responses = list(responses)
        self.calls: list[list[str]] = []

    def __call__(self, cmd: list[str], *, timeout: float | None = None) -> tuple[int, str, str]:
        _ = timeout
        self.calls.append(list(cmd))
        if not self._responses:
            raise AssertionError(f"Unexpected CLI invocation: {cmd}")
        return self._responses.pop(0)


def _gateway_with_runner(runner: ScriptedCliRunner, **kwargs) -> FutuCliGateway:
    return FutuCliGateway(bin_path="/bin/sh", runner=runner, **kwargs)


def _trade_gateway_with_runner(
    runner: ScriptedCliRunner, *, market: str = "HK", **kwargs
) -> FutuCliTradeGateway:
    return FutuCliTradeGateway(market=market, bin_path="/bin/sh", runner=runner, **kwargs)


def test_global_state_handles_logged_in_and_unauthenticated_json() -> None:
    runner = ScriptedCliRunner(
        [
            (
                0,
                json.dumps(
                    {
                        "permissions": {"quote": True, "trade": True},
                        "token": {"status": "logged in"},
                    }
                ),
                "",
            ),
            (
                0,
                json.dumps(
                    {
                        "permissions": {"quote": False, "trade": True},
                        "token": {"status": "logged in"},
                    }
                ),
                "",
            ),
            (
                1,
                json.dumps(
                    {
                        "permissions": {"quote": False, "trade": False},
                        "token": {"status": "not logged in"},
                    }
                ),
                "Error: not logged in",
            ),
        ]
    )
    gw = _gateway_with_runner(runner)

    ready = gw.get_global_state()
    assert ready["qot_logined"] is True
    assert ready["trd_logined"] is True
    assert ready["program_status_type"] == "READY"
    assert ready["backend"] == "futu_cli"
    assert runner.calls[0][:3] == ["/bin/sh", "auth", "status"]
    assert "--format" in runner.calls[0]

    no_quote_perm = gw.get_global_state()
    assert no_quote_perm["qot_logined"] is False
    assert no_quote_perm["trd_logined"] is True
    assert no_quote_perm["program_status_type"] == "AUTH_REQUIRED"

    logged_out = gw.get_global_state()
    assert logged_out["qot_logined"] is False
    assert logged_out["token_status"] == "not logged in"


def test_missing_cli_binary_raises_provider_error(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.delenv("FUTU_CLI_BIN", raising=False)
    monkeypatch.setenv("PATH", "")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr("src.data_provider.sources.futu._real_user_home", lambda: tmp_path)

    gw = FutuCliGateway()
    with pytest.raises(FutuProviderError, match="futu CLI not found"):
        gw.get_global_state()


def test_market_snapshots_normalizes_wrapped_and_scaled_fields() -> None:
    update_ms = 1795406397000
    listing_ms = 1087315200000
    runner = ScriptedCliRunner(
        [
            (
                0,
                json.dumps(
                    {
                        "data": {
                            "snapshot_list": [
                                {
                                    "code": "HK.00700",
                                    "sc_name": "腾讯控股",
                                    "update_time": update_ms,
                                    "listing_date": listing_ms,
                                    "last_price": 390.2,
                                    "open_price": 388.0,
                                    "high_price": 392.0,
                                    "low_price": 387.0,
                                    "prev_close_price": 389.0,
                                    "volume": 1234500,
                                    "volume_precision": 2,
                                    "turnover": 4817019.0,
                                    "bid_price": 390.0,
                                    "ask_price": 390.2,
                                    "bid_vol": 1600,
                                    "ask_vol": 2400,
                                    "order_volume_precision": 1,
                                    "lot_size": 100,
                                    "dark_status": "TRADING",
                                }
                            ]
                        },
                        "skipped": [{"code": "HK.99999", "reason": "not found"}],
                    }
                ),
                "",
            )
        ]
    )
    provider = FutuMarketDataProvider(gateway=_gateway_with_runner(runner))
    snapshots = provider.get_market_snapshots(["hk.00700"])

    assert len(snapshots) == 1
    snap = snapshots[0]
    assert snap.source == "futu_cli"
    assert snap.code == "HK.00700"
    assert snap.name == "腾讯控股"
    assert snap.volume == 12345
    assert snap.raw["bid_vol"] == 160
    assert snap.raw["ask_vol"] == 240
    assert snap.raw["update_time_ms"] == update_ms
    assert snap.raw["listing_date"] == "2004-06-16"
    assert snap.raw["dark_status"] == "TRADING"


def test_ipo_list_maps_markets_and_filters_cn_exchanges() -> None:
    runner = ScriptedCliRunner(
        [
            (
                0,
                json.dumps(
                    [
                        {
                            "code": "HK.02723",
                            "name": "DEEPZERO",
                            "sc_name": "深演智能",
                            "tc_name": "深演智能",
                            "is_subscribe_status": True,
                        }
                    ]
                ),
                "",
            ),
            (
                0,
                json.dumps(
                    [
                        {"code": "SH.688001", "sc_name": "沪新股"},
                        {"code": "SZ.301001", "sc_name": "深新股"},
                    ]
                ),
                "",
            ),
        ]
    )
    gw = _gateway_with_runner(runner)

    hk_rows = gw.get_ipo_list("HK")
    assert hk_rows[0]["name_zh"] == "深演智能"
    assert runner.calls[0][1:4] == ["ipo-list", "--market", "HK"]

    sh_rows = gw.get_ipo_list("SH")
    assert [row["code"] for row in sh_rows] == ["SH.688001"]
    assert runner.calls[1][1:4] == ["ipo-list", "--market", "CN"]


def test_order_book_ticker_rt_data_and_options() -> None:
    runner = ScriptedCliRunner(
        [
            (
                0,
                json.dumps(
                    [
                        {
                            "code": "HK.00700",
                            "sc_name": "腾讯控股",
                            "books": [
                                {
                                    "order_volume_precision": 2,
                                    "bid_list": [{"price": 390.0, "volume": 100000, "order_count": 2}],
                                    "ask_list": [{"price": 390.2, "volume": 120000, "order_count": 3}],
                                }
                            ],
                        }
                    ]
                ),
                "",
            ),
            (
                0,
                json.dumps(
                    {
                        "code": "HK.00700",
                        "ticker_list": [
                            {"time": 1795406397000, "price": 390.2, "volume": 5000, "volume_precision": 1}
                        ],
                    }
                ),
                "",
            ),
            (
                0,
                json.dumps(
                    {
                        "section_list": [
                            {
                                "code": "HK.02618",
                                "trade_section": "HK_DARK",
                                "last_close": 10.0,
                                "point_list": [
                                    {"time": 1795406397000, "cur_price": 11.2, "volume": 200}
                                ],
                            }
                        ]
                    }
                ),
                "",
            ),
            (
                0,
                json.dumps(
                    {
                        "expiration_list": [
                            {"strike_time": "2026-05-15", "option_expiry_date_distance": 5}
                        ]
                    }
                ),
                "",
            ),
            (
                0,
                json.dumps(
                    {
                        "option_chain": [
                            {"code": "US.AAPL260515C00200000", "option_type": "CALL", "strike_price": 200.0},
                            {"code": "US.AAPL260515P00200000", "option_type": "PUT", "strike_price": 200.0},
                        ]
                    }
                ),
                "",
            ),
        ]
    )
    gw = _gateway_with_runner(runner)

    book = gw.get_order_book("HK.00700", num=3)
    assert book["bid"] == [{"price": 390.0, "volume": 1000, "order_count": 2}]
    assert book["ask"] == [{"price": 390.2, "volume": 1200, "order_count": 3}]

    ticks = gw.get_rt_ticker("HK.00700", num=5)
    assert ticks[0]["volume"] == 500
    assert isinstance(ticks[0]["time"], str)

    rt_dark = gw.get_rt_data("HK.02618", section="HK_DARK")
    assert runner.calls[2][1:5] == ["rt-data", "HK.02618", "--section", "HK_DARK"]
    assert rt_dark[0]["price"] == 11.2
    assert rt_dark[0]["trade_section"] == "HK_DARK"

    exp = gw.get_option_expiration_date("US.AAPL")
    assert exp == [{"strike_time": "2026-05-15", "option_expiry_date_distance": 5}]
    assert runner.calls[3][1:5] == ["option-data", "US.AAPL", "--view", "expiration"]

    calls = gw.get_option_chain("US.AAPL", start="2026-05-15", end="2026-06-19", option_type="CALL")
    assert [c["code"] for c in calls] == ["US.AAPL260515C00200000"]


def test_history_kline_paginates_with_next_time_and_caps_num() -> None:
    runner = ScriptedCliRunner(
        [
            (
                0,
                json.dumps(
                    {
                        "kline_list": [
                            {
                                "date": 20260512,
                                "time_key": 1778515200000,
                                "time_zone": 8,
                                "open": 10.0,
                                "high": 12.0,
                                "low": 9.5,
                                "close": 11.5,
                                "volume": 10000,
                                "turnover": 115000.0,
                            }
                        ],
                        "next_time": 1778428799000,
                        "volume_precision": 1,
                    }
                ),
                "",
            ),
            (
                0,
                json.dumps(
                    {
                        "kline_list": [
                            {
                                "date": 20260511,
                                "time_key": 1778428800000,
                                "time_zone": 8,
                                "open": 9.8,
                                "high": 10.5,
                                "low": 9.4,
                                "close": 10.0,
                                "volume": 8000,
                                "turnover": 80000.0,
                            },
                            {
                                "date": 20260512,
                                "time_key": 1778515200000,
                                "time_zone": 8,
                                "open": 10.0,
                                "high": 12.0,
                                "low": 9.5,
                                "close": 11.5,
                                "volume": 10000,
                                "turnover": 115000.0,
                            },
                        ],
                        "next_time": 0,
                        "volume_precision": 1,
                    }
                ),
                "",
            ),
        ]
    )
    gw = _gateway_with_runner(runner)

    bars = gw.request_history_kline(
        "HK.01234",
        ktype="1d",
        start="2026-05-11",
        end="2026-05-12",
        max_count=1000,
        rehab="none",
    )

    assert [b["time_key"] for b in bars] == ["2026-05-11", "2026-05-12"]
    assert [b["volume"] for b in bars] == [800, 1000]
    first_call, second_call = runner.calls
    assert "--num" in first_call and first_call[first_call.index("--num") + 1] == "370"
    assert "--end" in first_call
    assert "--next-time" in second_call and second_call[second_call.index("--next-time") + 1] == "1778428799000"
    assert "--end" not in second_call


def test_sim_trade_gateway_account_positions_orders_deals_and_cash_flow() -> None:
    runner = ScriptedCliRunner(
        [
            (
                0,
                json.dumps(
                    {
                        "accounts": [
                            {"account_id": "1001", "market_id": 100, "account_title": "US Paper"},
                            {"account_id": "2002", "market_id": 1, "account_title": "HK Paper"},
                        ]
                    }
                ),
                "",
            ),
            (
                0,
                json.dumps(
                    {
                        "balance": "50000.00",
                        "total_asset": "62000.00",
                        "max_power_long": "100000.00",
                        "mv": "12000.00",
                    }
                ),
                "",
            ),
            (
                0,
                json.dumps(
                    {
                        "positions": [
                            {"symbol": "00700", "market": 1, "qty": "100", "qty_avbl": "80", "mv": "39020"},
                            {"symbol": "09988", "market": 1, "qty": "50", "qty_avbl": "50", "mv": "4000"},
                        ]
                    }
                ),
                "",
            ),
            (
                0,
                json.dumps(
                    {
                        "data": {
                            "orders": [
                                {"order_id": "O-1", "symbol": "00700", "market": 1, "status": 4, "qty": "100", "cum_qty": "100", "price": "390"}
                            ]
                        },
                        "pagination": {"has_more": True, "next_key": "cursor-2"},
                    }
                ),
                "",
            ),
            (
                0,
                json.dumps(
                    {
                        "data": {
                            "orders": [
                                {"order_id": "O-2", "symbol": "00700", "market": 1, "status": 5, "qty": "200", "cum_qty": "0", "price": "380"}
                            ]
                        },
                        "pagination": {"has_more": False, "next_key": ""},
                    }
                ),
                "",
            ),
            (0, json.dumps({"order_id": "SIM-99"}), ""),
        ]
    )
    gw = _trade_gateway_with_runner(runner, market="HK")

    acct = gw.get_account(currency="HKD")
    assert acct["account_id"] == "2002"
    assert acct["cash"] == 50000.0
    assert acct["total_assets"] == 62000.0

    pos = gw.get_positions(code="HK.00700")
    assert len(pos) == 1
    assert pos[0]["code"] == "HK.00700"
    assert pos[0]["can_sell_qty"] == 80.0

    deals = gw.get_deals(code="HK.00700", start="2026-05-01", end="2026-05-07", history=True)
    assert len(deals) == 1
    assert deals[0]["order_id"] == "O-1"
    assert deals[0]["deal_id"] == "O-1"
    assert deals[0]["source"] == "futu_cli_sim_orders"
    assert "--next-key" in runner.calls[4]

    order_res = gw.place_order(
        OrderRequest(
            code="HK.00700",
            side=OrderSide.BUY,
            quantity=100,
            price=390.0,
            strategy_version_id="v1",
            idempotency_key="idem-123",
            reason="test",
            order_type="LIMIT",
            trd_env="SIMULATE",
        )
    )
    assert order_res["order_id"] == "SIM-99"
    assert "--price" in runner.calls[5]

    with pytest.raises(FutuProviderError, match="does not support cash-flow"):
        gw.get_cash_flow()


def test_resolve_token_file_falls_back_to_real_user_home_when_home_isolated(
    monkeypatch, tmp_path: Path
) -> None:
    isolated_home = tmp_path / "isolated-home"
    isolated_home.mkdir()
    real_home = tmp_path / "real-home"
    (real_home / ".futu").mkdir(parents=True)
    token_path = real_home / ".futu" / "token.json"
    token_path.write_text("{}", encoding="utf-8")

    monkeypatch.delenv("FUTU_CLI_TOKEN_FILE", raising=False)
    monkeypatch.setenv("HOME", str(isolated_home))
    monkeypatch.setattr("src.data_provider.sources.futu._real_user_home", lambda: real_home)

    assert _resolve_futu_token_file() == str(token_path)


def test_order_book_selects_populated_exchange_book_when_first_is_empty() -> None:
    runner = ScriptedCliRunner(
        [
            (
                0,
                json.dumps(
                    [
                        {
                            "code": "US.AAPL",
                            "name": "Apple",
                            "books": [
                                {"exchange": "NASDAQ", "bid_flag": 1, "ask_flag": 1},
                                {
                                    "exchange": "ARCA",
                                    "bid_list": [{"price": 344.75, "volume": 63}],
                                    "ask_list": [{"price": 344.84, "volume": 2}],
                                },
                            ],
                        }
                    ]
                ),
                "",
            )
        ]
    )
    gw = _gateway_with_runner(runner)

    book = gw.get_order_book("US.AAPL", num=3)
    assert book["exchange"] == "ARCA"
    assert book["bid"] == [{"price": 344.75, "volume": 63, "order_count": None}]
    assert book["ask"] == [{"price": 344.84, "volume": 2, "order_count": None}]


def test_resolve_cli_home_prefers_env_then_real_user_config(
    monkeypatch, tmp_path: Path
) -> None:
    isolated_home = tmp_path / "isolated-home"
    isolated_home.mkdir()
    real_home = tmp_path / "real-home"
    (real_home / ".futu").mkdir(parents=True)
    (real_home / ".futu" / "config.json").write_text("{}", encoding="utf-8")

    monkeypatch.setenv("HOME", str(isolated_home))
    monkeypatch.setattr("src.data_provider.sources.futu._real_user_home", lambda: real_home)

    monkeypatch.delenv("FUTU_CLI_HOME", raising=False)
    assert _resolve_futu_cli_home() == str(real_home)

    monkeypatch.setenv("FUTU_CLI_HOME", str(tmp_path / "custom-home"))
    assert _resolve_futu_cli_home() == str(tmp_path / "custom-home")
