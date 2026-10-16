"""
Testes unitários da máquina de regras temporais do ai_edge.
Valida o comportamento de T_remocao, tolerância a oclusões breves e distinção de Tipo A e Tipo B.
"""

from ai_edge.src.detection.epi_classes import EpiType
from ai_edge.src.rules.state_machine import EpiStateMachine


def test_no_violation_when_all_epis_present():
    """Pessoa com todos os EPIs obrigatórios não deve gerar suspeitas."""
    sm = EpiStateMachine(
        required_epis=[EpiType.MASCARA, EpiType.LUVAS],
        t_remocao_seconds=5
    )

    # Frame 0s: Track 1 tem todos os EPIs
    violations = sm.update({1: {EpiType.MASCARA, EpiType.LUVAS}}, current_time=100.0)
    assert len(violations) == 0

    # Frame 6s depois: Continua com todos os EPIs
    violations = sm.update({1: {EpiType.MASCARA, EpiType.LUVAS}}, current_time=106.0)
    assert len(violations) == 0


def test_brief_occlusion_does_not_trigger_violation():
    """Oclusão breve (ex: mão no rosto por 2s) abaixo de T_remocao NÃO gera infração."""
    sm = EpiStateMachine(
        required_epis=[EpiType.MASCARA],
        t_remocao_seconds=5
    )

    # Inicia com máscara
    sm.update({1: {EpiType.MASCARA}}, current_time=100.0)

    # Máscara temporariamente ocluída (2 segundos ausente)
    violations = sm.update({1: set()}, current_time=102.0)
    assert len(violations) == 0

    # Máscara reaparece aos 103s (antes do T_remocao de 5s)
    violations = sm.update({1: {EpiType.MASCARA}}, current_time=103.0)
    assert len(violations) == 0


def test_type_b_violation_after_t_remocao():
    """Remover EPI que estava usando além de T_remocao gera infração Tipo B."""
    sm = EpiStateMachine(
        required_epis=[EpiType.MASCARA],
        t_remocao_seconds=5
    )

    # Entrou com máscara aos 100s
    sm.update({1: {EpiType.MASCARA}}, current_time=100.0)

    # Removeu a máscara aos 101s
    sm.update({1: set()}, current_time=101.0)

    # Aos 104s (3s ausente) ainda não deve alarmar
    violations = sm.update({1: set()}, current_time=104.0)
    assert len(violations) == 0

    # Aos 106s (5s ausente) -> deve disparar infração Tipo B!
    violations = sm.update({1: set()}, current_time=106.0)
    assert len(violations) == 1
    assert violations[0].event_type == "TIPO_B"
    assert violations[0].epi_type == EpiType.MASCARA
    assert violations[0].track_id == "1"


def test_type_a_violation_on_unauthorized_entry():
    """Entrar na área sem o EPI obrigatório gera infração Tipo A após o período."""
    sm = EpiStateMachine(
        required_epis=[EpiType.AVENTAL],
        t_remocao_seconds=3
    )

    # Entrou sem avental aos 200s
    sm.update({2: set()}, current_time=200.0)

    # Aos 204s (ultrapassou os 3s de tolerância de entrada) -> infração Tipo A!
    violations = sm.update({2: set()}, current_time=204.0)
    assert len(violations) == 1
    assert violations[0].event_type == "TIPO_A"
    assert violations[0].epi_type == EpiType.AVENTAL
