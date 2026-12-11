"""O catálogo A2UI v1.0 publicado em graham://a2ui/v1."""

import json

import pytest
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

from src.mcp_server.resources import A2UI_V1, a2ui_catalog
from src.mcp_server.server import server

COMPONENTS = {"Text", "Column", "PerformanceChart", "DataTable", "TickerCard"}
FORBIDDEN = {"Image", "Video", "Audio", "AudioPlayer", "openUrl", "Button", "Modal"}


def component_validator(catalog: dict, name: str) -> Draft202012Validator:
    """Valida uma instância contra o componente, com os $ref do catálogo."""
    return Draft202012Validator(
        {
            "$id": catalog["$id"],
            "$ref": f"#/components/{name}",
            "components": catalog["components"],
            "$defs": catalog["$defs"],
        }
    )


def test_identidade_e_componentes():
    catalog = a2ui_catalog()

    assert catalog["catalogId"] == catalog["$id"] == A2UI_V1
    assert catalog["protocolVersion"] == "1.0"
    assert set(catalog["components"]) == COMPONENTS
    assert "functions" not in catalog
    assert catalog["$defs"]["anyFunction"] == {"not": {}}
    assert {item["$ref"].rsplit("/", 1)[-1] for item in catalog["$defs"]["anyComponent"]["oneOf"]} == COMPONENTS


def test_nao_ha_midia_nem_open_url():
    catalog = a2ui_catalog()
    consts = set()

    def walk(node):
        if isinstance(node, dict):
            if "const" in node and isinstance(node["const"], str):
                consts.add(node["const"])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(catalog)
    assert consts.isdisjoint(FORBIDDEN)
    assert FORBIDDEN.isdisjoint(catalog["components"])


def test_texto_coluna_e_grafico_aceitam_caminho():
    catalog = a2ui_catalog()

    component_validator(catalog, "Text").validate(
        {"component": "Text", "text": {"@path": "/caption"}, "variant": "caption"}
    )
    component_validator(catalog, "Column").validate(
        {"component": "Column", "children": {"componentId": "card", "path": "/quotes"}}
    )
    component_validator(catalog, "PerformanceChart").validate(
        {"component": "PerformanceChart", "data": {"@path": "/series"}}
    )
    component_validator(catalog, "PerformanceChart").validate(
        {
            "component": "PerformanceChart",
            "data": [
                {
                    "ticker": "PETR4.SA",
                    "label": "PETR4.SA",
                    "is_index": False,
                    "points": [["2026-01-02", 0.0], ["2026-06-01", 12.5]],
                }
            ],
        }
    )


def test_tabela_e_cartao():
    catalog = a2ui_catalog()

    component_validator(catalog, "DataTable").validate(
        {
            "component": "DataTable",
            "caption": "Carteira",
            "columns": [{"label": "Ativo"}, {"label": "Valor", "numeric": True}],
            "rows": [["PETR4", {"text": "+R$ 12,00", "className": "is-up"}]],
        }
    )
    component_validator(catalog, "TickerCard").validate(
        {
            "component": "TickerCard",
            "symbol": "BBAS3.SA",
            "name": "Banco do Brasil",
            "currency": "BRL",
            "price": 25.4,
            "change": -0.3,
            "change_percent": {"@path": "/quote/change_percent"},
            "quoted_at": "2026-12-11T17:39:03-03:00",
        }
    )


@pytest.mark.parametrize(
    "name, instance",
    [
        ("Text", {"component": "Text", "text": {"@call": "openUrl", "args": {"url": "https://example.com"}}}),
        ("Text", {"component": "Text"}),
        ("PerformanceChart", {"component": "PerformanceChart"}),
        ("TickerCard", {"component": "TickerCard", "name": "Sem símbolo"}),
        ("DataTable", {"component": "DataTable", "columns": [], "rows": "texto"}),
        ("Column", {"component": "Column", "children": {"path": "/quotes"}}),
    ],
)
def test_recusa_chamada_de_funcao_e_componente_incompleto(name, instance):
    with pytest.raises(ValidationError):
        component_validator(a2ui_catalog(), name).validate(instance)


def test_any_component_rejeita_image():
    catalog = a2ui_catalog()
    validator = Draft202012Validator(
        {"$id": catalog["$id"], "$ref": "#/$defs/anyComponent", "components": catalog["components"], "$defs": catalog["$defs"]}
    )

    with pytest.raises(ValidationError):
        validator.validate({"component": "Image", "url": "https://example.com/a.png"})
    with pytest.raises(ValidationError):
        validator.validate({"@call": "openUrl", "args": {}})


async def test_resource_publicado_no_mcp():
    listed = {resource.uri: resource for resource in await server.list_resources()}
    resource = listed[A2UI_V1]

    assert resource.mime_type == "application/json"
    assert "openUrl" in (resource.description or "")

    [content] = await server.read_resource(A2UI_V1)
    assert json.loads(content.content)["catalogId"] == A2UI_V1
