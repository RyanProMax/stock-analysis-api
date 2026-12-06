from __future__ import annotations

import contextlib
from datetime import date, datetime, timedelta, timezone
import io
import json
import math
import os
from pathlib import Path
import pwd
import shutil
import subprocess
from typing import Any, Callable, Iterable, Mapping
import warnings
from zoneinfo import ZoneInfo

import pandas as pd

from ...model.trading import MarketSnapshot, OrderRequest

FUTU_CODE_PREFIXES = {"HK", "US", "SH", "SZ", "SG"}
_SHANGHAI_TZ = ZoneInfo("Asia/Shanghai")
_COARSE_KTYPES = {"1d", "1w", "1M", "1Q", "1Y"}
_HISTORY_KLINE_PAGE_LIMIT = 370

_KTYPE_TO_CLI = {
    "1m": "1",
    "1d": "2",
    "1w": "3",
    "1M": "4",
    "1Y": "5",
    "5m": "6",
    "15m": "7",
    "30m": "8",
    "60m": "9",
    "3m": "10",
    "1Q": "11",
}
_REHAB_TO_CLI = {
    "none": "0",
    "forward": "1",
    "backward": "2",
}
_SESSION_TO_CLI = {
    "NONE": "0",
    "RTH": "0",
    "ETH": "1",
    "ALL": "2",
}
_IPO_MARKET_TO_CLI = {
    "HK": "HK",
    "US": "US",
    "SH": "CN",
    "SZ": "CN",
    "SG": "SG",
    "MY": "MY",
    "CN": "CN",
}
_TRADE_MARKET_TO_CLI = {
    "HK": "HK",
    "US": "US",
    "CN": "HKCC",
    "SH": "HKCC",
    "SZ": "HKCC",
    "HKCC": "HKCC",
    "US_OPTION": "US_OPTION",
    "OPTION": "US_OPTION",
}
_ACCOUNT_MARKET_IDS = {
    "HK": {1, 9},
    "US": {100},
    "CN": {3},
    "SH": {3},
    "SZ": {3},
    "HKCC": {3, 1},
    "JP": {16, 13},
}
_POSITION_MARKET_PREFIX = {
    1: "HK",
    2: "US",
    3: "SH",
    4: "HK",
    100: "US",
}
_SIM_ORDER_STATUS = {
    1: "SUBMITTING",
    2: "SUBMITTED",
    3: "FILLED_PART",
    4: "FILLED_ALL",
    5: "CANCELLED_ALL",
    6: "FAILED",
    7: "CANCELLED_PART",
}


class FutuProviderError(RuntimeError):
    pass


def normalize_futu_code(raw_code: str) -> str:
    text = str(raw_code or "").strip()
    if "." not in text:
        raise ValueError(f"Futu code requires market prefix: {raw_code}")

    prefix, body = text.split(".", 1)
    normalized_prefix = prefix.strip().upper()
    normalized_body = body.strip().upper()
    if normalized_prefix not in FUTU_CODE_PREFIXES or not normalized_body:
        raise ValueError(f"Unsupported Futu code: {raw_code}")
    return f"{normalized_prefix}.{normalized_body}"


def infer_futu_trade_market(raw_code: str) -> str:
    normalized = normalize_futu_code(raw_code)
    prefix = normalized.split(".", 1)[0]
    if prefix in {"SH", "SZ"}:
        return "CN"
    return prefix


def _safe_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(result):
        return None
    return result


def _safe_int(value: Any) -> int | None:
    result = _safe_float(value)
    return int(result) if result is not None else None


def to_jsonable(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Mapping):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [to_jsonable(item) for item in value]
    if hasattr(value, "item"):
        try:
            return to_jsonable(value.item())
        except Exception:
            pass
    if hasattr(value, "isoformat"):
        try:
            return value.isoformat()
        except Exception:
            pass
    return str(value)


def df_to_records(data: Any) -> list[dict[str, Any]]:
    if data is None:
        return []
    if hasattr(data, "empty") and data.empty:
        return []
    if hasattr(data, "to_dict"):
        records = data.to_dict("records")
    else:
        records = list(data)
    return [to_jsonable(dict(record)) for record in records]


def futu_payload_to_jsonable(data: Any) -> Any:
    if isinstance(data, Mapping):
        return {
            str(key): df_to_records(item) if hasattr(item, "to_dict") else to_jsonable(item)
            for key, item in data.items()
        }
    if hasattr(data, "to_dict"):
        return df_to_records(data)
    return to_jsonable(data)


def _as_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _real_user_home() -> Path | None:
    try:
        return Path(pwd.getpwuid(os.getuid()).pw_dir)
    except Exception:
        return None


def _resolve_futu_cli_bin(bin_path: str | None = None) -> str:
    candidates: list[Path] = []
    for raw in (bin_path, os.environ.get("FUTU_CLI_BIN")):
        text = str(raw or "").strip()
        if text:
            resolved = shutil.which(text)
            candidates.append(Path(resolved) if resolved else Path(text).expanduser())
    which_futu = shutil.which("futu")
    if which_futu:
        candidates.append(Path(which_futu))
    home_futu = Path.home() / ".futu" / "bin" / "futu"
    candidates.append(home_futu)
    real_home = _real_user_home()
    if real_home is not None:
        candidates.append(real_home / ".futu" / "bin" / "futu")

    for candidate in candidates:
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    raise FutuProviderError("futu CLI not found; install official CLI to ~/.futu/bin/futu")


def _resolve_futu_token_file(token_file: str | None = None) -> str | None:
    for raw in (token_file, os.environ.get("FUTU_CLI_TOKEN_FILE")):
        text = str(raw or "").strip()
        if text:
            return str(Path(text).expanduser())
    default_token = Path.home() / ".futu" / "token.json"
    if default_token.is_file():
        return None
    # Isolated preflight environments override HOME, so fall back to the login user's token.
    real_home = _real_user_home()
    if real_home is not None:
        real_token = real_home / ".futu" / "token.json"
        if real_token.is_file():
            return str(real_token)
    return None


def _resolve_futu_cli_home() -> str | None:
    raw = str(os.environ.get("FUTU_CLI_HOME", "")).strip()
    if raw:
        return str(Path(raw).expanduser())
    if (Path.home() / ".futu" / "config.json").is_file():
        return None
    real_home = _real_user_home()
    if real_home is not None and (real_home / ".futu" / "config.json").is_file():
        return str(real_home)
    return None


def _cli_timeout_seconds(timeout: float | None = None) -> float | None:
    if timeout is not None:
        return float(timeout) if timeout > 0 else None
    for env_name in ("FUTU_CLI_CALL_TIMEOUT_SECONDS", "FUTU_OPEND_CALL_TIMEOUT_SECONDS"):
        raw = str(os.environ.get(env_name, "")).strip()
        if not raw:
            continue
        try:
            parsed = float(raw)
            return parsed if parsed > 0 else None
        except ValueError:
            continue
    return 30.0


def _parse_json_stdout(stdout: str) -> Any:
    text = str(stdout or "").strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    for idx, ch in enumerate(text):
        if ch in "{[":
            try:
                return json.loads(text[idx:])
            except json.JSONDecodeError:
                continue
    return None


def _unwrap_bff_json(payload: Any) -> tuple[Any, dict[str, Any] | None, list[Any] | None]:
    if isinstance(payload, Mapping) and "data" in payload:
        pagination = payload.get("pagination")
        skipped = payload.get("skipped")
        if (
            "pagination" in payload
            or "skipped" in payload
            or "ret_code" in payload
        ):
            return (
                payload["data"],
                dict(pagination) if isinstance(pagination, Mapping) else None,
                list(skipped) if isinstance(skipped, list) else None,
            )
    return payload, None, None


def _default_cli_runner(
    cmd: list[str], *, timeout: float | None
) -> tuple[int, str, str]:
    futu_home = _resolve_futu_cli_home()
    child_env = {**os.environ, "HOME": futu_home} if futu_home else None
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=child_env,
    )
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
        return proc.returncode, stdout or "", stderr or ""
    except BaseException:
        with contextlib.suppress(Exception):
            proc.kill()
            proc.wait()
        raise


def _format_cli_error(args: list[str], returncode: int, stdout: str, stderr: str) -> str:
    detail = " ".join(str(stderr or stdout or "").split()).strip()
    lower = detail.lower()
    if "not logged in" in lower or "token missing" in lower:
        return f"futu CLI 未登录或 token 缺失，请先运行 `futu auth login` ({detail})"
    if not detail:
        detail = f"exit code {returncode}"
    subcmd = " ".join(args[:2]) if args else "futu"
    return f"Futu CLI `{subcmd}` failed: {detail}"


def _run_futu_json(
    args: list[str],
    *,
    bin_path: str | None = None,
    token_file: str | None = None,
    timeout: float | None = None,
    runner: Callable[..., tuple[int, str, str]] | None = None,
    allow_nonzero_json: bool = False,
) -> tuple[Any, dict[str, Any] | None, list[Any] | None, int]:
    resolved_bin = _resolve_futu_cli_bin(bin_path)
    resolved_token = _resolve_futu_token_file(token_file)
    cmd = [resolved_bin, *args, "--format", "json"]
    if resolved_token:
        cmd.extend(["--token-file", resolved_token])

    exec_runner = runner or _default_cli_runner
    try:
        returncode, stdout, stderr = exec_runner(cmd, timeout=_cli_timeout_seconds(timeout))
    except subprocess.TimeoutExpired as exc:
        raise FutuProviderError(f"Futu CLI call timed out: {exc}") from exc

    parsed = _parse_json_stdout(stdout)
    if returncode != 0:
        if allow_nonzero_json and parsed is not None:
            data, pagination, skipped = _unwrap_bff_json(parsed)
            return data, pagination, skipped, returncode
        raise FutuProviderError(_format_cli_error(args, returncode, stdout, stderr))

    if parsed is None:
        detail = " ".join(str(stderr or "").split()).strip()
        raise FutuProviderError(
            f"Futu CLI returned empty or invalid JSON: {detail or stdout.strip()[:200]}"
        )
    data, pagination, skipped = _unwrap_bff_json(parsed)
    return data, pagination, skipped, returncode


def _scale_precision(value: Any, precision: Any) -> Any:
    num = _safe_float(value)
    prec = _safe_int(precision)
    if num is None:
        return value
    if prec is None or prec <= 0:
        return int(num) if isinstance(value, int) or num.is_integer() else num
    scaled = num / (10**prec)
    return int(scaled) if scaled.is_integer() else scaled


def _ms_to_datetime_str(ms: Any, *, tz_offset_hours: Any = None) -> str | None:
    ts = _safe_int(ms)
    if ts is None or ts <= 0:
        return None
    tz_hours = _safe_int(tz_offset_hours)
    tz = timezone(timedelta(hours=tz_hours)) if tz_hours is not None else _SHANGHAI_TZ
    return datetime.fromtimestamp(ts / 1000.0, tz=tz).strftime("%Y-%m-%d %H:%M:%S")


def _ms_to_date_str(ms: Any, *, tz_offset_hours: Any = None) -> str | None:
    ts = _safe_int(ms)
    if ts is None or ts <= 0:
        return None
    tz_hours = _safe_int(tz_offset_hours)
    tz = timezone(timedelta(hours=tz_hours)) if tz_hours is not None else _SHANGHAI_TZ
    return datetime.fromtimestamp(ts / 1000.0, tz=tz).strftime("%Y-%m-%d")


def _yyyymmdd_to_date_str(value: Any) -> str | None:
    text = str(value or "").strip()
    if len(text) == 8 and text.isdigit():
        return f"{text[:4]}-{text[4:6]}-{text[6:8]}"
    if len(text) >= 10 and text[4] == "-" and text[7] == "-":
        return text[:10]
    return None


def _date_str_to_micros(value: str, *, end_of_day: bool = False) -> int | None:
    text = str(value or "").strip()
    if not text:
        return None
    if text.isdigit():
        num = int(text)
        return num * 1000 if num < 10**14 else num
    dt = datetime.strptime(text[:10], "%Y-%m-%d")
    if end_of_day:
        dt = dt.replace(hour=23, minute=59, second=59, microsecond=999999)
    dt = dt.replace(tzinfo=_SHANGHAI_TZ)
    return int(dt.timestamp() * 1_000_000)


def _extract_list(data: Any, *keys: str) -> list[dict[str, Any]]:
    if isinstance(data, list):
        return [to_jsonable(dict(item)) for item in data if isinstance(item, Mapping)]
    if isinstance(data, Mapping):
        for key in (*keys, "list", "items", "data"):
            value = data.get(key)
            if isinstance(value, list):
                return [to_jsonable(dict(item)) for item in value if isinstance(item, Mapping)]
    return []


class FutuCliGateway:
    """Gateway backed by the official `futu` CLI (`--format json`)."""

    def __init__(
        self,
        *,
        bin_path: str | None = None,
        token_file: str | None = None,
        timeout: float | None = None,
        runner: Callable[..., tuple[int, str, str]] | None = None,
        host: str | None = None,
        port: int | None = None,
    ) -> None:
        # host/port kept as no-op compatibility kwargs for legacy callers.
        _ = (host, port)
        self.bin_path = bin_path
        self.token_file = token_file
        self.timeout = timeout
        self._runner = runner

    def _run_json(
        self,
        args: list[str],
        *,
        allow_nonzero_json: bool = False,
    ) -> tuple[Any, dict[str, Any] | None, list[Any] | None, int]:
        return _run_futu_json(
            args,
            bin_path=self.bin_path,
            token_file=self.token_file,
            timeout=self.timeout,
            runner=self._runner,
            allow_nonzero_json=allow_nonzero_json,
        )

    def get_global_state(self) -> dict[str, Any]:
        data, _, _, _ = self._run_json(["auth", "status"], allow_nonzero_json=True)
        payload = dict(data) if isinstance(data, Mapping) else {}
        token = payload.get("token") if isinstance(payload.get("token"), Mapping) else {}
        perms = payload.get("permissions") if isinstance(payload.get("permissions"), Mapping) else {}
        token_status = str(token.get("status") or "").strip()
        logged_in = token_status.lower() == "logged in"
        qot_logined = bool(logged_in and perms.get("quote", True))
        trd_logined = bool(logged_in and perms.get("trade", False))
        return to_jsonable(
            {
                "qot_logined": qot_logined,
                "trd_logined": trd_logined,
                "token_status": token_status or "unknown",
                "permissions": dict(perms),
                "backend": "futu_cli",
                "program_status_type": "READY" if qot_logined else "AUTH_REQUIRED",
            }
        )

    def get_market_snapshots(self, codes: Iterable[str]) -> list[dict[str, Any]]:
        normalized_codes = [normalize_futu_code(code) for code in codes]
        if not normalized_codes:
            return []

        rows: list[dict[str, Any]] = []
        for idx in range(0, len(normalized_codes), 400):
            chunk = normalized_codes[idx : idx + 400]
            data, _, _, _ = self._run_json(["snapshot", *chunk])
            for raw_item in _extract_list(data, "snapshot_list", "snapshots"):
                rows.append(self._normalize_snapshot_row(raw_item))
        return rows

    @staticmethod
    def _normalize_snapshot_row(raw_item: dict[str, Any]) -> dict[str, Any]:
        row = dict(raw_item)
        vol_prec = row.get("volume_precision")
        order_prec = row.get("order_volume_precision")
        if "volume" in row:
            row["volume"] = _scale_precision(row.get("volume"), vol_prec)
        for vol_key in ("bid_vol", "ask_vol"):
            if vol_key in row:
                row[vol_key] = _scale_precision(row.get(vol_key), order_prec)

        raw_update = row.get("update_time")
        if isinstance(raw_update, (int, float)):
            row["update_time_ms"] = int(raw_update)
            formatted = _ms_to_datetime_str(raw_update)
            row["update_time"] = formatted or _as_text(row.get("data_date"))

        raw_listing = row.get("listing_date")
        if isinstance(raw_listing, (int, float)):
            row["listing_date_ms"] = int(raw_listing)
            row["listing_date"] = _ms_to_date_str(raw_listing)

        name = _as_text(row.get("name")) or _as_text(row.get("sc_name")) or _as_text(row.get("tc_name"))
        if name is not None:
            row["name"] = name
        return to_jsonable(row)

    def get_ipo_list(self, market: str) -> list[dict[str, Any]]:
        market_key = str(market or "").strip().upper()
        cli_market = _IPO_MARKET_TO_CLI.get(market_key)
        if cli_market is None:
            raise ValueError(f"Unsupported Futu IPO market: {market}")

        data, _, _, _ = self._run_json(["ipo-list", "--market", cli_market])
        rows = _extract_list(data, "ipo_list", "list")
        normalized: list[dict[str, Any]] = []
        for raw_item in rows:
            row = dict(raw_item)
            if market_key in {"SH", "SZ"}:
                code = str(row.get("code") or "").strip().upper()
                if code and not code.startswith(f"{market_key}."):
                    continue
            sc_name = _as_text(row.get("sc_name"))
            tc_name = _as_text(row.get("tc_name"))
            if sc_name:
                row.setdefault("name_zh", sc_name)
            if tc_name:
                row.setdefault("name_zh_hant", tc_name)
            if not _as_text(row.get("name")) and sc_name:
                row["name"] = sc_name
            normalized.append(to_jsonable(row))
        return normalized

    def get_order_book(self, code: str, *, num: int = 10) -> dict[str, Any]:
        normalized_code = normalize_futu_code(code)
        capped_num = max(1, min(int(num or 10), 60))
        data, _, _, _ = self._run_json(["order-book", normalized_code, "--num", str(capped_num)])

        entries = _extract_list(data, "order_book_list")
        root = entries[0] if entries else (dict(data) if isinstance(data, Mapping) else {})
        books = [b for b in (root.get("books") or []) if isinstance(b, Mapping)]
        primary_book: Mapping[str, Any] = root
        if books:
            primary_book = next(
                (
                    b
                    for b in books
                    if b.get("bid_list") or b.get("ask_list") or b.get("bid") or b.get("ask")
                ),
                books[0],
            )

        precision = primary_book.get("order_volume_precision")
        raw_bids = primary_book.get("bid_list") or primary_book.get("bid") or []
        raw_asks = primary_book.get("ask_list") or primary_book.get("ask") or []

        def _normalize_side(levels: Any) -> list[dict[str, Any]]:
            out: list[dict[str, Any]] = []
            if not isinstance(levels, list):
                return out
            for lvl in levels:
                if not isinstance(lvl, Mapping):
                    continue
                out.append(
                    {
                        "price": _safe_float(lvl.get("price")),
                        "volume": _scale_precision(lvl.get("volume") or lvl.get("vol"), precision),
                        "order_count": _safe_int(lvl.get("order_count") or lvl.get("num")),
                    }
                )
            return out

        payload: dict[str, Any] = {
            "code": _as_text(root.get("code")) or normalized_code,
            "name": _as_text(root.get("name")) or _as_text(root.get("sc_name")) or "",
            "bid": _normalize_side(raw_bids),
            "ask": _normalize_side(raw_asks),
            "books": books,
        }
        exchange = _as_text(primary_book.get("exchange"))
        if exchange is not None:
            payload["exchange"] = exchange
        return to_jsonable(payload)

    def get_rt_ticker(self, code: str, *, num: int = 500) -> list[dict[str, Any]]:
        normalized_code = normalize_futu_code(code)
        capped_num = max(1, min(int(num or 500), 750))
        data, _, _, _ = self._run_json(["ticker", normalized_code, "--num", str(capped_num)])

        root_prec = data.get("volume_precision") if isinstance(data, Mapping) else None
        rows: list[dict[str, Any]] = []
        for raw_item in _extract_list(data, "ticker_list"):
            row = dict(raw_item)
            if isinstance(row.get("time"), (int, float)):
                row["time_ms"] = int(row["time"])
                row["time"] = _ms_to_datetime_str(row["time"]) or str(row["time"])
            prec = row.get("volume_precision", root_prec)
            if "volume" in row:
                row["volume"] = _scale_precision(row.get("volume"), prec)
            row.setdefault("code", normalized_code)
            rows.append(to_jsonable(row))
        return rows

    def get_rt_data(self, code: str, *, section: str = "NORMAL") -> list[dict[str, Any]]:
        normalized_code = normalize_futu_code(code)
        section_arg = str(section or "NORMAL").strip().upper()
        data, _, _, _ = self._run_json(["rt-data", normalized_code, "--section", section_arg])

        sections = _extract_list(data, "section_list")
        if not sections:
            # Handle flat list responses in tests or future CLI versions.
            return [to_jsonable(item) for item in _extract_list(data)]

        points: list[dict[str, Any]] = []
        for sec in sections:
            sec_code = _as_text(sec.get("code")) or normalized_code
            trade_section = _as_text(sec.get("trade_section")) or section_arg
            last_close = _safe_float(sec.get("last_close"))
            for pt in sec.get("point_list") or []:
                if not isinstance(pt, Mapping):
                    continue
                row = dict(pt)
                if isinstance(row.get("time"), (int, float)):
                    row["time_ms"] = int(row["time"])
                    row["time"] = _ms_to_datetime_str(row["time"]) or str(row["time"])
                price = row.get("cur_price") if row.get("cur_price") is not None else row.get("price")
                row["price"] = _safe_float(price)
                row.setdefault("code", sec_code)
                row.setdefault("trade_section", trade_section)
                if last_close is not None:
                    row.setdefault("last_close", last_close)
                points.append(to_jsonable(row))
        return points

    def get_option_expiration_date(
        self,
        code: str,
        *,
        index_option_type: str = "NORMAL",
    ) -> list[dict[str, Any]]:
        normalized_code = normalize_futu_code(code)
        _ = index_option_type
        data, _, _, _ = self._run_json(["option-data", normalized_code, "--view", "expiration"])
        return _extract_list(data, "expiration_list")

    def get_option_chain(
        self,
        code: str,
        *,
        index_option_type: str = "NORMAL",
        start: str | None = None,
        end: str | None = None,
        option_type: str = "ALL",
        option_cond_type: str = "ALL",
    ) -> list[dict[str, Any]]:
        normalized_code = normalize_futu_code(code)
        _ = index_option_type
        cmd = ["option", "chain", normalized_code]
        if start:
            cmd.extend(["--start", str(start).strip()])
        if end:
            cmd.extend(["--end", str(end).strip()])

        data, _, _, _ = self._run_json(cmd)
        rows = _extract_list(data, "option_chain")
        wanted_type = str(option_type or "ALL").strip().upper()
        wanted_cond = str(option_cond_type or "ALL").strip().upper()

        filtered: list[dict[str, Any]] = []
        for row in rows:
            if wanted_type != "ALL":
                row_type = str(row.get("option_type") or "").strip().upper()
                if row_type and row_type != wanted_type:
                    continue
            if wanted_cond != "ALL":
                row_cond = str(row.get("option_cond_type") or "").strip().upper()
                if row_cond and row_cond != wanted_cond:
                    continue
            filtered.append(row)
        return filtered

    def request_history_kline(
        self,
        code: str,
        *,
        ktype: str = "1d",
        start: str | None = None,
        end: str | None = None,
        max_count: int = 1000,
        rehab: str = "forward",
        session: str = "NONE",
        max_page: int | None = None,
    ) -> list[dict[str, Any]]:
        normalized_code = normalize_futu_code(code)
        ktype_arg = _KTYPE_TO_CLI.get(ktype, "2")
        rehab_arg = _REHAB_TO_CLI.get(str(rehab).lower(), "1")
        session_arg = _SESSION_TO_CLI.get(str(session).upper(), "0")
        page_size = max(1, min(int(max_count or _HISTORY_KLINE_PAGE_LIMIT), _HISTORY_KLINE_PAGE_LIMIT))

        collected: list[dict[str, Any]] = []
        seen_keys: set[str] = set()
        next_time = 0
        page_num = 0
        is_coarse = ktype in _COARSE_KTYPES

        while True:
            cmd = [
                "history-kline",
                normalized_code,
                "--ktype",
                ktype_arg,
                "--autype",
                rehab_arg,
                "--extended-time",
                session_arg,
                "--num",
                str(page_size),
            ]
            if start:
                cmd.extend(["--start", str(start).strip()])
            if next_time > 0:
                cmd.extend(["--next-time", str(next_time)])
            elif end:
                cmd.extend(["--end", str(end).strip()])

            data, _, _, _ = self._run_json(cmd)
            page_num += 1
            root_prec = data.get("volume_precision") if isinstance(data, Mapping) else None
            raw_next_time = _safe_int(data.get("next_time")) if isinstance(data, Mapping) else None
            raw_bars = _extract_list(data, "kline_list")
            if not raw_bars:
                break

            page_min_date: str | None = None
            for raw_bar in raw_bars:
                bar = self._normalize_kline_bar(
                    raw_bar,
                    code=normalized_code,
                    root_precision=root_prec,
                    is_coarse=is_coarse,
                )
                key = str(bar.get("time_key") or "")
                bar_date = str(bar.get("date_str") or key[:10])
                if bar_date and (page_min_date is None or bar_date < page_min_date):
                    page_min_date = bar_date
                if key and key in seen_keys:
                    continue
                if key:
                    seen_keys.add(key)
                collected.append(bar)

            if max_page and page_num >= max_page:
                break
            if start is None and len(collected) >= int(max_count or _HISTORY_KLINE_PAGE_LIMIT):
                break
            if start and page_min_date and page_min_date <= str(start).strip()[:10]:
                break
            if not raw_next_time or raw_next_time <= 0 or raw_next_time == next_time:
                break
            next_time = raw_next_time

        if start or end:
            start_bound = str(start).strip()[:10] if start else None
            end_bound = str(end).strip()[:10] if end else None
            filtered_bars: list[dict[str, Any]] = []
            for bar in collected:
                bar_date = str(bar.get("date_str") or bar.get("time_key") or "")[:10]
                if start_bound and bar_date and bar_date < start_bound:
                    continue
                if end_bound and bar_date and bar_date > end_bound:
                    continue
                filtered_bars.append(bar)
            collected = filtered_bars

        collected.sort(key=lambda item: str(item.get("time_key") or ""))
        if start is None and max_count and len(collected) > max_count:
            collected = collected[-max_count:]
        return collected

    @staticmethod
    def _normalize_kline_bar(
        raw_bar: dict[str, Any],
        *,
        code: str,
        root_precision: Any,
        is_coarse: bool,
    ) -> dict[str, Any]:
        bar = dict(raw_bar)
        tz_offset = bar.get("time_zone")
        raw_tk = bar.get("time_key")
        date_str = _yyyymmdd_to_date_str(bar.get("date"))
        if date_str is None and isinstance(raw_tk, (int, float)):
            date_str = _ms_to_date_str(raw_tk, tz_offset_hours=tz_offset)

        if isinstance(raw_tk, (int, float)):
            bar["time_key_ms"] = int(raw_tk)
            if is_coarse and date_str:
                bar["time_key"] = date_str
            else:
                bar["time_key"] = (
                    _ms_to_datetime_str(raw_tk, tz_offset_hours=tz_offset)
                    or date_str
                    or str(raw_tk)
                )
        elif raw_tk:
            tk_str = str(raw_tk).strip()
            bar["time_key"] = tk_str[:10] if is_coarse else tk_str
            if date_str is None and len(tk_str) >= 10:
                date_str = tk_str[:10]
        elif date_str:
            bar["time_key"] = date_str

        if date_str:
            bar["date_str"] = date_str
        prec = bar.get("volume_precision", root_precision)
        if "volume" in bar:
            bar["volume"] = _scale_precision(bar.get("volume"), prec)
        bar.setdefault("code", code)
        return to_jsonable(bar)


class FutuDailyDataSource:
    SOURCE_NAME = "FutuCLI"
    priority = 0
    _instance: "FutuDailyDataSource | None" = None

    def __init__(self, *, gateway: FutuCliGateway | None = None) -> None:
        self.gateway = gateway or FutuCliGateway()

    @classmethod
    def get_instance(cls) -> "FutuDailyDataSource":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def is_available(self, market: str) -> bool:
        return str(market or "").strip() in {"港股", "美股", "hk", "us", "HK", "US"}

    def get_daily_data(
        self,
        symbol: str,
        *,
        market: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> pd.DataFrame:
        futu_code = self._to_futu_code(symbol, market=market)
        with contextlib.redirect_stdout(io.StringIO()), warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            records = self.gateway.request_history_kline(
                futu_code,
                ktype="1d",
                start=start_date,
                end=end_date,
                max_count=1000,
                rehab="forward",
                session="NONE",
                max_page=None,
            )
        if not records:
            return pd.DataFrame()
        rows = []
        for record in records:
            trade_date = record.get("time_key") or record.get("date") or record.get("time")
            rows.append(
                {
                    "date": str(trade_date or "")[:10],
                    "ts_code": futu_code,
                    "open": record.get("open"),
                    "high": record.get("high"),
                    "low": record.get("low"),
                    "close": record.get("close"),
                    "volume": record.get("volume"),
                    "amount": record.get("turnover"),
                    "extra": {
                        "futu_code": record.get("code") or futu_code,
                    },
                }
            )
        df = pd.DataFrame(rows)
        if df.empty:
            return df
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        df = df.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)
        df["date"] = df["date"].dt.strftime("%Y-%m-%d")
        return df

    def _to_futu_code(self, symbol: str, *, market: str | None = None) -> str:
        normalized = str(symbol or "").strip().upper()
        if "." in normalized:
            return normalize_futu_code(normalized)
        normalized_market = str(market or "").strip().lower()
        if normalized_market == "hk":
            return normalize_futu_code(
                f"HK.{normalized.zfill(5) if normalized.isdigit() else normalized}"
            )
        if normalized_market == "us":
            return normalize_futu_code(f"US.{normalized}")
        raise ValueError(f"Futu daily data requires market-prefixed code: {symbol}")


class FutuCliTradeGateway:
    """Simulated-trading gateway backed by `futu sim ... --format json`."""

    def __init__(
        self,
        *,
        market: str,
        host: str | None = None,
        port: int | None = None,
        acc_id: int = 0,
        acc_index: int = 0,
        bin_path: str | None = None,
        token_file: str | None = None,
        timeout: float | None = None,
        runner: Callable[..., tuple[int, str, str]] | None = None,
    ) -> None:
        _ = (host, port)
        self.market = str(market or "").strip().upper()
        self.acc_id = int(acc_id or 0)
        self.acc_index = int(acc_index or 0)
        self.bin_path = bin_path
        self.token_file = token_file
        self.timeout = timeout
        self._runner = runner
        self._resolved_account_id: str | None = str(self.acc_id) if self.acc_id else None

    def _run_json(
        self, args: list[str]
    ) -> tuple[Any, dict[str, Any] | None, list[Any] | None, int]:
        return _run_futu_json(
            args,
            bin_path=self.bin_path,
            token_file=self.token_file,
            timeout=self.timeout,
            runner=self._runner,
        )

    def _cli_market(self) -> str:
        return _TRADE_MARKET_TO_CLI.get(self.market, self.market or "HK")

    def _resolve_account_id(self) -> str:
        if self._resolved_account_id:
            return self._resolved_account_id
        data, _, _, _ = self._run_json(["sim", "account", "list"])
        accounts = _extract_list(data, "accounts")
        if not accounts:
            raise FutuProviderError("Futu CLI 未返回可用模拟交易账户")

        wanted_ids = _ACCOUNT_MARKET_IDS.get(self.market, set())
        matched = [
            acc for acc in accounts if _safe_int(acc.get("market_id")) in wanted_ids
        ]
        pool = matched or accounts
        chosen = pool[self.acc_index] if 0 <= self.acc_index < len(pool) else pool[0]
        account_id = _as_text(chosen.get("account_id")) or _as_text(chosen.get("acc_id"))
        if not account_id:
            raise FutuProviderError("Futu CLI simulated account missing account_id")
        self._resolved_account_id = account_id
        return account_id

    def _prefix_symbol(self, symbol: Any, row_market: Any = None) -> str:
        raw = str(symbol or "").strip().upper()
        if not raw:
            return ""
        if "." in raw:
            return normalize_futu_code(raw)
        mkt_id = _safe_int(row_market)
        prefix = _POSITION_MARKET_PREFIX.get(mkt_id) if mkt_id is not None else None
        if prefix is None:
            prefix = "SH" if self.market == "CN" else (self.market or "HK")
        if prefix == "HK" and raw.isdigit():
            raw = raw.zfill(5)
        return normalize_futu_code(f"{prefix}.{raw}")

    def get_account(self, *, currency: str) -> dict[str, Any]:
        acc_id = self._resolve_account_id()
        data, _, _, _ = self._run_json(["sim", "account", "funds", "--account", acc_id])
        raw = (
            dict(data.get("cash_info"))
            if isinstance(data, Mapping) and isinstance(data.get("cash_info"), Mapping)
            else (dict(data) if isinstance(data, Mapping) else {})
        )
        cash = _safe_float(raw.get("balance") if "balance" in raw else raw.get("cash"))
        total_assets = _safe_float(
            raw.get("total_asset") if "total_asset" in raw else raw.get("total_assets")
        )
        return to_jsonable(
            {
                **raw,
                "cash": cash if cash is not None else raw.get("cash"),
                "total_assets": total_assets if total_assets is not None else raw.get("total_assets"),
                "power": _safe_float(raw.get("max_power_long") if "max_power_long" in raw else raw.get("power")),
                "market_val": _safe_float(raw.get("mv") if "mv" in raw else raw.get("market_val")),
                "currency": _as_text(raw.get("currency")) or currency,
                "account_id": acc_id,
            }
        )

    def get_positions(self, *, code: str = "") -> list[dict[str, Any]]:
        return self.query_positions(code=code)

    def query_positions(self, *, code: str = "") -> list[dict[str, Any]]:
        acc_id = self._resolve_account_id()
        normalized_filter = normalize_futu_code(code) if str(code or "").strip() else ""
        data, _, _, _ = self._run_json(
            ["sim", "position", "--account", acc_id, "--market", self._cli_market()]
        )
        rows: list[dict[str, Any]] = []
        for raw in _extract_list(data, "positions"):
            mapped_code = self._prefix_symbol(raw.get("code") or raw.get("symbol"), raw.get("market"))
            if normalized_filter and mapped_code != normalized_filter:
                continue
            can_sell = (
                raw.get("qty_avbl") if "qty_avbl" in raw else raw.get("can_sell_qty")
            )
            market_val = raw.get("mv") if "mv" in raw else raw.get("market_val")
            rows.append(
                to_jsonable(
                    {
                        **raw,
                        "code": mapped_code,
                        "can_sell_qty": _safe_float(can_sell),
                        "market_val": _safe_float(market_val),
                    }
                )
            )
        return rows

    def get_orders(
        self,
        *,
        code: str = "",
        start: str = "",
        end: str = "",
        history: bool = False,
    ) -> list[dict[str, Any]]:
        acc_id = self._resolve_account_id()
        normalized_filter = normalize_futu_code(code) if str(code or "").strip() else ""
        cli_market = self._cli_market()

        raw_orders: list[dict[str, Any]] = []
        if history:
            start_us = _date_str_to_micros(start, end_of_day=False) if start else None
            end_us = _date_str_to_micros(end, end_of_day=True) if end else None
            next_key = ""
            while True:
                cmd = ["sim", "order", "history", "--account", acc_id, "--market", cli_market]
                if start_us is not None:
                    cmd.extend(["--start", str(start_us)])
                if end_us is not None:
                    cmd.extend(["--end", str(end_us)])
                if next_key:
                    cmd.extend(["--next-key", next_key])
                data, pagination, _, _ = self._run_json(cmd)
                raw_orders.extend(_extract_list(data, "orders"))
                has_more = bool(isinstance(pagination, Mapping) and pagination.get("has_more"))
                new_key = (
                    str(pagination.get("next_key") or "").strip()
                    if isinstance(pagination, Mapping)
                    else ""
                )
                if not has_more or not new_key or new_key == next_key:
                    break
                next_key = new_key
        else:
            data, _, _, _ = self._run_json(
                ["sim", "order", "list", "--account", acc_id, "--market", cli_market]
            )
            raw_orders = _extract_list(data, "orders")

        rows: list[dict[str, Any]] = []
        for raw in raw_orders:
            mapped_code = self._prefix_symbol(raw.get("code") or raw.get("symbol"), raw.get("market"))
            if normalized_filter and mapped_code != normalized_filter:
                continue
            status_raw = raw.get("order_status") if "order_status" in raw else raw.get("status")
            status_int = _safe_int(status_raw)
            order_status = (
                _SIM_ORDER_STATUS.get(status_int, str(status_int))
                if status_int is not None
                else str(status_raw or "")
            )
            dealt_qty = raw.get("dealt_qty") if "dealt_qty" in raw else raw.get("cum_qty")
            rows.append(
                to_jsonable(
                    {
                        **raw,
                        "code": mapped_code,
                        "order_status": order_status,
                        "dealt_qty": _safe_float(dealt_qty) or 0.0,
                    }
                )
            )
        return rows

    def get_deals(
        self,
        *,
        code: str = "",
        start: str = "",
        end: str = "",
        history: bool = False,
    ) -> list[dict[str, Any]]:
        orders = self.get_orders(code=code, start=start, end=end, history=history)
        deals: list[dict[str, Any]] = []
        for order in orders:
            dealt_qty = _safe_float(order.get("dealt_qty") or order.get("cum_qty")) or 0.0
            status = str(order.get("order_status") or "").upper()
            if dealt_qty <= 0 and status not in {"FILLED_PART", "FILLED_ALL", "CANCELLED_PART"}:
                continue
            order_id = order.get("order_id")
            deals.append(
                to_jsonable(
                    {
                        **order,
                        "deal_id": order.get("deal_id") or order_id,
                        "order_id": order_id,
                        "qty": dealt_qty if dealt_qty > 0 else _safe_float(order.get("qty")),
                        "source": "futu_cli_sim_orders",
                    }
                )
            )
        return deals

    def get_cash_flow(
        self,
        *,
        clearing_date: str = "",
        direction: str = "N/A",
    ) -> list[dict[str, Any]]:
        _ = (clearing_date, direction)
        raise FutuProviderError(
            "futu CLI simulated trading API does not support cash-flow queries "
            "(live accounts use 'futu account cash-logs')"
        )

    def place_order(self, order: OrderRequest) -> dict[str, Any]:
        acc_id = self._resolve_account_id()
        normalized_code = normalize_futu_code(order.code)
        order_type = "market" if order.order_type == "MARKET" else "limit"
        side = "BUY" if order.side.value == "BUY" else "SELL"
        cmd = [
            "sim",
            "order",
            "place",
            str(order.quantity),
            "--account",
            acc_id,
            "--market",
            self._cli_market(),
            "--symbol",
            normalized_code,
            "--side",
            side,
            "--type",
            order_type,
        ]
        if order_type == "limit" and order.price is not None:
            cmd.extend(["--price", str(order.price)])
        remark = str(order.idempotency_key or "").strip()[:32]
        if remark:
            cmd.extend(["--text", remark])

        data, _, _, _ = self._run_json(cmd)
        raw = dict(data) if isinstance(data, Mapping) else {"raw": to_jsonable(data)}
        return to_jsonable(
            {
                **raw,
                "order_id": raw.get("order_id"),
                "order_status": str(raw.get("order_status") or "submitted"),
                "code": normalized_code,
                "trd_env": "SIMULATE",
            }
        )


FutuOpenDGateway = FutuCliGateway
FutuOpenDTradeGateway = FutuCliTradeGateway


class FutuMarketDataProvider:
    source = "futu_cli"

    def __init__(self, *, gateway: FutuCliGateway | None = None) -> None:
        self._gateway = gateway or FutuCliGateway()

    def get_market_snapshots(self, codes: Iterable[str]) -> list[MarketSnapshot]:
        normalized_codes = [normalize_futu_code(code) for code in codes]
        rows = self._gateway.get_market_snapshots(normalized_codes)
        return [self._map_snapshot(row) for row in rows]

    def _map_snapshot(self, row: dict[str, Any]) -> MarketSnapshot:
        raw_code = row.get("code") or row.get("stock_code")
        code = normalize_futu_code(str(raw_code)) if raw_code else ""
        update_time = (
            _as_text(row.get("update_time"))
            or _as_text(row.get("data_time"))
            or _as_text(row.get("time"))
        )
        return MarketSnapshot(
            code=code,
            name=_as_text(row.get("name") or row.get("stock_name") or row.get("sc_name")) or "",
            price=_safe_float(row.get("last_price") if "last_price" in row else row.get("price")),
            open_price=_safe_float(
                row.get("open_price") if "open_price" in row else row.get("open")
            ),
            high=_safe_float(row.get("high_price") if "high_price" in row else row.get("high")),
            low=_safe_float(row.get("low_price") if "low_price" in row else row.get("low")),
            prev_close=_safe_float(
                row.get("prev_close_price") if "prev_close_price" in row else row.get("prev_close")
            ),
            volume=_safe_int(row.get("volume")),
            turnover=_safe_float(
                row.get("turnover") if "turnover" in row else row.get("turnover_rate")
            ),
            as_of=update_time,
            source=self.source,
            raw=dict(row),
        )
