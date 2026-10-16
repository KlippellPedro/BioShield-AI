"""
Captura e fluxo de entrada para o pipeline de visão.
Suporta:
- Webcam (ex: 0, 1)
- Câmeras de rede RTSP / ONVIF
- Arquivos de vídeo (.mp4, .avi, etc.)
- Imagem estática individual (.jpg, .png, etc.)
- Pasta contendo múltiplas imagens baixadas
"""

import os
from pathlib import Path
import time
from typing import List, Optional, Tuple, Union
import cv2
import numpy as np

from ..config import Config

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


class CameraStream:
    """Gerencia a leitura de imagens de webcam, vídeo, imagem única ou pasta de imagens."""

    def __init__(self, source: Optional[Union[int, str]] = None, loop: bool = True):
        self.source = source if source is not None else Config.CAMERA_SOURCE
        self.loop = loop
        self.mode = "opencv"  # "opencv", "image", "folder"

        self.cap: Optional[cv2.VideoCapture] = None
        self.image_files: List[Path] = []
        self.current_image_idx = 0
        self.single_image: Optional[np.ndarray] = None
        self._is_opened = False

        self._init_source()

    def _init_source(self):
        """Identifica o tipo de fonte (webcam, imagem, pasta ou vídeo) e inicializa."""
        # Caso 1: Fonte é uma string apontando para arquivo ou pasta
        if isinstance(self.source, str):
            path = Path(self.source)

            # Se for uma pasta com imagens
            if path.is_dir():
                self.mode = "folder"
                self.image_files = sorted([
                    f for f in path.iterdir()
                    if f.suffix.lower() in IMAGE_EXTENSIONS
                ])
                if not self.image_files:
                    print(f"[CameraStream] AVISO: Nenhuma imagem encontrada na pasta: {path}")
                    self._is_opened = False
                else:
                    print(f"[CameraStream] Modo PASTA ativado: {len(self.image_files)} imagens encontradas em {path}")
                    self._is_opened = True
                return

            # Se for um arquivo de imagem individual
            if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
                self.mode = "image"
                print(f"[CameraStream] Modo IMAGEM ÚNICA ativado: {path}")
                img = cv2.imread(str(path))
                if img is None:
                    print(f"[CameraStream] Erro ao carregar imagem: {path}")
                    self._is_opened = False
                else:
                    self.single_image = img
                    self._is_opened = True
                return

        # Caso 2: Webcam, vídeo ou stream RTSP via OpenCV VideoCapture
        self.mode = "opencv"
        self._connect_opencv()

    def _connect_opencv(self) -> bool:
        if self.cap is not None:
            self.cap.release()

        print(f"[CameraStream] Conectando à fonte de vídeo/webcam: {self.source}...")
        if isinstance(self.source, int):
            self.cap = cv2.VideoCapture(self.source, cv2.CAP_DSHOW)
        else:
            self.cap = cv2.VideoCapture(str(self.source))

        if self.cap.isOpened():
            self._is_opened = True
            print(f"[CameraStream] Conexão OpenCV estabelecida com sucesso.")
            return True
        else:
            self._is_opened = False
            print(f"[CameraStream] Não foi possível abrir a fonte: {self.source}")
            return False

    def read(self) -> Tuple[bool, Optional[np.ndarray]]:
        """Lê o próximo quadro de acordo com a fonte configurada."""
        # Modo: Imagem única
        if self.mode == "image":
            if self.single_image is None:
                return False, None
            # Retorna uma cópia para o pipeline processar continuamente
            return True, self.single_image.copy()

        # Modo: Pasta de imagens
        if self.mode == "folder":
            if not self.image_files:
                return False, None

            if self.current_image_idx >= len(self.image_files):
                if self.loop:
                    self.current_image_idx = 0
                else:
                    return False, None

            img_path = self.image_files[self.current_image_idx]
            frame = cv2.imread(str(img_path))
            self.current_image_idx += 1

            if frame is None:
                return False, None
            return True, frame

        # Modo: VideoCapture (webcam, RTSP ou arquivo de vídeo)
        if not self._is_opened or self.cap is None:
            if not self._connect_opencv():
                time.sleep(1.0)
                return False, None

        ret, frame = self.cap.read()
        if not ret or frame is None:
            # Se for vídeo e terminou, volta pro início se loop=True
            if isinstance(self.source, str) and self.loop and self.cap is not None:
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ret, frame = self.cap.read()
                if ret and frame is not None:
                    return True, frame

            print("[CameraStream] Sinal indisponível. Tentando reconectar...")
            self._is_opened = False
            time.sleep(1.0)
            self._connect_opencv()
            return False, None

        return True, frame

    def release(self):
        """Libera os recursos de captura."""
        if self.cap is not None:
            self.cap.release()
            self._is_opened = False
        self.single_image = None
        self.image_files.clear()
        print("[CameraStream] Recursos de captura liberados.")
