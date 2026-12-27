#!/usr/bin/env python3
"""Download Shopee affiliate conversions to a local, git-ignored private report.

This script deliberately writes only under data/private (ignored by Git).
ConversionReport commissions are estimates; validated commissions are not
available from this endpoint and must never be presented as confirmed income.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import urllib.error
import urllib.request
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
ENDPOINT = "https://open-api.affiliate.shopee.com.br/graphql"
TIMEZONE = ZoneInfo("America/Sao_Paulo")
USER_AGENT = "VitrineCerteiraConversionSync/1.0"


def parse_brl(value: object) -> Decimal:
    """Safely parse API money values without float rounding."""
    raw = str(value or "").strip().replace(",", ".")
    if not raw:
        return Decimal("0")
    try:
        result = Decimal(raw)
    except InvalidOperation:
        return Decimal("0")
    return result if result.is_finite() else Decimal("0")


def money_text(value: Decimal) -> str:
    return f"{value.quantize(Decimal('0.01')):.2f}"


def date_range_timestamps(start_date: str, end_date: str) -> tuple[int, int]:
    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)
    if end < start:
        raise ValueError("A data final não pode ser anterior à data inicial.")
    start_local = datetime.combine(start, time.min, tzinfo=TIMEZONE)
    end_local = datetime.combine(end + timedelta(days=1), time.min, tzinfo=TIMEZONE)
    return int(start_local.timestamp()), int(end_local.timestamp()) - 1


def build_conversion_query(
    purchase_time_start: int,
    purchase_time_end: int,
    limit: int = 100,
    scroll_id: str | None = None,
) -> str:
    if not 1 <= limit <= 500:
        raise ValueError("O limite por página deve ficar entre 1 e 500.")
    cursor = f", scrollId: {json.dumps(scroll_id, ensure_ascii=False)}" if scroll_id else ""
    return f"""
    {{
      conversionReport(
        purchaseTimeStart: {int(purchase_time_start)},
        purchaseTimeEnd: {int(purchase_time_end)},
        limit: {int(limit)}{cursor}
      ) {{
        nodes {{
          purchaseTime
          clickTime
          conversionId
          totalCommission
          sellerCommission
          shopeeCommissionCapped
          buyerType
          device
          utmContent
          orders {{
            orderId
            orderStatus
            items {{
              itemId
              itemName
              shopName
              itemPrice
              qty
              itemTotalCommission
              attributionType
              displayItemStatus
            }}
          }}
        }}
        pageInfo {{
          limit
          hasNextPage
          scrollId
        }}
      }}
    }}
    """.strip()


def signed_graphql(app_id: str, secret: str, query: str, timeout: int = 35) -> dict:
    body = json.dumps({"query": query}, separators=(",", ":"), ensure_ascii=False)
    timestamp = str(int(datetime.now(timezone.utc).timestamp()))
    signature = hashlib.sha256(
        (app_id + timestamp + body + secret).encode("utf-8")
    ).hexdigest()
    request = urllib.request.Request(
        ENDPOINT,
        data=body.encode("utf-8"),
        headers={
            "Authorization": (
                f"SHA256 Credential={app_id}, Timestamp={timestamp}, Signature={signature}"
            ),
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"Shopee Conversion API HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Falha de conexão com a Shopee: {exc.reason}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError("A Shopee retornou uma resposta JSON inválida.") from exc

    errors = payload.get("errors")
    if errors:
        messages = [
            str(error.get("message") or "Erro GraphQL")
            for error in errors
            if isinstance(error, dict)
        ]
        raise RuntimeError("Shopee Conversion API: " + " | ".join(messages[:3]))
    return payload


def smoke_test_conversion_report(
    app_id: str,
    secret: str,
    purchase_time_start: int,
    purchase_time_end: int,
    *,
    request_fn=signed_graphql,
) -> dict:
    """Validate live authentication and response shape without storing order data."""
    query = build_conversion_query(purchase_time_start, purchase_time_end, limit=1)
    payload = request_fn(app_id, secret, query)
    connection = ((payload.get("data") or {}).get("conversionReport"))
    if not isinstance(connection, dict):
        raise RuntimeError("A Shopee não retornou data.conversionReport como objeto.")
    nodes = connection.get("nodes")
    page_info = connection.get("pageInfo")
    if not isinstance(nodes, list) or not isinstance(page_info, dict):
        raise RuntimeError("A Shopee retornou uma estrutura incompleta no ConversionReport.")
    if not isinstance(page_info.get("hasNextPage"), bool):
        raise RuntimeError("A Shopee não retornou pageInfo.hasNextPage como booleano.")
    return {
        "response_valid": True,
        "records_returned": len(nodes),
        "has_next_page": page_info["hasNextPage"],
    }


def fetch_conversion_reports(
    app_id: str,
    secret: str,
    purchase_time_start: int,
    purchase_time_end: int,
    *,
    limit: int = 100,
    max_pages: int = 100,
    request_fn=signed_graphql,
) -> tuple[list[dict], int]:
    """Fetch cursor pages immediately; Shopee scrollId cursors expire quickly."""
    if not 1 <= max_pages <= 1000:
        raise ValueError("max_pages deve ficar entre 1 e 1000.")
    records: list[dict] = []
    seen_conversion_ids: set[str] = set()
    scroll_id: str | None = None
    page_count = 0

    while page_count < max_pages:
        query = build_conversion_query(
            purchase_time_start,
            purchase_time_end,
            limit=limit,
            scroll_id=scroll_id,
        )
        payload = request_fn(app_id, secret, query)
        connection = ((payload.get("data") or {}).get("conversionReport") or {})
        nodes = connection.get("nodes") or []
        if not isinstance(nodes, list):
            raise RuntimeError("A Shopee retornou nodes inválido no Conversion Report.")

        for node in nodes:
            if not isinstance(node, dict):
                continue
            key = str(node.get("conversionId") or "")
            if key and key in seen_conversion_ids:
                continue
            if key:
                seen_conversion_ids.add(key)
            records.append(node)

        page_info = connection.get("pageInfo") or {}
        page_count += 1
        if not page_info.get("hasNextPage"):
            break
        next_cursor = page_info.get("scrollId")
        if not next_cursor:
            raise RuntimeError("A Shopee informou próxima página, mas não retornou scrollId.")
        if next_cursor == scroll_id:
            raise RuntimeError("A Shopee repetiu o scrollId; paginação interrompida para evitar loop.")
        scroll_id = str(next_cursor)
    else:
        raise RuntimeError(f"Limite de {max_pages} páginas atingido; relatório pode estar incompleto.")

    return records, page_count


def summarize_conversions(records: list[dict]) -> dict[str, Any]:
    order_status: Counter[str] = Counter()
    order_ids: set[str] = set()
    conversion_ids: set[str] = set()
    product_stats: dict[str, dict[str, Any]] = {}
    subid_stats: dict[str, dict[str, Any]] = {}
    estimated_commission = Decimal("0")
    items_sold = 0

    for record in records:
        conversion_id = str(record.get("conversionId") or "")
        if conversion_id:
            conversion_ids.add(conversion_id)
        conversion_commission = parse_brl(record.get("totalCommission"))
        estimated_commission += conversion_commission

        subid = str(record.get("utmContent") or "").strip() or "Sem SubID"
        channel = subid_stats.setdefault(
            subid,
            {"conversions": set(), "orders": set(), "estimated_commission": Decimal("0")},
        )
        channel["estimated_commission"] += conversion_commission
        if conversion_id:
            channel["conversions"].add(conversion_id)

        for order in record.get("orders") or []:
            if not isinstance(order, dict):
                continue
            order_id = str(order.get("orderId") or "")
            status = str(order.get("orderStatus") or "UNKNOWN").upper()
            if order_id:
                order_ids.add(order_id)
            order_status[status] += 1
            if order_id:
                channel["orders"].add(order_id)

            for item in order.get("items") or []:
                if not isinstance(item, dict):
                    continue
                item_id = str(item.get("itemId") or "unknown")
                item_name = str(item.get("itemName") or "Produto sem nome")
                key = item_id
                product = product_stats.setdefault(
                    key,
                    {
                        "item_id": item_id,
                        "item_name": item_name,
                        "shop_name": str(item.get("shopName") or ""),
                        "orders": set(),
                        "items_sold": 0,
                        "estimated_item_commission": Decimal("0"),
                    },
                )
                if order_id:
                    product["orders"].add(order_id)
                try:
                    qty = max(0, int(item.get("qty") or 0))
                except (TypeError, ValueError):
                    qty = 0
                product["items_sold"] += qty
                items_sold += qty
                product["estimated_item_commission"] += parse_brl(item.get("itemTotalCommission"))

    products = []
    for value in product_stats.values():
        products.append({
            "item_id": value["item_id"],
            "item_name": value["item_name"],
            "shop_name": value["shop_name"],
            "orders": len(value["orders"]),
            "items_sold": value["items_sold"],
            "estimated_item_commission_brl": money_text(value["estimated_item_commission"]),
        })
    products.sort(key=lambda value: Decimal(value["estimated_item_commission_brl"]), reverse=True)

    channels = []
    for subid, value in subid_stats.items():
        channels.append({
            "utm_content": subid,
            "conversions": len(value["conversions"]),
            "orders": len(value["orders"]),
            "estimated_commission_brl": money_text(value["estimated_commission"]),
        })
    channels.sort(key=lambda value: Decimal(value["estimated_commission_brl"]), reverse=True)

    return {
        "conversions": len(conversion_ids),
        "orders": len(order_ids),
        "items_sold": items_sold,
        "estimated_commission_brl": money_text(estimated_commission),
        "commission_status": "estimated_only",
        "order_status_counts": dict(sorted(order_status.items())),
        "by_sub_id": channels,
        "by_product": products,
        "confirmed_commission_note": (
            "ConversionReport traz comissões estimadas. Não trate esses valores como confirmados; "
            "a comissão final depende da validação/billing da Shopee."
        ),
    }


def write_private_report(
    records: list[dict],
    start_date: str,
    end_date: str,
    output_dir: Path,
    pages: int,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    summary = summarize_conversions(records)
    payload = {
        "report": "Vitrine Certeira — Shopee Conversion Report",
        "generated_at": datetime.now(TIMEZONE).isoformat(),
        "period": {"start": start_date, "end": end_date, "timezone": "America/Sao_Paulo"},
        "source": "Shopee Affiliate Open API / conversionReport",
        "pages_fetched": pages,
        "summary": summary,
        "conversions": records,
    }
    filename = f"shopee-conversions-{start_date}-to-{end_date}.json"
    destination = output_dir / filename
    destination.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return destination


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Baixa conversões e comissões estimadas da Shopee para um arquivo local privado."
    )
    parser.add_argument("--start", required=True, help="Data inicial YYYY-MM-DD (fuso de São Paulo).")
    parser.add_argument("--end", required=True, help="Data final YYYY-MM-DD (fuso de São Paulo).")
    parser.add_argument("--limit", type=int, default=100, help="Registros por página (máximo 500).")
    parser.add_argument("--max-pages", type=int, default=100, help="Máximo de páginas de cursor.")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data" / "private")
    parser.add_argument("--quiet", action="store_true", help="Não exibe métricas; útil para smoke tests em ambientes públicos.")
    parser.add_argument("--smoke-test", action="store_true", help="Valida uma resposta real da API sem baixar ou gravar dados de pedidos.")
    args = parser.parse_args()

    app_id = os.environ.get("SHOPEE_APP_ID", "").strip()
    secret = os.environ.get("SHOPEE_APP_SECRET", "").strip()
    if not app_id or not secret:
        parser.error("Configure SHOPEE_APP_ID e SHOPEE_APP_SECRET no ambiente local.")

    try:
        start_ts, end_ts = date_range_timestamps(args.start, args.end)
        if args.smoke_test:
            smoke_test_conversion_report(app_id, secret, start_ts, end_ts)
            print("Shopee Conversion API respondeu com estrutura válida; nenhum dado de pedido foi salvo.")
            return 0
        records, pages = fetch_conversion_reports(
            app_id,
            secret,
            start_ts,
            end_ts,
            limit=args.limit,
            max_pages=args.max_pages,
        )
        destination = write_private_report(records, args.start, args.end, args.output_dir, pages)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(2, f"ERRO: {exc}\\n")

    if args.quiet:
        print("Shopee Conversion API respondeu; relatório mantido somente no workspace privado.")
    else:
        summary = summarize_conversions(records)
        print("Relatório privado de conversões gerado.")
        print(f"Período: {args.start} a {args.end} | Páginas lidas: {pages}")
        print(f"Conversões: {summary['conversions']} | Pedidos únicos: {summary['orders']} | Itens: {summary['items_sold']}")
        print("Comissão exibida como estimada, nunca como comissão confirmada.")
        print(f"Arquivo privado: {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
