"""Monta superfícies A2UI a partir dos dados das ferramentas.

O modelo não escreve esta JSON. A mensagem só é devolvida depois de validar
contra o catálogo `graham://a2ui/v1`.
"""

import logging
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

from src.mcp_server.resources import A2UI_V1, a2ui_catalog
from src.server.a2ui_tables import sections_for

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
        logger.warning("superfície recusada: %s", error.message)
        return False
    return True


def _surface(
    surface_id: str,
    components: list[dict[str, Any]],
    data_model: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """A createSurface, só se cada componente passar no catálogo.

    O catálogo não tem Button. Uma ação de escrita continua no interrupt do AG-UI.
    """
    catalog = a2ui_catalog()
    for component in components:
        name = component.get("component")
        if name not in catalog["components"] or "action" in component:
            return None
        if not _accepts(_validator(catalog, f"#/components/{name}"), component):
            return None
    surface: dict[str, Any] = {
        "surfaceId": surface_id or "superficie",
        "catalogId": A2UI_V1,
        "components": components,
    }
    if data_model is not None:
        surface["dataModel"] = data_model
    return {"version": "1.0", "createSurface": surface}


def _from_sections(surface_id: str, sections: list[tuple]) -> dict[str, Any] | None:
    children = []
    components: list[dict[str, Any]] = []
    for index, section in enumerate(sections):
        component_id = f"s{index}"
        children.append(component_id)
        if section[0] == "text":
            components.append({"id": component_id, "component": "Text", "text": section[1], "variant": "body"})
        else:
            _, caption, columns, rows = section
            components.append({
                "id": component_id,
                "component": "DataTable",
                "caption": caption,
                "columns": columns,
                "rows": rows,
            })
    if not children:
        return None
    components.insert(0, {"id": "root", "component": "Column", "children": children})
    return _surface(surface_id, components)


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
    return _surface(surface_id, components, {"series": series})


def tool_surface(
    name: str | None,
    content: dict[str, Any] | None,
    artifact: dict[str, Any] | None = None,
    *,
    surface_id: str = "superficie",
) -> dict[str, Any] | None:
    """A superfície da ferramenta, ou nada se o catálogo recusar."""
    if name == "desempenho":
        return performance_surface(artifact, content, surface_id=surface_id)
    if not isinstance(content, dict):
        return None
    sections = sections_for(name or "", content)
    if not sections:
        return None
    return _from_sections(surface_id, sections)


def ticker_surface(cards: list[dict[str, Any]] | None, *, surface_id: str = "tickers") -> dict[str, Any] | None:
    """Os cartões de ticker citados, como uma coluna de TickerCard."""
    if not cards:
        return None
    quotes = []
    for card in cards:
        if not isinstance(card, dict) or not isinstance(card.get("symbol"), str) or not card["symbol"]:
            return None
        quotes.append({
            "symbol": card["symbol"],
            "name": card.get("name"),
            "currency": card.get("currency"),
            "price": card.get("price"),
            "change": card.get("change"),
            "change_percent": card.get("change_percent"),
            "quoted_at": card.get("quoted_at"),
        })
    components = [
        {"id": "root", "component": "Column", "children": {"componentId": "card", "path": "/quotes"}},
        {
            "id": "card",
            "component": "TickerCard",
            "symbol": {"@path": "symbol"},
            "name": {"@path": "name"},
            "currency": {"@path": "currency"},
            "price": {"@path": "price"},
            "change": {"@path": "change"},
            "change_percent": {"@path": "change_percent"},
            "quoted_at": {"@path": "quoted_at"},
        },
    ]
    return _surface(surface_id, components, {"quotes": quotes})
