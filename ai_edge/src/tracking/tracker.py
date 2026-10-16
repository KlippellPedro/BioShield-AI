"""
Gerenciador de Rastreamento de Múltiplos Objetos (MOT).
Atribui e mantém o Track ID temporário e anônimo em memória.
"""

from typing import List
from ..detection.yolo_detector import Detection


class ObjectTracker:
    """Coordena o rastreamento anônimo e efêmero das pessoas no ambiente hospitalar."""

    @staticmethod
    def filter_tracked_persons(persons: List[Detection]) -> List[Detection]:
        """Filtra apenas pessoas que possuem um Track ID ativo."""
        return [p for p in persons if p.track_id is not None]
