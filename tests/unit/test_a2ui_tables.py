"""Tabelas e cartões de ticker saem do construtor, sem botão de escrita."""

import json

from langchain_core.messages import ToolMessage

from src.server.a2ui import ticker_surface, tool_surface
from src.server.recorder import tool_message_payload

PORTFOLIO = {
    "positions": [{
        "ticker_name": "PETR4.SA",
        "quantity": 10,
        "average_price": 30,
        "invested": 300,
        "current_price": 31.2,
        "quote_currency": "BRL",
        "current_value": 312,
        "result": 12,
        "result_percent": 4,
        "currency": "BRL",
    }],
    "totals": [],
    "trades": [],
}


def names(message):
    return [item["component"] for item in message["createSurface"]["components"]]


def test_carteira_vira_tabela_sem_botao():
    message = tool_surface("ver_carteira", PORTFOLIO, surface_id="call-1")

    assert message["createSurface"]["catalogId"] == "graham://a2ui/v1"
    assert "Button" not in names(message)
    assert all("action" not in item for item in message["createSurface"]["components"])
    table = next(item for item in message["createSurface"]["components"] if item["component"] == "DataTable")
    assert table["caption"] == "Posições"
    assert table["rows"][0][0] == "PETR4.SA"
    assert table["rows"][0][-1]["className"] == "is-up"


def test_agenda_proventos_enquadramento_e_rebalanceamento():
    agenda = tool_surface("agenda_eventos", {
        "tickers": ["VALE3.SA"],
        "from": "2026-12-11",
        "to": "2027-01-10",
        "days": 30,
        "events": [{"date": "2026-12-20", "ticker_name": "VALE3.SA", "type": "resultado"}],
    })
    income = tool_surface("proventos", {
        "payments": [{"ex_date": "2026-03-10", "amount": 0.1053}],
        "currency": "BRL",
        "months": 12,
        "trailing_12m_total": 1.2,
        "dividend_yield_12m": 3.5,
        "next_ex_date": None,
    })
    allocation = tool_surface("ver_enquadramento", {
        "classes": [{"label": "Ações", "value": 100, "weight_percent": 100, "asset_class": "acoes_br"}],
        "in_range": True,
        "total_value": 100,
        "has_targets": False,
        "base_currency": "BRL",
    })
    rebalance = tool_surface("sugerir_rebalanceamento", {
        "orders": [{"side": "compra", "ticker_name": "PETR4.SA", "quantity": 1, "price": 30, "currency": "BRL", "amount": 30}],
        "classes": [{"label": "Ações", "target_percent": 100, "weight_before": 80, "weight_after": 100}],
        "contribution": 30,
        "cash_left": 0,
        "allow_sales": False,
        "base_currency": "BRL",
    })

    assert agenda and income and allocation and rebalance
    assert all("Button" not in names(item) for item in (agenda, income, allocation, rebalance))
    assert "Ordens sugeridas" in [part["caption"] for part in rebalance["createSurface"]["components"] if part["component"] == "DataTable"]


def test_tickers_e_payload():
    cards = ticker_surface([{"symbol": "BBAS3.SA", "name": "Banco do Brasil", "price": 25.4, "currency": "BRL"}])
    card = cards["createSurface"]["components"][1]
    assert card["component"] == "TickerCard"
    assert card["symbol"] == {"@path": "symbol"}
    assert "action" not in card

    payload = tool_message_payload(ToolMessage(
        content=json.dumps(PORTFOLIO),
        name="ver_carteira",
        tool_call_id="call-2",
        status="success",
    ))
    assert payload["a2ui"][0]["createSurface"]["surfaceId"] == "call-2"
    assert "Button" not in names(payload["a2ui"][0])
