"""Monta superfícies A2UI a partir dos dados das ferramentas.

O modelo não escreve esta JSON. A mensagem só é devolvida depois de validar
contra o catálogo `graham://a2ui/v1`.
"""

import logging
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

from src.mcp_server.resources import A2UI_V1, a2ui_catalog

logger = logging.getLogger("uvicorn.error")

# O mesmo texto da legenda do gráfico em chart.js, com o período e o que faltou.
_CAPTION = "Retorno acumulado, com proventos"

_PERIODS = {
    "1mo": "em 1 mês",
    "3mo": "em 3 meses",
    "6mo": "em 6 meses",
    "ytd": "desde o início do ano",
    "1y": "em 1 ano",
    "2y": "em 2 anos",
    "5y": "em 5 anos",
    "10y": "em 10 anos",
    "max": "no histórico máximo",
}


def _validator(catalog: dict[str, Any], ref: str) -> Draft202012Validator:
    return Draft202012Validator(
        {
            "$id": catalog["$id"],
            "$ref": ref,
            "components": catalog["components"],
            "$defs": catalog["$defs"],
        }
    )


def _iso_date(value: str) -> str:
    """AAAA-MM-DD vira DD/MM/AAAA. Outro texto volta como chegou."""
    parts = value.split("-")
    if len(parts) == 3 and all(part.isdigit() for part in parts):
        year, month, day = parts
        return f"{day}/{month}/{year}"
    return value


def _caption(content: dict[str, Any] | None) -> str:
    """Período pedido e ativos sem histórico, quando o conteúdo da ferramenta os traz."""
    text = _CAPTION
    if not isinstance(content, dict):
        return text
    requested = content.get("requested")
    if isinstance(requested, dict):
        start = requested.get("start_date")
        period = requested.get("period")
        if isinstance(start, str) and start:
            text += f", desde {_iso_date(start)}"
        elif isinstance(period, str) and period in _PERIODS:
            text += f", {_PERIODS[period]}"
    unavailable = content.get("unavailable")
    if isinstance(unavailable, list):
        names = [item for item in unavailable if isinstance(item, str) and item]
        if names:
            text += f". Sem histórico para {', '.join(names)}"
    return text


def _chart_series(artifact: dict[str, Any] | None) -> list[dict[str, Any]] | None:
    """A lista do artifact, se houver ao menos um ativo (o índice sozinho não desenha)."""
    if not isinstance(artifact, dict):
        return None
    series = artifact.get("series")
    if not isinstance(series, list) or not series or not all(isinstance(item, dict) for item in series):
        return None
    if not any(item.get("is_index") is False for item in series):
        return None
    return [{**item} for item in series]


def _accepts(validator: Draft202012Validator, instance: Any) -> bool:
    try:
        validator.validate(instance)
    except ValidationError as error:
        logger.warning("superfície de desempenho recusada: %s", error.message)
        return False
    return True


def performance_surface(
    artifact: dict[str, Any] | None,
    content: dict[str, Any] | None = None,
    *,
    surface_id: str = "desempenho",
) -> dict[str, Any] | None:
    """A `createSurface` v1.0 do gráfico de desempenho, ou nada se o catálogo recusar.

    `artifact` é o par `{series: [{ticker, label, is_index, points}]}` que
    `desempenho` devolve à interface. `content` é o texto da ferramenta: dele
    saem o período e os ativos sem histórico, só para a legenda.
    """
    series = _chart_series(artifact)
    if series is None:
        return None

    catalog = a2ui_catalog()
    series_validator = _validator(catalog, "#/$defs/PerformanceSeries")
    if not all(_accepts(series_validator, item) for item in series):
        return None

    components = [
        {"id": "root", "component": "Column", "children": ["caption", "chart"]},
        {"id": "caption", "component": "Text", "text": _caption(content), "variant": "caption"},
        {"id": "chart", "component": "PerformanceChart", "data": {"@path": "/series"}},
    ]
    for component in components:
        name = component["component"]
        if name not in catalog["components"]:
            return None
        if not _accepts(_validator(catalog, f"#/components/{name}"), component):
            return None

    return {
        "version": "1.0",
        "createSurface": {
            "surfaceId": surface_id or "desempenho",
            "catalogId": A2UI_V1,
            "dataModel": {"series": series},
            "components": components,
        },
    }
