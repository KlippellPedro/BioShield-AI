"""
Buffer volátil de quadros em memória com desfoque facial (Privacy by Design / LGPD).
Mantém o quadro nítido apenas em memória e aplica desfoque na transmissão/visualização comum.
"""

from typing import List, Tuple
import cv2
import numpy as np


class FrameBuffer:
    """Gerencia privacidade visual e liberação seletiva de imagens de evidência."""

    @staticmethod
    def blur_faces(frame: np.ndarray, person_bboxes: List[Tuple[int, int, int, int]]) -> np.ndarray:
        """
        Aplica desfoque gaussiano na região estimada do rosto (terço superior do corpo)
        para garantir anonimização em tempo real (LGPD) no monitoramento contínuo.
        """
        anonymized = frame.copy()
        h, w = frame.shape[:2]

        for (x1, y1, x2, y2) in person_bboxes:
            # Garante limites válidos dentro do quadro
            x1 = max(0, x1)
            y1 = max(0, y1)
            x2 = min(w, x2)
            y2 = min(h, y2)

            box_h = y2 - y1
            box_w = x2 - x1

            if box_h <= 10 or box_w <= 10:
                continue

            # Região aproximada da cabeça / face (terço superior da caixa corporal)
            face_y1 = y1
            face_y2 = y1 + int(box_h * 0.35)
            face_x1 = max(0, x1 + int(box_w * 0.15))
            face_x2 = min(w, x2 - int(box_w * 0.15))

            if face_y2 > face_y1 and face_x2 > face_x1:
                roi = anonymized[face_y1:face_y2, face_x1:face_x2]
                # Aplica desfoque gaussiano forte
                blurred_roi = cv2.GaussianBlur(roi, (51, 51), 30)
                anonymized[face_y1:face_y2, face_x1:face_x2] = blurred_roi

        return anonymized

    @staticmethod
    def encode_jpeg(frame: np.ndarray, quality: int = 90) -> bytes:
        """Converte quadro numpy em bytes JPEG."""
        success, buffer = cv2.imencode('.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
        if not success:
            raise ValueError("Falha ao codificar imagem em JPEG.")
        return buffer.tobytes()
