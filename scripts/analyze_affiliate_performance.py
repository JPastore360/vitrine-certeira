#!/usr/bin/env python3
"""Gera um painel LOCAL e privado de vendas e comissões de afiliados.

O script não acessa contas nem envia dados para serviços externos. Ele lê um CSV
normalizado com dados exportados dos portais oficiais e grava os relatórios em
reports/private (pasta ignorada pelo Git).
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
import unicodedata
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data" / "private" / "affiliate-performance.csv"
DEFAULT_OUTPUT = ROOT / "reports" / "private"

ALIASES = {
    "period_start": {"period_start", "inicio_periodo", "data_inicio", "start_date"},
    "period_end": {"period_end", "fim_periodo", "data_fim", "end_date"},
    "marketplace": {"marketplace", "loja", "plataforma"},
    "tracking_id": {"tracking_id", "trackingid", "id_rastreamento", "etiqueta_ml"},
    "sub_id": {"sub_id", "subid", "subid_1", "sub_id_1", "sub_id_2", "sub_id_3"},
    "channel": {"channel", "canal", "origem", "canal_origem"},
    "campaign": {"campaign", "campanha", "nome_campanha"},
    "product_id": {"product_id", "id_produto", "item_id", "sku"},
    "product_name": {"product_name", "nome_produto", "produto", "product", "item_name"},
    "category": {"category", "categoria"},
    "clicks": {"clicks", "cliques", "total_clicks"},
    "orders": {"orders", "pedidos", "quantidade_pedidos"},
    "items_sold": {"items_sold", "itens_vendidos", "unidades_vendidas", "items_shipped"},
    "gross_sales_brl": {"gross_sales_brl", "vendas_br", "valor_vendas", "valor_pedido", "revenue"},
    "commission_estimated_brl": {"commission_estimated_brl", "comissao_estimada_br", "comissao_estimada", "estimated_commission"},
    "commission_confirmed_brl": {"commission_confirmed_brl", "comissao_confirmada_br", "comissao_confirmada", "commission_income", "earnings"},
    "cancelled_orders": {"cancelled_orders", "pedidos_cancelados", "cancelamentos", "cancelled"},
}

TEXT_FIELDS = ("period_start", "period_end", "marketplace", "tracking_id", "sub_id",
               "channel", "campaign", "product_id", "product_name", "category")
COUNT_FIELDS = ("clicks", "orders", "items_sold", "cancelled_orders")
MONEY_FIELDS = ("gross_sales_brl", "commission_estimated_brl", "commission_confirmed_brl")
METRIC_FIELDS = COUNT_FIELDS + MONEY_FIELDS
GROUP_FIELDS = ("marketplace", "tracking_id", "sub_id", "channel", "campaign",
                "product_id", "product_name", "category")


def normalize_header(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.strip().lower())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", "_", value).strip("_")


def parse_number(value: Any, *, money: bool = False) -> Decimal:
    """Aceita 1234.56, 1.234,56 e R$ 1.234,56."""
    raw = str(value or "").strip()
    if not raw:
        return Decimal("0")
    negative = raw.startswith("(") and raw.endswith(")")
    raw = raw.strip("()").replace("R$", "").replace(" ", "")
    raw = re.sub(r"[^0-9,.\-]", "", raw)
    if not raw:
        return Decimal("0")

    if "," in raw and "." in raw:
        if raw.rfind(",") > raw.rfind("."):
            raw = raw.replace(".", "").replace(",", ".")
        else:
            raw = raw.replace(",", "")
    elif "," in raw:
        raw = raw.replace(".", "").replace(",", ".")
    elif raw.count(".") == 1:
        left, right = raw.split(".")
        if len(right) == 3 and left.lstrip("-").isdigit() and right.isdigit():
            raw = left + right

    try:
        number = Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError(f"número inválido: {value!r}") from exc
    if negative:
        number = -number
    if number < 0:
        raise ValueError("métricas não podem ser negativas")
    return number


def decimal_text(value: Decimal) -> str:
    return str(value.quantize(Decimal("0.01")))


def money_text(value: Decimal) -> str:
    rendered = f"{value:,.2f}"
    rendered = rendered.replace(",", "X").replace(".", ",").replace("X", ".")
    return "R$ " + rendered


def discover_columns(fieldnames: list[str]) -> dict[str, str]:
    normalized = {normalize_header(name): name for name in fieldnames if name}
    mapping: dict[str, str] = {}
    for canonical, aliases in ALIASES.items():
        for alias in aliases:
            key = normalize_header(alias)
            if key in normalized:
                mapping[canonical] = normalized[key]
                break
    return mapping


def read_csv_rows(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        sample = handle.read(4096)
        handle.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
            if sample.count(";") > sample.count(","):
                dialect.delimiter = ";"
        reader = csv.DictReader(handle, dialect=dialect)
        if not reader.fieldnames:
            raise ValueError(f"{path}: CSV sem cabeçalho.")
        columns = discover_columns(reader.fieldnames)
        missing = [field for field in ("marketplace", "period_start", "period_end") if field not in columns]
        if missing:
            raise ValueError(
                f"{path}: faltam colunas obrigatórias: {', '.join(missing)}. "
                "Use templates/affiliate-performance-template.csv."
            )

        output = []
        for line_number, source in enumerate(reader, start=2):
            if not source or not any(str(value or "").strip() for value in source.values()):
                continue
            row: dict[str, Any] = {field: "" for field in TEXT_FIELDS}
            for field in TEXT_FIELDS:
                if field in columns:
                    row[field] = str(source.get(columns[field]) or "").strip()
            if not row["marketplace"]:
                raise ValueError(f"{path}, linha {line_number}: marketplace vazio.")
            if not row["period_start"] or not row["period_end"]:
                raise ValueError(f"{path}, linha {line_number}: período incompleto.")

            for field in METRIC_FIELDS:
                value = parse_number(source.get(columns[field], "") if field in columns else "", money=field in MONEY_FIELDS)
                if field in COUNT_FIELDS and value != value.to_integral_value():
                    raise ValueError(f"{path}, linha {line_number}: {field} deve ser inteiro.")
                row[field] = int(value) if field in COUNT_FIELDS else value
            row["marketplace"] = row["marketplace"].strip()
            row["period_start"] = row["period_start"].strip()
            row["period_end"] = row["period_end"].strip()
            output.append(row)
    return output


def aggregate_rows(rows: list[dict[str, Any]], min_clicks: int = 20) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, ...], dict[str, Any]] = {}
    for row in rows:
        key = tuple(str(row.get(field) or "").strip() for field in GROUP_FIELDS)
        if key not in grouped:
            grouped[key] = {field: row.get(field, "") for field in GROUP_FIELDS}
            grouped[key].update({field: 0 for field in COUNT_FIELDS})
            grouped[key].update({field: Decimal("0") for field in MONEY_FIELDS})
            grouped[key]["period_start"] = row["period_start"]
            grouped[key]["period_end"] = row["period_end"]
        target = grouped[key]
        target["period_start"] = min(target["period_start"], row["period_start"])
        target["period_end"] = max(target["period_end"], row["period_end"])
        for field in COUNT_FIELDS:
            target[field] += int(row[field])
        for field in MONEY_FIELDS:
            target[field] += row[field]

    results = []
    for item in grouped.values():
        clicks = int(item["clicks"])
        orders = int(item["orders"])
        canceled = int(item["cancelled_orders"])
        confirmed = item["commission_confirmed_brl"]
        estimated = item["commission_estimated_brl"]
        usable_commission = confirmed if confirmed > 0 else estimated
        conversion = (orders / clicks) if clicks else 0.0
        commission_per_100 = (usable_commission * 100 / clicks) if clicks else Decimal("0")
        cancellation_rate = canceled / (orders + canceled) if (orders + canceled) else 0.0

        if cancellation_rate >= 0.20 and canceled:
            recommendation = "Investigar cancelamentos/devoluções"
        elif clicks < min_clicks:
            recommendation = "Amostra insuficiente: coletar mais dados"
        elif confirmed > 0:
            recommendation = "Priorizar divulgação: comissão confirmada"
        elif estimated > 0 or orders > 0:
            recommendation = "Acompanhar validação da comissão"
        elif clicks >= min_clicks:
            recommendation = "Revisar oferta, preço, imagem e chamada"
        else:
            recommendation = "Acompanhar"
        priority_rank = {
            "Priorizar divulgação: comissão confirmada": 0,
            "Acompanhar validação da comissão": 1,
            "Amostra insuficiente: coletar mais dados": 2,
            "Revisar oferta, preço, imagem e chamada": 3,
            "Acompanhar": 3,
            "Investigar cancelamentos/devoluções": 4,
        }.get(recommendation, 5)
        ranking_commission = confirmed if confirmed > 0 else estimated
        ranking_commission_per_100 = (
            ranking_commission * 100 / clicks if clicks else Decimal("0")
        )
        item.update({
            "conversion_rate": conversion,
            "cancellation_rate": cancellation_rate,
            "commission_used_brl": usable_commission,
            "commission_basis": "confirmada" if confirmed > 0 else ("estimada" if estimated > 0 else "sem comissão"),
            "commission_per_100_clicks_brl": commission_per_100,
            "priority_rank": priority_rank,
            "ranking_commission_per_100_clicks_brl": ranking_commission_per_100,
            "recommendation": recommendation,
        })
        results.append(item)

    # Confirmed earnings always outrank provisional estimates. Cancellation risk
    # is deliberately last, even when the raw estimated commission looks high.
    return sorted(
        results,
        key=lambda item: (
            item["priority_rank"],
            item["ranking_commission_per_100_clicks_brl"],
            item["conversion_rate"],
            item["orders"],
            item["clicks"],
        ),
        reverse=False,
    )


def build_summary(rows: list[dict[str, Any]], grouped: list[dict[str, Any]]) -> dict[str, Any]:
    clicks = sum(int(row["clicks"]) for row in rows)
    orders = sum(int(row["orders"]) for row in rows)
    items = sum(int(row["items_sold"]) for row in rows)
    cancellations = sum(int(row["cancelled_orders"]) for row in rows)
    gross = sum((row["gross_sales_brl"] for row in rows), Decimal("0"))
    estimated = sum((row["commission_estimated_brl"] for row in rows), Decimal("0"))
    confirmed = sum((row["commission_confirmed_brl"] for row in rows), Decimal("0"))
    return {
        "rows_imported": len(rows),
        "products_or_campaigns": len(grouped),
        "clicks": clicks,
        "orders": orders,
        "items_sold": items,
        "conversion_rate": (orders / clicks) if clicks else 0.0,
        "gross_sales_brl": decimal_text(gross),
        "commission_estimated_brl": decimal_text(estimated),
        "commission_confirmed_brl": decimal_text(confirmed),
        "cancelled_orders": cancellations,
        "commission_per_click_confirmed_brl": decimal_text(confirmed / clicks if clicks else Decimal("0")),
    }


def html_report(summary: dict[str, Any], grouped: list[dict[str, Any]], period: str) -> str:
    cards = [
        ("Cliques afiliados", f"{summary['clicks']:,}".replace(",", ".")),
        ("Pedidos", f"{summary['orders']:,}".replace(",", ".")),
        ("Conversão", f"{summary['conversion_rate']:.2%}".replace(".", ",")),
        ("Vendas atribuídas", money_text(Decimal(summary["gross_sales_brl"]))),
        ("Comissão estimada", money_text(Decimal(summary["commission_estimated_brl"]))),
        ("Comissão confirmada", money_text(Decimal(summary["commission_confirmed_brl"]))),
    ]
    card_html = "".join(
        f'<div class="metric"><span>{html.escape(label)}</span><strong>{html.escape(value)}</strong></div>'
        for label, value in cards
    )
    rows_html = []
    for item in grouped:
        name = item["product_name"] or item["campaign"] or item["sub_id"] or item["tracking_id"] or "Sem identificação"
        detail = " • ".join(part for part in [item["marketplace"], item["channel"], item["category"]] if part)
        rows_html.append(
            "<tr>"
            f"<td><b>{html.escape(name)}</b><small>{html.escape(detail)}</small></td>"
            f"<td>{item['clicks']}</td><td>{item['orders']}</td>"
            f"<td>{item['conversion_rate']:.2%}</td>"
            f"<td>{html.escape(money_text(item['commission_used_brl']))}"
            f"<small>{html.escape(item['commission_basis'])}</small></td>"
            f"<td>{html.escape(money_text(item['commission_per_100_clicks_brl']))}</td>"
            f"<td>{html.escape(item['recommendation'])}</td>"
            "</tr>"
        )
    table_rows = "".join(rows_html) or '<tr><td colspan="7">Nenhum registro encontrado.</td></tr>'
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Vitrine Certeira — Painel privado de conversões</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#101012;color:#f3f3f3;font:15px Inter,system-ui,Arial}}
main{{max-width:1400px;margin:auto;padding:28px}}h1{{margin:0 0 8px}}.muted{{color:#aaa}}
.metrics{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:25px 0}}
.metric{{background:#1b1b1e;border:1px solid #343438;border-radius:14px;padding:18px}}.metric span{{display:block;color:#aaa;font-size:12px}}
.metric strong{{display:block;font-size:24px;margin-top:8px;color:#ff9b2e}}
.panel{{border:1px solid #343438;border-radius:14px;overflow:auto;background:#1b1b1e}}
table{{border-collapse:collapse;width:100%;min-width:950px}}th,td{{padding:13px;text-align:left;border-bottom:1px solid #343438;font-size:13px}}
th{{background:#242427;color:#ffb04c;position:sticky;top:0}}td small{{display:block;color:#999;margin-top:4px}}
.notice{{margin:18px 0;padding:14px;border-left:3px solid #ff9b2e;background:#211a13;color:#ddd;line-height:1.5}}
@media(max-width:700px){{main{{padding:18px}}.metrics{{grid-template-columns:repeat(2,minmax(0,1fr))}}.metric strong{{font-size:18px}}}}
</style></head><body><main>
<h1>Vitrine Certeira — conversões e comissões</h1>
<p class="muted">Relatório privado • Período: {html.escape(period)}</p>
<div class="metrics">{card_html}</div>
<div class="notice">A comissão confirmada é a referência para priorização. A comissão estimada ainda pode mudar por validação, cancelamento ou devolução. O painel não envia dados para o site público.</div>
<div class="panel"><table><thead><tr><th>Produto / campanha</th><th>Cliques</th><th>Pedidos</th><th>Conversão</th><th>Comissão usada</th><th>Comissão / 100 cliques</th><th>Próxima ação</th></tr></thead>
<tbody>{table_rows}</tbody></table></div>
<p class="muted">Registros importados: {summary['rows_imported']} • Produtos/campanhas: {summary['products_or_campaigns']}</p>
</main></body></html>"""


def export_report(rows: list[dict[str, Any]], output_dir: Path, min_clicks: int) -> dict[str, Path]:
    if not rows:
        raise ValueError("O CSV não contém linhas de dados.")
    grouped = aggregate_rows(rows, min_clicks)
    summary = build_summary(rows, grouped)
    dates = [r["period_start"] for r in rows] + [r["period_end"] for r in rows]
    period = f"{min(dates)} a {max(dates)}"

    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "affiliate-performance.json"
    csv_path = output_dir / "affiliate-recommendations.csv"
    html_path = output_dir / "affiliate-performance.html"

    payload = {
        "report": "Vitrine Certeira — desempenho de afiliados",
        "period": period,
        "minimum_clicks_for_decision": min_clicks,
        "summary": summary,
        "recommendations": [
            {
                **{field: (decimal_text(value) if isinstance(value, Decimal) else value)
                   for field, value in item.items()},
                "conversion_rate": round(item["conversion_rate"], 6),
                "cancellation_rate": round(item["cancellation_rate"], 6),
                "commission_per_100_clicks_brl": decimal_text(item["commission_per_100_clicks_brl"]),
                "priority_rank": item["priority_rank"],
                "ranking_commission_per_100_clicks_brl": decimal_text(item["ranking_commission_per_100_clicks_brl"]),
            }
            for item in grouped
        ],
        "note": "Dados importados manualmente; use períodos equivalentes para comparar cliques e pedidos.",
    }
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    html_path.write_text(html_report(summary, grouped, period), encoding="utf-8")

    columns = list(GROUP_FIELDS) + [
        "period_start", "period_end", "clicks", "orders", "conversion_rate", "items_sold",
        "gross_sales_brl", "commission_basis", "commission_used_brl",
        "commission_per_100_clicks_brl", "priority_rank", "ranking_commission_per_100_clicks_brl",
        "cancelled_orders", "cancellation_rate", "recommendation",
    ]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for item in grouped:
            exported = dict(item)
            exported["conversion_rate"] = f"{item['conversion_rate']:.6f}"
            exported["cancellation_rate"] = f"{item['cancellation_rate']:.6f}"
            exported["commission_used_brl"] = decimal_text(item["commission_used_brl"])
            exported["commission_per_100_clicks_brl"] = decimal_text(item["commission_per_100_clicks_brl"])
            exported["ranking_commission_per_100_clicks_brl"] = decimal_text(item["ranking_commission_per_100_clicks_brl"])
            exported["gross_sales_brl"] = decimal_text(item["gross_sales_brl"])
            writer.writerow(exported)

    return {"json": json_path, "csv": csv_path, "html": html_path, "summary": summary}


def main() -> int:
    parser = argparse.ArgumentParser(description="Analisa vendas e comissões de afiliados da Vitrine Certeira.")
    parser.add_argument("--input", action="append", type=Path, help="CSV normalizado. Pode ser repetido.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--min-clicks", type=int, default=20,
                        help="Cliques mínimos antes de sugerir otimização (padrão: 20).")
    args = parser.parse_args()

    inputs = args.input or [DEFAULT_INPUT]
    try:
        if args.min_clicks < 1:
            raise ValueError("--min-clicks precisa ser maior que zero.")
        rows: list[dict[str, Any]] = []
        for path in inputs:
            rows.extend(read_csv_rows(path))
        result = export_report(rows, args.output_dir, args.min_clicks)
    except (OSError, ValueError) as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 2

    print("Painel privado gerado com sucesso.")
    print(f"Cliques: {result['summary']['clicks']} | Pedidos: {result['summary']['orders']}")
    print(f"Conversão: {result['summary']['conversion_rate']:.2%}")
    print(f"Comissão estimada: {money_text(Decimal(result['summary']['commission_estimated_brl']))}")
    print(f"Comissão confirmada: {money_text(Decimal(result['summary']['commission_confirmed_brl']))}")
    print(f"HTML: {result['html']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
