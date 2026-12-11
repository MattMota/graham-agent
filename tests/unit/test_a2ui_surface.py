"""A superfície de desempenho sai do artifact e só volta se o catálogo aceitar."""

from jsonschema import Draft202012Validator

from src.mcp_server.resources import A2UI_V1, a2ui_catalog
from src.server.a2ui import performance_surface


def series(ticker="PETR4.SA", *, index=False):
    return {
        "ticker": ticker,
        "label": "Ibovespa" if index else ticker,
        "is_index": index,
        "points": [["2026-01-02", 0.0], ["2026-06-01", 12.5]],
    }


def artifact(*items):
    return {"series": list(items)}


def component_schema(catalog, name):
    return Draft202012Validator(
        {
            "$id": catalog["$id"],
            "$ref": f"#/components/{name}",
            "components": catalog["components"],
            "$defs": catalog["$defs"],
        }
    )


def test_superficie_valida_com_periodo_e_o_que_faltou():
    message = performance_surface(
        artifact(series(), series("^BVSP", index=True)),
        {"requested": {"period": "1y", "start_date": None}, "unavailable": ["VALE3.SA"]},
    )

    assert message["version"] == "1.0"
    surface = message["createSurface"]
    assert surface["catalogId"] == A2UI_V1
    assert surface["surfaceId"] == "desempenho"
    assert surface["dataModel"]["series"][0]["ticker"] == "PETR4.SA"
    assert surface["dataModel"]["series"][1]["is_index"] is True

    by_id = {item["id"]: item for item in surface["components"]}
    assert by_id["root"]["children"] == ["caption", "chart"]
    assert "em 1 ano" in by_id["caption"]["text"]
    assert "VALE3.SA" in by_id["caption"]["text"]
    assert by_id["chart"]["data"] == {"@path": "/series"}

    catalog = a2ui_catalog()
    for component in surface["components"]:
        component_schema(catalog, component["component"]).validate(component)
    for item in surface["dataModel"]["series"]:
        Draft202012Validator(catalog["$defs"]["PerformanceSeries"]).validate(item)


def test_desempenho_leva_a_tabela_de_metricas_no_proprio_cartao():
    message = performance_surface(
        artifact(series()),
        {
            "requested": {"period": "1y"},
            "series": [{
                "label": "PETR4.SA",
                "from": "2026-01-02",
                "to": "2026-06-01",
                "price_return_percent": 10,
                "total_return_percent": 12.5,
                "annualized_return_percent": None,
                "annualized_volatility_percent": 20,
                "max_drawdown_percent": -5,
            }],
        },
    )

    by_id = {item["id"]: item for item in message["createSurface"]["components"]}
    assert by_id["root"]["children"] == ["caption", "chart", "metrics"]
    assert by_id["metrics"]["component"] == "DataTable"
    assert by_id["metrics"]["caption"].startswith("Desempenho de")
    texts = [item.get("text") for item in message["createSurface"]["components"] if item["component"] == "Text"]
    assert texts == [by_id["caption"]["text"]]
    assert "em 1 ano" in texts[0]


def test_data_de_inicio_vence_o_periodo():
    message = performance_surface(
        artifact(series()),
        {"requested": {"period": "1y", "start_date": "2024-03-01"}},
    )

    text = message["createSurface"]["components"][1]["text"]
    assert "01/03/2024" in text
    assert "em 1 ano" not in text


def test_serie_vazia_ou_so_indice_nao_emite():
    assert performance_surface(None) is None
    assert performance_surface({}) is None
    assert performance_surface({"series": []}) is None
    assert performance_surface(artifact(series("^BVSP", index=True))) is None
    assert performance_surface({"series": [series(), "quebrada"]}) is None


def test_serie_fora_do_catalogo_nao_emite():
    broken = series()
    broken["points"] = [["2026-01-02"]]
    assert performance_surface(artifact(broken)) is None

    extra = series()
    extra["color"] = "red"
    assert performance_surface(artifact(extra)) is None
