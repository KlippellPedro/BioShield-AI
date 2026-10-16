"""
Máquina de estados por pessoa (Track ID).
Controla o tempo de permanência, tolerância temporal (T_remocao) e detecção de infrações Tipo A e Tipo B.
"""

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set, Tuple
from ..detection.epi_classes import EpiType
from ..config import Config


@dataclass
class ViolationSuspect:
    """Representa uma suspeita levantada pelo edge para envio ao backend."""
    track_id: str
    event_type: str  # "TIPO_A" ou "TIPO_B"
    epi_type: EpiType
    occurred_at: str  # ISO 8601 UTC


@dataclass
class TrackHistory:
    """Histórico de permanência e conformidade de um indivíduo rastreado."""
    track_id: int
    first_seen: float
    last_seen: float
    # EPIs que a pessoa já usou durante a permanência
    ever_worn_epis: Set[EpiType] = field(default_factory=set)
    # Momento em que cada EPI obrigatório começou a estar ausente
    missing_since: Dict[EpiType, float] = field(default_factory=dict)
    # Infrações já notificadas para não duplicar alertas desnecessariamente
    notified_violations: Set[Tuple[str, str]] = field(default_factory=set)


class EpiStateMachine:
    """
    Máquina de estados temporal que avalia conformidade contínua de EPI.
    - Tipo A: Entrada na área sem EPI obrigatório após o grace period (T_remocao).
    - Tipo B: Remoção de EPI que estava sendo usado além do tempo de tolerância (T_remocao).
    """

    def __init__(
        self,
        required_epis: Optional[List[EpiType]] = None,
        t_remocao_seconds: Optional[int] = None,
        track_timeout_seconds: float = 30.0
    ):
        raw_required = required_epis or Config.DEFAULT_REQUIRED_EPI
        # Converte strings para EpiType se necessário
        self.required_epis: Set[EpiType] = {
            epi if isinstance(epi, EpiType) else EpiType(epi) for epi in raw_required
        }
        self.t_remocao = t_remocao_seconds if t_remocao_seconds is not None else Config.T_REMOCAO_SECONDS
        self.track_timeout = track_timeout_seconds
        self.tracks: Dict[int, TrackHistory] = {}

    def update(
        self,
        current_associations: Dict[int, Set[EpiType]],
        current_time: Optional[float] = None
    ) -> List[ViolationSuspect]:
        """
        Atualiza o estado de cada pessoa com base nos EPIs associados no quadro atual.
        Retorna a lista de novas suspeitas de infração que ultrapassaram o tempo limite.
        """
        now = current_time if current_time is not None else time.time()
        now_iso = datetime.now(timezone.utc).isoformat()
        violations: List[ViolationSuspect] = []

        # Remove tracks antigos que não são vistos há mais que track_timeout
        stale_ids = [
            tid for tid, hist in self.tracks.items()
            if (now - hist.last_seen) > self.track_timeout
        ]
        for tid in stale_ids:
            del self.tracks[tid]

        # Processa cada pessoa ativa no quadro atual
        for track_id, present_epis in current_associations.items():
            if track_id not in self.tracks:
                self.tracks[track_id] = TrackHistory(
                    track_id=track_id,
                    first_seen=now,
                    last_seen=now
                )

            hist = self.tracks[track_id]
            hist.last_seen = now

            # Atualiza o histórico de EPIs que já foram vistos com essa pessoa
            hist.ever_worn_epis.update(present_epis)

            # Para cada EPI exigido na área, verifica se está presente ou ausente
            for req_epi in self.required_epis:
                if req_epi in present_epis:
                    # EPI presente: reseta o contador de ausência
                    hist.missing_since.pop(req_epi, None)
                else:
                    # EPI ausente: inicia ou mantém a contagem
                    if req_epi not in hist.missing_since:
                        hist.missing_since[req_epi] = now

                    elapsed_missing = now - hist.missing_since[req_epi]

                    # Se a ausência ultrapassar o tempo de tolerância T_remocao
                    if elapsed_missing >= self.t_remocao:
                        # Decide se é Tipo B (estava usando e tirou) ou Tipo A (já entrou sem ele)
                        if req_epi in hist.ever_worn_epis:
                            event_type = "TIPO_B"
                        else:
                            event_type = "TIPO_A"

                        violation_key = (event_type, req_epi.value)
                        if violation_key not in hist.notified_violations:
                            hist.notified_violations.add(violation_key)
                            violations.append(ViolationSuspect(
                                track_id=str(track_id),
                                event_type=event_type,
                                epi_type=req_epi,
                                occurred_at=now_iso
                            ))

        return violations
