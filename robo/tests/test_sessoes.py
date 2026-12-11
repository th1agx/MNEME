"""R1.3: horário de negociação pelo relógio de Nova York, com horário de verão (nos EUA, em 2026: de 8/3 a 1/11)."""

from datetime import datetime, timezone

import pytest

from mneme.dados.forex_ao_vivo import ouro_aberto
from mneme.instrumentos import sessao_aberta


def utc(*args) -> datetime:
    return datetime(*args, tzinfo=timezone.utc)


@pytest.mark.parametrize("quando,aberto", [
    (utc(2026, 11, 17, 21, 30), True),    # inverno: 16:30 em NY
    (utc(2026, 11, 17, 22, 30), False),   # inverno: pausa diária, 17:30 em NY
    (utc(2026, 11, 17, 23, 0), True),     # inverno: volta às 18:00 em NY
    (utc(2026, 7, 14, 21, 30), False),    # verão: pausa diária, 17:30 em NY
    (utc(2026, 7, 14, 22, 30), True),     # verão: 18:30 em NY, já aberto (era o erro Q4)
    (utc(2026, 7, 12, 21, 59), False),    # domingo de verão antes das 18:00 em NY
    (utc(2026, 7, 12, 22, 0), True),      # domingo de verão, abertura
    (utc(2026, 7, 17, 20, 59), True),     # sexta de verão, último minuto
    (utc(2026, 7, 17, 21, 0), False),     # sexta de verão, fechado
    (utc(2026, 7, 18, 12, 0), False),     # sábado
])
def test_ouro_segue_o_relogio_de_nova_york(quando, aberto):
    assert sessao_aberta("metal_eua", quando) is aberto
    assert ouro_aberto(quando) is aberto


@pytest.mark.parametrize("quando,aberto", [
    (utc(2026, 7, 14, 21, 30), True),     # Forex não tem a pausa diária do ouro
    (utc(2026, 7, 12, 20, 59), False),    # domingo de verão antes das 17:00 em NY
    (utc(2026, 7, 12, 21, 0), True),
    (utc(2026, 11, 20, 21, 59), True),    # sexta de inverno, último minuto
    (utc(2026, 11, 20, 22, 0), False),
    (utc(2026, 11, 21, 12, 0), False),    # sábado
])
def test_forex_abre_domingo_e_fecha_sexta_as_17h_de_nova_york(quando, aberto):
    assert sessao_aberta("forex_24x5", quando) is aberto


def test_cripto_nunca_fecha():
    assert sessao_aberta("24x7", utc(2026, 7, 18, 12, 0))


def test_sessao_desconhecida_e_erro():
    with pytest.raises(ValueError, match="sessão"):
        sessao_aberta("bolsa_tokyo", utc(2026, 7, 18, 12, 0))


def test_toda_sessao_do_catalogo_e_conhecida():
    from mneme.instrumentos import catalogo
    for i in catalogo().values():
        sessao_aberta(i.sessao, utc(2026, 7, 14, 12, 0))
