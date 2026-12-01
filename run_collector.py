"""CLI collector: fetches NEO API REST snapshots + streams WebSocket into SQLite."""

from __future__ import annotations

import argparse
import signal
import sys
import time
from typing import Any

from src.config import get_settings
from src.data.normalizer import normalize_market_info, normalize_stock_record
from src.data.storage import ForeignFlowStorage
from src.logger import get_logger
from src.neo_api.auth import NeoAuthClient, NeoAuthError
from src.neo_api.rest_client import NeoApiError, NeoRestClient
from src.neo_api.ws_client import NeoMarketStreamClient

logger = get_logger("collector")


def collect_rest_once(
    rest_client: NeoRestClient, storage: ForeignFlowStorage, index_code: str
) -> list[str]:
    """Fetch index snapshot (API 4.7) and stock detail snapshot (API 4.6) via REST."""
    # API 4.7: GET /stock/stockDetailByIndex
    raw_records, api_ts = rest_client.get_all_by_index(index_code=index_code)
    normalized = [
        rec
        for raw in raw_records
        if (
            rec := normalize_stock_record(
                raw, source="REST", index_code=index_code
            )
        )
        is not None
    ]
    saved = storage.save_stock_snapshots(normalized)
    logger.info(
        "Saved %s REST snapshots via 4.7 stockDetailByIndex for %s (api_timestamp=%s)",
        saved,
        index_code,
        api_ts,
    )

    # API 4.6: GET /stock/stockDetail (danh muc theo doi / san HOSE)
    symbols = [r["symbol"] for r in normalized]
    try:
        detail_payload = rest_client.get_stock_detail(
            symbols=symbols[:30] if symbols else None,
            market_code="HOSE",
            stock_type="ST",
            page_no=1,
            page_size=100,
        )
        detail_raw = (detail_payload.get("data") or {}).get("content") or []
        detail_norm = [
            rec
            for raw in detail_raw
            if (
                rec := normalize_stock_record(
                    raw, source="REST_DETAIL", index_code="HOSE"
                )
            )
            is not None
        ]
        saved_detail = storage.save_stock_snapshots(detail_norm)
        logger.info("Saved %s REST_DETAIL snapshots via 4.6 stockDetail", saved_detail)
    except NeoApiError as exc:
        logger.warning("Bo qua API 4.6 stockDetail trong lan thu thap nay: %s", exc)

    return symbols


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Thu thap du lieu dong tien khoi ngoai tu NEO API (REST + WebSocket)."
    )
    parser.add_argument(
        "--index", default=None, help="Ma ro chi so (mac dinh theo .env, VD: VN30)"
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Chi goi REST 1 lan roi thoat (khong chay WebSocket stream).",
    )
    args = parser.parse_args()

    settings = get_settings()
    if not settings.has_credentials():
        logger.error(
            "Chua cau hinh VPBANKS_USERNAME / VPBANKS_PASSWORD trong file .env. "
            "Hay sao chep .env.example thanh .env va dien thong tin tai khoan."
        )
        return 1

    index_code = args.index or settings.default_index_code
    storage = ForeignFlowStorage(settings.db_path)
    auth_client = NeoAuthClient(
        username=settings.username,
        password=settings.password,
        auth_url=settings.auth_url,
    )
    rest_client = NeoRestClient(
        auth_client=auth_client,
        base_url=settings.base_url,
        x_device=settings.x_device,
        x_devicetype=settings.x_devicetype,
        requests_per_second=settings.requests_per_second,
        api_log_callback=storage.log_api_call,
    )

    try:
        symbols = collect_rest_once(rest_client, storage, index_code)
    except (NeoAuthError, NeoApiError) as exc:
        logger.error("Thu thap REST that bai: %s", exc)
        return 1

    if args.once:
        return 0

    def handle_ws_message(payload: dict[str, Any]) -> None:
        if "symbol" in payload and "foreignBuyValue" in payload:
            rec = normalize_stock_record(
                payload, source="WS", index_code=index_code
            )
            if rec is not None:
                storage.save_stock_snapshots([rec])
        elif "indexCode" in payload and "indexValue" in payload:
            mkt = normalize_market_info(payload)
            if mkt is not None:
                storage.save_market_info(mkt)

    def handle_ws_status(status: str, detail: str) -> None:
        storage.log_api_call(
            {
                "source": "WS",
                "endpoint": "/stock-stream/broker",
                "http_status": None,
                "success": status == "CONNECTED",
                "latency_ms": 0.0,
                "record_count": 0,
                "error_message": f"{status}: {detail}" if status != "CONNECTED" else "",
            }
        )

    ws_client = NeoMarketStreamClient(
        auth_client=auth_client,
        ws_url=settings.ws_url,
        stock_symbols=symbols[:30],
        market_indices=["VNINDEX", "VN30"],
        markets=["HOSE", "HNX"],
        on_message_callback=handle_ws_message,
        on_status_callback=handle_ws_status,
    )
    ws_client.start_background()

    stop_requested = False

    def _shutdown(signum: int, frame: Any) -> None:
        nonlocal stop_requested
        logger.info("Dang dung bo thu thap (signal=%s)...", signum)
        stop_requested = True
        ws_client.stop()

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    logger.info(
        "Dang chay REST poll (%ss) + WebSocket stream cho %s ma. Nhan Ctrl+C de dung.",
        settings.poll_interval_seconds,
        len(symbols[:30]),
    )

    last_poll = time.monotonic()
    while not stop_requested:
        time.sleep(1)
        if time.monotonic() - last_poll >= settings.poll_interval_seconds:
            try:
                collect_rest_once(rest_client, storage, index_code)
            except (NeoAuthError, NeoApiError) as exc:
                logger.warning("Loi REST poll dinh ky: %s", exc)
            last_poll = time.monotonic()

    return 0


if __name__ == "__main__":
    sys.exit(main())
