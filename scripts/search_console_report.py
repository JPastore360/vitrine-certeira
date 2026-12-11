#!/usr/bin/env python3
"""Collect aggregate Google Search Console performance metrics.

Private credentials are read only from environment variables. The resulting
JSON contains aggregate daily metrics and counts, not individual search terms.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "seo-metrics.json"
SCOPE = "https://www.googleapis.com/auth/webmasters.readonly"
API_ROOT = "https://www.googleapis.com/webmasters/v3"
TIMEZONE = ZoneInfo("America/Sao_Paulo")
ROW_LIMIT = 1000


def required_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(
            f"Variável/Secret ausente: {name}. Consulte docs/seo-bot-google-setup.md."
        )
    return value


def request_json(session: AuthorizedSession, method: str, url: str, body: dict | None = None) -> dict:
    response = session.request(method, url, json=body, timeout=45)
    if not response.ok:
        detail = response.text[:1200]
        raise RuntimeError(f"Google Search Console API respondeu HTTP {response.status_code}: {detail}")
    if not response.content:
        return {}
    try:
        return response.json()
    except ValueError as exc:
        raise RuntimeError("A API do Search Console retornou JSON inválido.") from exc


def query_search_analytics(
    session: AuthorizedSession,
    site_url: str,
    start_date: str,
    end_date: str,
    dimensions: list[str] | None = None,
) -> list[dict]:
    encoded_site = quote(site_url, safe="")
    url = f"{API_ROOT}/sites/{encoded_site}/searchAnalytics/query"
    body = {
        "startDate": start_date,
        "endDate": end_date,
        "type": "web",
        "dataState": "final",
        "rowLimit": ROW_LIMIT,
        "startRow": 0,
    }
    if dimensions:
        body["dimensions"] = dimensions
    payload = request_json(session, "POST", url, body)
    rows = payload.get("rows", [])
    if not isinstance(rows, list):
        raise RuntimeError("Resposta inesperada da consulta Search Analytics.")
    return rows


def metric_row(rows: list[dict]) -> dict:
    row = rows[0] if rows else {}
    return {
        "clicks": round(float(row.get("clicks", 0) or 0), 2),
        "impressions": round(float(row.get("impressions", 0) or 0), 2),
        "ctr": round(float(row.get("ctr", 0) or 0), 6),
        "position": round(float(row["position"]), 2) if row.get("position") is not None else None,
    }


def main() -> int:
    service_json = required_env("GSC_SERVICE_ACCOUNT_JSON")
    site_url = required_env("GSC_SITE_URL")

    try:
        service_info = json.loads(service_json)
    except json.JSONDecodeError as exc:
        raise RuntimeError("GSC_SERVICE_ACCOUNT_JSON não contém um JSON de conta de serviço válido.") from exc

    credentials = service_account.Credentials.from_service_account_info(
        service_info, scopes=[SCOPE]
    )
    session = AuthorizedSession(credentials)

    sites = request_json(session, "GET", f"{API_ROOT}/sites")
    entries = sites.get("siteEntry", [])
    selected = next((entry for entry in entries if entry.get("siteUrl") == site_url), None)
    if not selected:
        available = ", ".join(entry.get("siteUrl", "") for entry in entries) or "(nenhuma propriedade visível)"
        raise RuntimeError(
            f"A propriedade '{site_url}' não foi encontrada na conta de serviço. "
            f"Propriedades visíveis: {available}. Confira GSC_SITE_URL e a permissão no Search Console."
        )

    permission = selected.get("permissionLevel", "")
    if permission not in {"siteOwner", "siteFullUser", "siteRestrictedUser"}:
        raise RuntimeError(
            f"A conta de serviço não possui permissão de leitura suficiente para {site_url} "
            f"(permissão recebida: {permission or 'desconhecida'})."
        )

    # Search Console data is not always complete for the most recent days.
    # A three-day buffer avoids treating partial recent data as a full daily result.
    today = datetime.now(TIMEZONE).date()
    end = today - timedelta(days=3)
    start = end - timedelta(days=27)
    start_date, end_date = start.isoformat(), end.isoformat()

    total_rows = query_search_analytics(session, site_url, start_date, end_date)
    daily_rows = query_search_analytics(session, site_url, start_date, end_date, ["date"])
    query_rows = query_search_analytics(session, site_url, start_date, end_date, ["query"])
    page_rows = query_search_analytics(session, site_url, start_date, end_date, ["page"])

    daily = []
    for row in daily_rows:
        keys = row.get("keys") or []
        if not keys:
            continue
        daily.append({
            "date": keys[0],
            "clicks": round(float(row.get("clicks", 0) or 0), 2),
            "impressions": round(float(row.get("impressions", 0) or 0), 2),
            "ctr": round(float(row.get("ctr", 0) or 0), 6),
            "position": round(float(row["position"]), 2) if row.get("position") is not None else None,
        })

    previous = {"history": []}
    if OUTPUT.is_file():
        try:
            previous = json.loads(OUTPUT.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            previous = {"history": []}

    history_by_date = {
        item.get("date"): item
        for item in previous.get("history", [])
        if isinstance(item, dict) and item.get("date")
    }
    history_by_date.update({item["date"]: item for item in daily})
    history = [history_by_date[key] for key in sorted(history_by_date)][-90:]

    report = {
        "source": "Google Search Console Search Analytics API",
        "property": site_url,
        "permission": permission,
        "generated_at": datetime.now(TIMEZONE).isoformat(),
        "period": {"start_date": start_date, "end_date": end_date},
        "metrics_28d": metric_row(total_rows),
        "daily_rows_returned": len(daily_rows),
        "query_rows_sampled": len(query_rows),
        "page_rows_sampled": len(page_rows),
        "history": history,
        "privacy": "Aggregate metrics only. Individual search queries and page URLs are not stored.",
    }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    metrics = report["metrics_28d"]
    summary = (
        "## Google Search Console — Vitrine Certeira\n\n"
        f"- Propriedade: **{site_url}**\n"
        f"- Período: **{start_date} a {end_date}**\n"
        f"- Cliques: **{metrics['clicks']:,.0f}**\n"
        f"- Impressões: **{metrics['impressions']:,.0f}**\n"
        f"- CTR: **{metrics['ctr'] * 100:.2f}%**\n"
        f"- Posição média: **{metrics['position'] if metrics['position'] is not None else 'sem dados'}**\n"
        f"- Linhas diárias: **{len(daily_rows)}**; consultas agregadas amostradas: **{len(query_rows)}**; páginas agregadas amostradas: **{len(page_rows)}**\n"
        "- O relatório salvo contém apenas métricas agregadas; não registra termos de pesquisa individuais.\n"
    )
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as handle:
            handle.write(summary)

    print("Relatório agregado do Search Console atualizado com sucesso.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERRO Search Console: {exc}", file=sys.stderr)
        raise SystemExit(1)
