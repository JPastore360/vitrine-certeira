#!/usr/bin/env python3
"""Read-only Google Search Console performance report for Vitrine Certeira.

Required GitHub Actions secrets:
  GOOGLE_CLIENT_ID
  GOOGLE_CLIENT_SECRET
  GOOGLE_REFRESH_TOKEN

Optional repository variable:
  GOOGLE_SEARCH_CONSOLE_SITE_URL (defaults to https://vitrinecerteira.com.br/)

The script only reads Search Console data. It does not submit URLs or change
Search Console properties.
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

TOKEN_URL = "https://oauth2.googleapis.com/token"
API_ROOT = "https://www.googleapis.com/webmasters/v3"
DEFAULT_SITE_URL = "https://vitrinecerteira.com.br/"
SCOPE = "https://www.googleapis.com/auth/webmasters.readonly"


def request_json(request: Request, attempts: int = 3) -> dict:
    last_error = None
    for attempt in range(attempts):
        try:
            with urlopen(request, timeout=40) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            last_error = f"HTTP {exc.code}: {body[:600]}"
            if exc.code not in (429, 500, 502, 503, 504) or attempt == attempts - 1:
                raise RuntimeError(last_error) from exc
        except URLError as exc:
            last_error = str(exc.reason)
            if attempt == attempts - 1:
                raise RuntimeError(last_error) from exc
        time.sleep(2 ** attempt)
    raise RuntimeError(last_error or "Falha de comunicação sem detalhes.")


def access_token_from_refresh(client_id: str, client_secret: str, refresh_token: str) -> str:
    body = urlencode({
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }).encode("utf-8")
    request = Request(
        TOKEN_URL,
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    payload = request_json(request)
    token = str(payload.get("access_token") or "")
    if not token:
        raise RuntimeError("O Google não retornou access_token. Revise o OAuth e o refresh token.")
    return token


def api_get(access_token: str, url: str) -> dict:
    return request_json(Request(
        url,
        headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json"},
        method="GET",
    ))


def api_query(access_token: str, site_url: str, body: dict) -> dict:
    encoded_site = quote(site_url, safe="")
    url = f"{API_ROOT}/sites/{encoded_site}/searchAnalytics/query"
    request = Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    return request_json(request)


def report_dates() -> tuple[str, str]:
    # Search Analytics dates are interpreted in Pacific Time by Google.
    today_pt = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    end_date = today_pt - timedelta(days=3)  # Allow time for final data processing.
    start_date = end_date - timedelta(days=27)
    return start_date.isoformat(), end_date.isoformat()


def build_table(title: str, rows: list[dict], label: str) -> str:
    if not rows:
        return f"### {title}\n\nNenhuma linha retornada para este período.\n"
    lines = [
        f"### {title}",
        "",
        f"| {label} | Cliques | Impressões | CTR | Posição média |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in rows[:10]:
        keys = row.get("keys") or [""]
        name = str(keys[0]).replace("|", "\\|")
        clicks = float(row.get("clicks") or 0)
        impressions = float(row.get("impressions") or 0)
        ctr = float(row.get("ctr") or 0) * 100
        position = float(row.get("position") or 0)
        lines.append(f"| {name} | {clicks:.0f} | {impressions:.0f} | {ctr:.2f}% | {position:.1f} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    client_id = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()
    refresh_token = os.environ.get("GOOGLE_REFRESH_TOKEN", "").strip()
    site_url = os.environ.get("GOOGLE_SEARCH_CONSOLE_SITE_URL", DEFAULT_SITE_URL).strip()

    if not all((client_id, client_secret, refresh_token)):
        message = (
            "Search Console ainda não conectado. Adicione os GitHub Secrets "
            "GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET e GOOGLE_REFRESH_TOKEN "
            "para ativar o relatório automático. Nenhum dado foi consultado."
        )
        print(message)
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a", encoding="utf-8") as handle:
                handle.write("## Google Search Console\n\n" + message + "\n")
        return 0

    try:
        token = access_token_from_refresh(client_id, client_secret, refresh_token)
        sites_payload = api_get(token, f"{API_ROOT}/sites")
        sites = sites_payload.get("siteEntry") or []
        available = {str(item.get("siteUrl")): item for item in sites}
        if site_url not in available:
            options = ", ".join(sorted(available)) or "nenhuma propriedade disponível"
            raise RuntimeError(
                f"A propriedade '{site_url}' não está acessível neste OAuth. "
                f"Propriedades encontradas: {options}. "
                "Ajuste GOOGLE_SEARCH_CONSOLE_SITE_URL ou conceda acesso no Search Console."
            )

        start_date, end_date = report_dates()
        base = {
            "startDate": start_date,
            "endDate": end_date,
            "type": "web",
            "rowLimit": 25,
        }
        totals = api_query(token, site_url, base)
        top_queries = api_query(token, site_url, {**base, "dimensions": ["query"]})
        top_pages = api_query(token, site_url, {
            **base,
            "dimensions": ["page"],
            "aggregationType": "byPage",
        })

        total_row = (totals.get("rows") or [{}])[0]
        clicks = float(total_row.get("clicks") or 0)
        impressions = float(total_row.get("impressions") or 0)
        ctr = float(total_row.get("ctr") or 0) * 100
        position = float(total_row.get("position") or 0)

        lines = [
            "## Google Search Console — Vitrine Certeira",
            "",
            f"Período: **{start_date} a {end_date}** (datas interpretadas no fuso do Pacífico pelo Google).",
            f"Propriedade: **{site_url}** — permissão: **{available[site_url].get('permissionLevel', 'não informada')}**.",
            "",
            "| Cliques | Impressões | CTR média | Posição média |",
            "|---:|---:|---:|---:|",
            f"| {clicks:.0f} | {impressions:.0f} | {ctr:.2f}% | {position:.1f} |",
            "",
            build_table("Principais consultas", top_queries.get("rows") or [], "Consulta"),
            "",
            build_table("Principais páginas", top_pages.get("rows") or [], "Página"),
            "",
            "_Relatório somente leitura. A API pode retornar apenas as principais linhas disponíveis; não representa necessariamente todos os dados da propriedade._",
        ]
        report = "\n".join(lines)
        print(report)
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a", encoding="utf-8") as handle:
                handle.write(report + "\n")
        return 0
    except Exception as exc:
        message = f"Falha no relatório Search Console: {exc}"
        print(message, file=sys.stderr)
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a", encoding="utf-8") as handle:
                handle.write("## Google Search Console — erro\n\n" + message + "\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
