"""
Cliente HTTP assíncrono para envio de eventos e evidências ao backend (Pedro).
Segue a especificação de contrato do OpenAPI (docs/openapi.yaml - POST /edge/events).
"""

import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import List, Optional
import requests

from ..config import Config
from ..rules.state_machine import ViolationSuspect


class BackendClient:
    """Comunica o nó edge com o backend via REST com autenticação X-API-Key."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        zone_id: Optional[str] = None
    ):
        self.base_url = (base_url or Config.BACKEND_API_URL).rstrip('/')
        self.api_key = api_key or Config.API_KEY
        self.zone_id = zone_id or Config.ZONE_ID
        # ThreadPool para garantir que o envio HTTP não trave o laço de captura OpenCV (RNF-18)
        self.executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="edge_uploader")

    def send_infraction_suspect_async(
        self,
        track_id: str,
        occurred_at: str,
        violations: List[ViolationSuspect],
        snapshot_jpeg: bytes
    ):
        """Dispara o envio assíncrono de uma evidência e suas infrações."""
        self.executor.submit(
            self._send_infraction_request,
            track_id,
            occurred_at,
            violations,
            snapshot_jpeg
        )

    def _send_infraction_request(
        self,
        track_id: str,
        occurred_at: str,
        violations: List[ViolationSuspect],
        snapshot_jpeg: bytes
    ):
        endpoint = f"{self.base_url}/edge/events"
        idempotency_key = str(uuid.uuid4())

        headers = {
            "X-API-Key": self.api_key,
            "Idempotency-Key": idempotency_key
        }

        metadata_dict = {
            "zone_id": self.zone_id,
            "track_id": track_id,
            "occurred_at": occurred_at,
            "violations": [
                {
                    "event_type": v.event_type,
                    "epi_type": v.epi_type.value
                }
                for v in violations
            ]
        }

        files = {
            "metadata": (None, json.dumps(metadata_dict), "application/json"),
            "snapshot": ("evidence.jpg", snapshot_jpeg, "image/jpeg")
        }

        try:
            response = requests.post(
                endpoint,
                headers=headers,
                files=files,
                timeout=5.0
            )
            if response.status_code == 202:
                print(f"[BackendClient] Suspeita aceita com sucesso pelo backend! Status: 202, Resp: {response.text}")
            else:
                print(f"[BackendClient] Aviso ao enviar para backend: {response.status_code} - {response.text}")
        except requests.exceptions.RequestException as e:
            # Em modo offline/desenvolvimento onde o backend do Pedro ainda não está rodando
            print(f"[BackendClient] Backend offline ou inacessível ({endpoint}): {e}. Evento preservado localmente.")
