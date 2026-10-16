"""
Associação espacial entre EPIs e pessoas.
Determina a qual pessoa cada EPI pertence com base em contenção de caixa delimitadora e IoU.
"""

from typing import Dict, List, Set, Tuple
from ..detection.epi_classes import EpiType
from ..detection.yolo_detector import Detection


def calculate_containment(epi_bbox: Tuple[int, int, int, int], person_bbox: Tuple[int, int, int, int]) -> float:
    """
    Calcula a proporção da área do EPI que está contida dentro da caixa da pessoa.
    (Intersection / EPI_Area)
    """
    ex1, ey1, ex2, ey2 = epi_bbox
    px1, py1, px2, py2 = person_bbox

    ix1 = max(ex1, px1)
    iy1 = max(ey1, py1)
    ix2 = min(ex2, px2)
    iy2 = min(ey2, py2)

    inter_w = max(0, ix2 - ix1)
    inter_h = max(0, iy2 - iy1)
    inter_area = inter_w * inter_h

    epi_area = max(1, (ex2 - ex1) * (ey2 - ey1))
    return inter_area / float(epi_area)


class EpiAssociator:
    """Associa objetos de EPI detectados à pessoa correspondente."""

    def __init__(self, containment_threshold: float = 0.50):
        self.containment_threshold = containment_threshold

    def associate(
        self,
        persons: List[Detection],
        epis: List[Detection]
    ) -> Dict[int, Set[EpiType]]:
        """
        Retorna um dicionário mapeando cada person.track_id para o conjunto de EpiType presentes.
        """
        person_epis: Dict[int, Set[EpiType]] = {}

        for person in persons:
            if person.track_id is not None:
                person_epis[person.track_id] = set()

        for epi in epis:
            if epi.epi_type is None:
                continue

            best_match_track_id = None
            highest_containment = self.containment_threshold

            for person in persons:
                if person.track_id is None:
                    continue

                containment = calculate_containment(epi.bbox, person.bbox)
                if containment > highest_containment:
                    highest_containment = containment
                    best_match_track_id = person.track_id

            if best_match_track_id is not None:
                person_epis[best_match_track_id].add(epi.epi_type)

        return person_epis
