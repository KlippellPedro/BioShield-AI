"""
Gera o snapshot nítido da evidência visual no instante exato da suspeita.
"""

from typing import Tuple
import cv2
import numpy as np


class SnapshotGenerator:
    """Produz a evidência visual nítida para confirmação da 2ª IA no backend."""

    @staticmethod
    def generate_jpeg(frame: np.ndarray, quality: int = 95) -> bytes:
        """
        Codifica o quadro nítido original em JPEG de alta qualidade para análise no servidor.
        """
        # Garante que o frame está em formato BGR padrão
        encode_params = [int(cv2.IMWRITE_JPEG_QUALITY), quality]
        success, encoded = cv2.imencode('.jpg', frame, encode_params)
        if not success:
            raise RuntimeError("Não foi possível gerar snapshot JPEG da evidência.")
        return encoded.tobytes()
