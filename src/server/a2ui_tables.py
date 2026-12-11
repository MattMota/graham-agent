"""Tabelas das ferramentas de leitura, no formato do catálogo A2UI.

O cliente desenha cada DataTable com o mesmo `dataTable` de `views.js`. Não há
botão: gravar continua no cartão de confirmação do AG-UI.
"""

from typing import Any

MINUS = "−"

Table = tuple[str, str, list[dict[str, Any]], list[list[Any]]]
Note = tuple[str, str]
Section = Table | Note


def _number(value: Any, digits: int) -> str | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    text = f"{abs(value):,.{digits}f}"
    text = text.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{MINUS}{text}" if value < 0 else text


def _money(value: Any, currency: str | None, digits: int = 2) -> str:
    text = _number(value, digits)
    if text is None:
        return "—"
    if currency == "BRL":
        prefix = "R$ "
    elif currency:
        prefix = f"{currency} "
    else:
        prefix = ""
    if text.startswith(MINUS):
        return MINUS + prefix + text[len(MINUS):]
    return prefix + text


def _quantity(value: Any) -> str:
    text = _number(value, 8)
    if text is None:
        return "—"
    negative = text.startswith(MINUS)
    body = text[len(MINUS):] if negative else text
    whole, _, fraction = body.partition(",")
    fraction = fraction.rstrip("0")
    body = whole if not fraction else f"{whole},{fraction}"
    return MINUS + body if negative else body


def _percent(value: Any) -> str:
    text = _number(value, 2)
    return "—" if text is None else f"{text}%"


def _signed_percent(value: Any) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return "—"
    body = _percent(abs(value))
    if value < 0:
        return MINUS + body
    if value > 0:
        return f"+{body}"
    return body


def _date(value: Any) -> str:
    if not isinstance(value, str) or len(value) < 10:
        return value or "—"
    year, month, day = value[:10].split("-") if value[4:5] == "-" else (None, None, None)
    if year and year.isdigit() and month and month.isdigit() and day and day.isdigit():
        return f"{day}/{month}/{year}"
    return value or "—"


def _direction(value: Any) -> str | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value == 0:
        return None
    return "is-down" if value < 0 else "is-up"


def _result(value: Any, percent: Any, currency: str | None) -> Any:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return "—"
    share = ""
    if isinstance(percent, (int, float)) and not isinstance(percent, bool):
        share = f" ({_signed_percent(percent)})"
    sign = MINUS if value < 0 else "+" if value > 0 else ""
    text = f"{sign}{_money(abs(value), currency)}{share}"
    direction = _direction(value)
    if direction:
        return {"text": text, "className": direction}
    return text


def _signed_cell(value: Any) -> Any:
    text = _signed_percent(value)
    direction = _direction(value)
    if direction:
        return {"text": text, "className": direction}
    return text


def metrics_table(content: dict[str, Any] | None) -> Table | None:
    """A tabela de métricas do desempenho, a mesma leitura da vista antiga."""
    if not isinstance(content, dict) or not isinstance(content.get("series"), list):
        return None
    rows_src = [item for item in content["series"] if isinstance(item, dict)]
    if not rows_src:
        return None

    def span(item: dict[str, Any]) -> str:
        return f"{_date(item.get('from'))} a {_date(item.get('to'))}"

    shared = len({span(item) for item in rows_src}) == 1
    columns: list[dict[str, Any]] = [{"label": "Ativo"}]
    if not shared:
        columns.append({"label": "Período"})
    columns += [
        {"label": "Preço", "numeric": True},
        {"label": "Com proventos", "numeric": True},
        {"label": "Ao ano", "numeric": True},
        {"label": "Volatilidade", "numeric": True},
        {"label": "Maior queda", "numeric": True},
    ]
    rows = []
    for item in rows_src:
        row: list[Any] = [item.get("label") or item.get("ticker_name") or "—"]
        if not shared:
            row.append(span(item))
        volatility = item.get("annualized_volatility_percent")
        row += [
            _signed_cell(item.get("price_return_percent")),
            _signed_cell(item.get("total_return_percent")),
            _signed_cell(item.get("annualized_return_percent")),
            "—" if volatility is None else _percent(volatility),
            _signed_cell(item.get("max_drawdown_percent")),
        ]
        rows.append(row)
    title = f"Desempenho de {span(rows_src[0])}" if shared else "Desempenho"
    return _table(title, columns, rows)


def _table(caption: str, columns: list[dict[str, Any]], rows: list[list[Any]]) -> Table:
    return ("table", caption, columns, rows)


def _text(value: str) -> Note:
    return ("text", value)


def _portfolio(output: dict[str, Any]) -> list[Section]:
    if not isinstance(output.get("positions"), list):
        return []
    sections: list[Section] = []
    positions = output["positions"]
    trades = output.get("trades") or []
    if not positions and not trades:
        return [_text("A carteira não tem posições.")]
    if positions:
        sections.append(_table(
            "Posições",
            [
                {"label": "Ativo"},
                {"label": "Quantidade", "numeric": True},
                {"label": "Preço médio", "numeric": True},
                {"label": "Investido", "numeric": True},
                {"label": "Cotação", "numeric": True},
                {"label": "Valor atual", "numeric": True},
                {"label": "Resultado", "numeric": True},
            ],
            [[
                position.get("ticker_name") or "—",
                _quantity(position.get("quantity")),
                _money(position.get("average_price"), position.get("currency")),
                _money(position.get("invested"), position.get("currency")),
                _money(position.get("current_price"), position.get("quote_currency") or position.get("currency")),
                _money(position.get("current_value"), position.get("currency")),
                _result(position.get("result"), position.get("result_percent"), position.get("currency")),
            ] for position in positions if isinstance(position, dict)],
        ))
    totals = output.get("totals") or []
    if totals:
        sections.append(_table(
            "Totais por moeda",
            [
                {"label": "Moeda"},
                {"label": "Investido", "numeric": True},
                {"label": "Valor atual", "numeric": True},
                {"label": "Resultado", "numeric": True},
                {"label": "Vendas realizadas", "numeric": True},
            ],
            [[
                total.get("currency") or "—",
                _money(total.get("invested"), total.get("currency")),
                _money(total.get("current_value"), total.get("currency")),
                _result(total.get("result"), total.get("result_percent"), total.get("currency")),
                _result(total.get("realized"), None, total.get("currency")),
            ] for total in totals if isinstance(total, dict)],
        ))
    if trades:
        ordered = sorted((trade for trade in trades if isinstance(trade, dict)), key=lambda trade: str(trade.get("traded_on") or ""))
        sections.append(_table(
            "Operações",
            [
                {"label": "Data"}, {"label": "Ativo"}, {"label": "Operação"},
                {"label": "Quantidade", "numeric": True},
                {"label": "Preço", "numeric": True},
                {"label": "Total", "numeric": True},
            ],
            [[
                _date(trade.get("traded_on")),
                trade.get("ticker_name") or "—",
                trade.get("side") or "—",
                _quantity(trade.get("quantity")),
                _money(trade.get("unit_price"), trade.get("currency")),
                _money(
                    trade["quantity"] * trade["unit_price"]
                    if isinstance(trade.get("quantity"), (int, float)) and isinstance(trade.get("unit_price"), (int, float))
                    else None,
                    trade.get("currency"),
                ),
            ] for trade in ordered],
        ))
    return sections


def _income(output: dict[str, Any]) -> list[Section]:
    if isinstance(output.get("assets"), list):
        return _portfolio_income(output)
    if not isinstance(output.get("payments"), list):
        return []
    currency = output.get("currency")
    sections: list[Section] = [
        _text(
            "Últimos 12 meses: "
            f"{_money(output.get('trailing_12m_total'), currency)}. "
            "Dividend yield: "
            f"{_percent(output.get('dividend_yield_12m'))}. "
            f"Próxima data ex: {_date(output.get('next_ex_date')) if output.get('next_ex_date') else '—'}."
        ),
    ]
    months = output.get("months")
    if output["payments"]:
        sections.append(_table(
            f"Pagamentos em {months} meses",
            [{"label": "Data ex"}, {"label": "Por ação ou cota", "numeric": True}],
            [[_date(payment.get("ex_date")), _money(payment.get("amount"), currency, 4)]
             for payment in output["payments"] if isinstance(payment, dict)],
        ))
    else:
        sections.append(_text(f"Nenhum provento nos últimos {months} meses."))
    yours = output.get("your_income")
    if isinstance(yours, dict) and isinstance(yours.get("payments"), list):
        sections.append(_table(
            f"Recebido por você: {_money(yours.get('total'), currency)}",
            [
                {"label": "Data ex"}, {"label": "Por cota", "numeric": True},
                {"label": "Quantidade", "numeric": True}, {"label": "Recebido", "numeric": True},
            ],
            [[
                _date(payment.get("ex_date")),
                _money(payment.get("amount"), currency, 4),
                _quantity(payment.get("quantity")),
                _money(payment.get("received"), currency),
            ] for payment in yours["payments"] if isinstance(payment, dict)],
        ))
    return sections


def _portfolio_income(output: dict[str, Any]) -> list[Section]:
    sections: list[Section] = []
    assets = output["assets"]
    months = output.get("months")
    if not assets:
        sections.append(_text(f"A carteira não recebeu proventos nos últimos {months} meses."))
    else:
        for total in output.get("totals") or []:
            if isinstance(total, dict):
                sections.append(_text(
                    f"Recebido em {months} meses ({total.get('currency')}): {_money(total.get('total'), total.get('currency'))}."
                ))
        sections.append(_table(
            "Por ativo",
            [{"label": "Ativo"}, {"label": "Pagamentos", "numeric": True}, {"label": "Recebido", "numeric": True}],
            [[
                asset.get("ticker_name") or "—",
                str(len(asset.get("payments") or [])),
                _money(asset.get("total"), asset.get("currency")),
            ] for asset in assets if isinstance(asset, dict)],
        ))
    upcoming = output.get("upcoming") or []
    if upcoming:
        sections.append(_table(
            "Próximas datas ex",
            [{"label": "Data ex"}, {"label": "Ativo"}, {"label": "Quantidade", "numeric": True}],
            [[_date(item.get("next_ex_date")), item.get("ticker_name") or "—", _quantity(item.get("quantity"))]
             for item in upcoming if isinstance(item, dict)],
        ))
    return sections


_EVENTS = {"resultado": "Resultado", "data_ex": "Data ex", "pagamento": "Pagamento de provento"}


def _agenda(output: dict[str, Any]) -> list[Section]:
    if not isinstance(output.get("events"), list):
        return []
    sections: list[Section] = []
    tickers = output.get("tickers") or []
    if not tickers:
        return [_text("A carteira e a watchlist estão vazias.")]
    if not output["events"]:
        sections.append(_text(f"Nenhum evento conhecido nos próximos {output.get('days')} dias."))
    else:
        mine = any(isinstance(event, dict) and event.get("origin") for event in output["events"])
        columns: list[dict[str, Any]] = [{"label": "Data"}, {"label": "Ativo"}, {"label": "Evento"}]
        if mine:
            columns += [{"label": "Origem"}, {"label": "Quantidade", "numeric": True}]
        rows = []
        for event in output["events"]:
            if not isinstance(event, dict):
                continue
            when = _date(event.get("date"))
            if event.get("until"):
                when = f"{when} a {_date(event.get('until'))}"
            if event.get("estimated"):
                when = f"{when} (prevista)"
            row = [when, event.get("ticker_name") or "—", _EVENTS.get(event.get("type"), event.get("type") or "—")]
            if mine:
                origin = event.get("origin") or []
                row += [" e ".join(origin) if origin else "—", _quantity(event.get("quantity"))]
            rows.append(row)
        sections.append(_table(f"De {_date(output.get('from'))} a {_date(output.get('to'))}", columns, rows))
    missing = output.get("without_events") or []
    if missing:
        sections.append(_text(f"Sem evento conhecido no período: {', '.join(missing)}."))
    unavailable = output.get("unavailable") or []
    if unavailable:
        sections.append(_text(f"Não consultados: {', '.join(unavailable)}."))
    return sections


_STATUS = {"dentro": "Dentro", "acima": "Acima", "abaixo": "Abaixo"}


def _points(value: Any) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return "—"
    body = _number(abs(value), 2)
    if value < 0:
        return f"{MINUS}{body} p.p."
    if value > 0:
        return f"+{body} p.p."
    return f"{body} p.p."


def _allocation(output: dict[str, Any]) -> list[Section]:
    if not isinstance(output.get("classes"), list) or "in_range" not in output:
        return []
    currency = output.get("base_currency") or "BRL"
    if not output.get("total_value"):
        return [_text(output.get("note") or "A carteira não tem posições em aberto.")]
    situation = "Sem alocação-alvo" if output.get("in_range") is None else "Enquadrada" if output.get("in_range") else "Desenquadrada"
    tolerance = "—" if output.get("tolerance") is None else f"± {_number(output.get('tolerance'), 2)} p.p."
    sections: list[Section] = [_text(
        f"Valor na alocação: {_money(output.get('total_value'), currency)}. Situação: {situation}. Banda: {tolerance}."
    )]
    targets = bool(output.get("has_targets"))
    columns: list[dict[str, Any]] = [
        {"label": "Classe"}, {"label": "Valor", "numeric": True}, {"label": "Peso", "numeric": True},
    ]
    if targets:
        columns += [{"label": "Alvo", "numeric": True}, {"label": "Desvio", "numeric": True}, {"label": "Situação"}]
    rows = []
    for item in output["classes"]:
        if not isinstance(item, dict):
            continue
        row: list[Any] = [item.get("label") or "—", _money(item.get("value"), currency), _percent(item.get("weight_percent"))]
        if targets:
            status = item.get("status")
            situation_cell = _STATUS.get(status, "—")
            if status not in (None, "dentro"):
                situation_cell = {"text": situation_cell, "className": "is-down"}
            row += [_percent(item.get("target_percent")), _points(item.get("deviation_pp")), situation_cell]
        rows.append(row)
    sections.append(_table("Por classe", columns, rows))
    assets = output.get("assets") or []
    if assets:
        labels = {item.get("asset_class"): item.get("label") for item in output["classes"] if isinstance(item, dict)}
        sections.append(_table(
            "Por ativo",
            [
                {"label": "Ativo"}, {"label": "Classe"}, {"label": "Origem"},
                {"label": "Valor", "numeric": True}, {"label": "Peso", "numeric": True},
            ],
            [[
                item.get("ticker_name") or "—",
                labels.get(item.get("asset_class")) or item.get("asset_class") or "—",
                "sua escolha" if item.get("class_source") == "usuario" else "automática",
                _money(item.get("value"), currency),
                _percent(item.get("weight_percent")),
            ] for item in assets if isinstance(item, dict)],
        ))
    outside = output.get("outside_allocation") or []
    chosen = [item.get("ticker_name") for item in outside if isinstance(item, dict) and item.get("asset_class") == "fora" and item.get("ticker_name")]
    unknown = [item.get("ticker_name") for item in outside if isinstance(item, dict) and item.get("asset_class") != "fora" and item.get("ticker_name")]
    if chosen:
        sections.append(_text(f"Fora da alocação, por escolha sua: {', '.join(chosen)}."))
    if unknown:
        sections.append(_text(f"Fora da alocação, classe não reconhecida: {', '.join(unknown)}."))
    unavailable = output.get("unavailable") or []
    if unavailable:
        sections.append(_text(f"Sem cotação agora: {', '.join(unavailable)}."))
    return sections


def _rebalance(output: dict[str, Any]) -> list[Section]:
    if not isinstance(output.get("orders"), list) or not isinstance(output.get("classes"), list):
        return []
    currency = output.get("base_currency") or "BRL"
    sections: list[Section] = [_text(
        f"Aporte: {_money(output.get('contribution'), currency)}. "
        f"Sobra: {_money(output.get('cash_left'), currency)}. "
        f"Vendas: {'Permitidas' if output.get('allow_sales') else 'Não'}."
    )]
    if output["orders"]:
        sections.append(_table(
            "Ordens sugeridas",
            [
                {"label": "Operação"}, {"label": "Ativo"}, {"label": "Quantidade", "numeric": True},
                {"label": "Preço", "numeric": True}, {"label": "Valor", "numeric": True},
            ],
            [[
                str(order.get("side") or "—").capitalize(),
                order.get("ticker_name") or "—",
                _quantity(order.get("quantity")),
                _money(order.get("price"), order.get("currency")),
                _money(order.get("amount"), currency),
            ] for order in output["orders"] if isinstance(order, dict)],
        ))
    else:
        sections.append(_text("Nenhuma ordem: a carteira já está no alvo ou o valor não compra uma unidade."))
    for pending in output.get("unassigned") or []:
        if not isinstance(pending, dict):
            continue
        names = pending.get("watchlist_candidates") or []
        extra = f" Na watchlist: {', '.join(names)}." if names else ""
        sections.append(_text(f"{pending.get('label')}: {_money(pending.get('amount'), currency)} sem ativo na carteira.{extra}"))
    sections.append(_table(
        "Pesos por classe",
        [
            {"label": "Classe"}, {"label": "Alvo", "numeric": True},
            {"label": "Antes", "numeric": True}, {"label": "Depois", "numeric": True},
        ],
        [[
            item.get("label") or "—",
            _percent(item.get("target_percent")),
            _percent(item.get("weight_before")),
            _percent(item.get("weight_after")),
        ] for item in output["classes"] if isinstance(item, dict)],
    ))
    return sections


_BUILDERS = {
    "ver_carteira": _portfolio,
    "proventos": _income,
    "agenda_eventos": _agenda,
    "ver_enquadramento": _allocation,
    "sugerir_rebalanceamento": _rebalance,
}


def sections_for(name: str, content: dict[str, Any]) -> list[Section] | None:
    """As seções da ferramenta, ou None se ela não é uma destas tabelas."""
    builder = _BUILDERS.get(name)
    if builder is None:
        return None
    return builder(content)
