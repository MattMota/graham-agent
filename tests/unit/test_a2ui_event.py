"""O desempenho emite a superfície no AG-UI e continua levando o artifact."""

import json
from uuid import uuid4

from langchain_core.messages import ToolMessage

from src.mcp_server.resources import A2UI_V1
from src.server.recorder import TurnRecorder
from src.server.runs import _tool_events


def series():
    return {
        "ticker": "PETR4.SA",
        "label": "PETR4.SA",
        "is_index": False,
        "points": [["2026-01-02", 0.0], ["2026-06-01", 1.5]],
    }


def message(name="desempenho", artifact=None, content=None):
    return ToolMessage(
        content=json.dumps(content if content is not None else {"requested": {"period": "1y"}}),
        name=name,
        tool_call_id="call-1",
        artifact=artifact if artifact is not None else {"series": [series()]},
        status="success",
    )


def test_desempenho_emite_snapshot_e_guarda_o_artifact():
    events = _tool_events(TurnRecorder(None, uuid4(), uuid4(), uuid4()), message())

    result, snapshot = events
    assert result.type.value == "TOOL_CALL_RESULT"
    assert result.metadata["graham"]["artifact"]["series"][0]["ticker"] == "PETR4.SA"
    assert snapshot.activity_type == "a2ui-surface"
    assert snapshot.message_id == "a2ui-call-1"
    operation = snapshot.content["a2ui_operations"][0]
    assert operation["version"] == "1.0"
    assert operation["createSurface"]["catalogId"] == A2UI_V1
    assert operation["createSurface"]["surfaceId"] == "call-1"
    assert operation["createSurface"]["components"][2]["data"] == {"@path": "/series"}
    assert "em 1 ano" in operation["createSurface"]["components"][1]["text"]


def test_sem_serie_ou_outra_ferramenta_nao_emite_superficie():
    recorder = TurnRecorder(None, uuid4(), uuid4(), uuid4())

    assert len(_tool_events(recorder, message(artifact={"series": []}))) == 1
    assert len(_tool_events(recorder, message(name="ver_carteira"))) == 1
    cancelled = _tool_events(recorder, message(), cancelled=True)
    assert len(cancelled) == 1
    assert cancelled[0].metadata["graham"]["artifact"]["series"]
