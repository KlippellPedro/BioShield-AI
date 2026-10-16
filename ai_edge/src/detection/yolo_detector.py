"""
Wrapper do YOLOv8 (Ultralytics) para inferência e rastreamento em tempo real.
Localiza pessoas e equipamentos de proteção individual (EPIs) em cada quadro.
"""

from dataclasses import dataclass
from typing import List, Optional, Tuple
import numpy as np
from ultralytics import YOLO

from .epi_classes import EpiType, is_person_class, normalize_class_name
from ..config import Config


@dataclass
class Detection:
    """Representa um objeto detectado na cena."""
    bbox: Tuple[int, int, int, int]  # (x1, y1, x2, y2)
    confidence: float
    class_name: str
    is_person: bool
    epi_type: Optional[EpiType] = None
    track_id: Optional[int] = None

    @property
    def center(self) -> Tuple[int, int]:
        x1, y1, x2, y2 = self.bbox
        return (int((x1 + x2) / 2), int((y1 + y2) / 2))

    @property
    def area(self) -> int:
        x1, y1, x2, y2 = self.bbox
        return max(0, x2 - x1) * max(0, y2 - y1)


class YoloDetector:
    """Gerencia o modelo YOLOv8 para detecção e rastreamento de pessoas e EPIs."""

    def __init__(self, model_path: Optional[str] = None, conf_threshold: Optional[float] = None):
        self.model_path = model_path or Config.MODEL_PATH
        self.conf_threshold = conf_threshold or Config.CNN_CONF_THRESHOLD
        print(f"[YoloDetector] Carregando modelo YOLO de: {self.model_path}")
        self.model = YOLO(self.model_path)
        self.class_names = self.model.names

    def track(self, frame: np.ndarray) -> Tuple[List[Detection], List[Detection]]:
        """
        Executa inferência com rastreamento contínuo (MOT / ByteTrack).
        Retorna duas listas: (pessoas_detectadas, epis_detectados).
        """
        # Executa model.track para manter o mesmo track_id entre quadros
        results = self.model.track(
            source=frame,
            conf=self.conf_threshold,
            persist=True,
            tracker="bytetrack.yaml",
            verbose=False
        )

        persons: List[Detection] = []
        epis: List[Detection] = []

        if not results or len(results) == 0:
            return persons, epis

        result = results[0]
        boxes = result.boxes

        if boxes is None or len(boxes) == 0:
            return persons, epis

        for box in boxes:
            cls_id = int(box.cls[0].item())
            raw_class_name = self.class_names.get(cls_id, str(cls_id))
            conf = float(box.conf[0].item())
            xyxy = box.xyxy[0].cpu().numpy().astype(int)
            x1, y1, x2, y2 = int(xyxy[0]), int(xyxy[1]), int(xyxy[2]), int(xyxy[3])
            bbox = (x1, y1, x2, y2)

            track_id = int(box.id[0].item()) if box.id is not None else None

            if is_person_class(raw_class_name):
                persons.append(Detection(
                    bbox=bbox,
                    confidence=conf,
                    class_name="person",
                    is_person=True,
                    epi_type=None,
                    track_id=track_id
                ))
            else:
                epi_type = normalize_class_name(raw_class_name)
                # Mesmo que o modelo use outros nomes, registramos como EPI se for mapeável
                if epi_type is not None:
                    epis.append(Detection(
                        bbox=bbox,
                        confidence=conf,
                        class_name=raw_class_name,
                        is_person=False,
                        epi_type=epi_type,
                        track_id=track_id
                    ))

        return persons, epis
