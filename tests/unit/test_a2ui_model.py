"""O bloco a2ui do modelo passa pelo catálogo fechado, com uma correção só."""

import json

from langchain_core.messages import AIMessage, HumanMessage

from src.agent.instructions import SYSTEM_PROMPT
from src.agent.runtime.state_graph import _retry_a2ui
from src.server.a2ui import A2uiFence, review_model_a2ui
from tests.fakes import ScriptedModel, says

VALID = {
    "version": "1.0",
    "createSurface": {
        "surfaceId": "modelo",
        "catalogId": "graham://a2ui/v1",
        "components": [
            {"id": "root", "component": "Column", "children": ["texto"]},
            {"id": "texto", "component": "Text", "text": "Resumo", "variant": "body"},
        ],
    },
}


def block(payload: dict) -> str:
    return "O resumo.\n```a2ui\n" + json.dumps(payload) + "\n```"


def test_prompt_traz_o_catalogo_fechado():
    text = SYSTEM_PROMPT.content
    assert "graham://a2ui/v1" in text
    assert '"catalogId": "graham://a2ui/v1"' in text
    assert "Não use Image, Video, Audio" in text
    assert "cartão de confirmação" in text


def test_bloco_valido_sai_do_texto_e_vira_superficie():
    review = review_model_a2ui(block(VALID))

    assert review.attempted
    assert review.errors == []
    assert review.prose == "O resumo."
    assert review.surface["createSurface"]["components"][1]["text"] == "Resumo"


def test_imagem_botao_openurl_e_gravacao_sao_recusados():
    image = review_model_a2ui(block({
        "version": "1.0",
        "createSurface": {
            "surfaceId": "modelo",
            "catalogId": "graham://a2ui/v1",
            "components": [
                {"id": "root", "component": "Column", "children": ["foto"]},
                {"id": "foto", "component": "Image", "url": "https://example.com/a.png"},
            ],
        },
    }))
    button = review_model_a2ui(block({
        "version": "1.0",
        "createSurface": {
            "surfaceId": "modelo",
            "catalogId": "graham://a2ui/v1",
            "components": [
                {"id": "root", "component": "Column", "children": ["texto"]},
                {
                    "id": "texto",
                    "component": "Text",
                    "text": "Gravar",
                    "action": {"event": {"name": "registrar_compra"}},
                },
            ],
        },
    }))
    call = review_model_a2ui(block({
        "version": "1.0",
        "createSurface": {
            "surfaceId": "modelo",
            "catalogId": "graham://a2ui/v1",
            "components": [
                {"id": "root", "component": "Column", "children": ["texto"]},
                {"id": "texto", "component": "Text", "text": {"@call": "openUrl", "args": {"url": "https://example.com"}}},
            ],
        },
    }))

    assert any("Image" in error for error in image.errors)
    assert any("registrar_compra" in error for error in button.errors)
    assert any("@call" in error or "openUrl" in error for error in call.errors)
    assert image.surface is None and button.surface is None and call.surface is None


def test_cerca_nao_mostra_o_bloco():
    fence = A2uiFence()
    assert fence.push("O resumo.\n```a2ui\n{") == "O resumo.\n"
    assert fence.push("}\n```\n") == ""
    assert fence.flush() == "\n"


async def test_uma_retentativa_e_so_uma():
    bad = {
        "version": "1.0",
        "createSurface": {
            "surfaceId": "modelo",
            "catalogId": "graham://a2ui/v1",
            "components": [{"id": "root", "component": "Button", "child": "x"}],
        },
    }
    model = ScriptedModel(script=[says(block(VALID))])
    corrected = await _retry_a2ui(model, [HumanMessage("oi")], says(block(bad)))

    assert corrected.content == "O resumo."
    assert corrected.additional_kwargs["graham_a2ui"][0]["createSurface"]["surfaceId"] == "modelo"
    assert len(model.received) == 1

    # A segunda resposta também falha: não há terceira chamada, e a superfície sai.
    model.script.append(says(block(bad)))
    dropped = await _retry_a2ui(model, [HumanMessage("oi")], says(block(bad)))
    assert "graham_a2ui" not in dropped.additional_kwargs
    assert model.script == []


def test_texto_sem_bloco_nao_chama_o_modelo_de_novo():
    message = AIMessage(content="Só texto.")
    review = review_model_a2ui(message.content)
    assert review.attempted is False
    assert review.prose == "Só texto."
