"""A superfície gravada volta no snapshot, junto com o artifact."""

import json
from datetime import UTC, datetime
from uuid import uuid4

from langchain_core.messages import ToolMessage

from src.mcp_server.resources import A2UI_V1
from src.server.agui import _message
from src.server.recorder import tool_message_payload


def series():
    return {
        "ticker": "PETR4.SA",
        "label": "PETR4.SA",
        "is_index": False,
        "points": [["2026-01-02", 0.0], ["2026-06-01", 1.5]],
    }


def message(**fields):
    values = {
        "content": json.dumps({"requested": {"period": "1y"}}),
        "name": "desempenho",
        "tool_call_id": "call-1",
        "artifact": {"series": [series()]},
        "status": "success",
    }
    values.update(fields)
    return ToolMessage(**values)


def test_payload_guarda_operacoes_e_artifact():
    payload = tool_message_payload(message(), {"args": {"tickers": ["PETR4.SA"]}})

    assert payload["artifact"]["series"][0]["ticker"] == "PETR4.SA"
    assert payload["input"] == {"tickers": ["PETR4.SA"]}
    [operation] = payload["a2ui"]
    assert operation["createSurface"]["catalogId"] == A2UI_V1
    assert operation["createSurface"]["surfaceId"] == "call-1"
    assert "em 1 ano" in operation["createSurface"]["components"][1]["text"]


def test_sem_serie_ou_cancelada_nao_grava_superficie():
    assert "a2ui" not in tool_message_payload(message(artifact={"series": []}))
    assert "a2ui" not in tool_message_payload(message(), cancelled=True)
    assert "a2ui" not in tool_message_payload(message(name="ver_carteira"))
    failed = message(status="error")
    assert "a2ui" not in tool_message_payload(failed)
    assert tool_message_payload(failed)["artifact"]["series"]


def test_snapshot_leva_a_superficie_para_a_interface():
    payload = tool_message_payload(message())
    row = {
        "id": uuid4(),
        "role": "tool",
        "state": "completed",
        "content": message().text,
        "created_at": datetime.now(UTC),
        "payload": payload,
    }

    graham = _message(row).metadata["graham"]
    assert graham["a2ui"] == payload["a2ui"]
    assert graham["artifact"] == payload["artifact"]
    assert graham["status"] == "completed"
