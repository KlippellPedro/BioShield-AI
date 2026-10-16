"""
Módulo de configuração do ai_edge.
Carrega parâmetros de ambiente (.env) para visão computacional e integração.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Localiza o arquivo .env na raiz do projeto (dois níveis acima de ai_edge/src)
_ROOT_DIR = Path(__file__).resolve().parent.parent.parent
_ENV_PATH = _ROOT_DIR / ".env"

if _ENV_PATH.exists():
    load_dotenv(dotenv_path=_ENV_PATH)
else:
    load_dotenv()  # fallback padrão

class Config:
    """Configurações globais do nó edge."""
    # Fonte de vídeo: 0 para webcam padrão, ou string com caminho de vídeo / RTSP
    _raw_source = os.getenv("CAMERA_SOURCE", "0")
    CAMERA_SOURCE = int(_raw_source) if _raw_source.isdigit() else _raw_source

    PROCESSING_FPS = int(os.getenv("PROCESSING_FPS", "15"))
    CNN_CONF_THRESHOLD = float(os.getenv("CNN_CONF_THRESHOLD", "0.50"))
    T_REMOCAO_SECONDS = int(os.getenv("T_REMOCAO_SECONDS", "5"))

    # Backend API e autenticação
    BACKEND_API_URL = os.getenv("BACKEND_API_URL", "http://localhost:5000/api")
    API_KEY = os.getenv("API_KEY", "bioshield-edge-secret-key")
    ZONE_ID = os.getenv("ZONE_ID", "00000000-0000-0000-0000-000000000001")

    # Caminho do modelo YOLO
    # Se existir modelo treinado em models/epi_best.pt, usa ele; senão usa yolov8n.pt
    _custom_model = _ROOT_DIR / "ai_edge" / "models" / "epi_best.pt"
    MODEL_PATH = os.getenv("MODEL_PATH", str(_custom_model) if _custom_model.exists() else "yolov8n.pt")

    # Lista de EPIs exigidos por padrão na zona (pode vir da API de zonas do backend)
    # Valores: MASCARA, LUVAS, AVENTAL, TOUCA, PROTETOR_FACIAL
    DEFAULT_REQUIRED_EPI = ["MASCARA", "AVENTAL", "LUVAS"]

    # Privacidade (LGPD): desfoque de rostos em tempo real na tela do edge
    ANONYMIZE_STREAM = os.getenv("ANONYMIZE_STREAM", "True").lower() in ("true", "1", "yes")

    # Exibição visual (cv2.imshow)
    SHOW_DISPLAY = os.getenv("SHOW_DISPLAY", "True").lower() in ("true", "1", "yes")
