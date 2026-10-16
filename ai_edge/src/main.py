"""
BioShield AI — Edge Vision (1ª IA)
Loop principal: Captura -> Detecção (YOLOv8) -> Rastreamento -> Regras de EPI -> Evidência -> Envio ao Backend.
Suporta webcam, vídeos, imagens isoladas ou pastas inteiras de imagens baixadas.
"""

import argparse
import time
from pathlib import Path
import cv2
import numpy as np

from .config import Config
from .capture.camera_stream import CameraStream
from .capture.frame_buffer import FrameBuffer
from .detection.yolo_detector import YoloDetector
from .rules.association import EpiAssociator
from .rules.state_machine import EpiStateMachine
from .evidence.snapshot_generator import SnapshotGenerator
from .api_client.backend_client import BackendClient


def parse_args():
    parser = argparse.ArgumentParser(description="BioShield AI - Detecção de EPIs e Pessoas")
    parser.add_argument(
        "--source",
        type=str,
        default=str(Config.CAMERA_SOURCE),
        help="Fonte de entrada: índice da webcam (ex: 0), caminho de uma imagem, pasta de imagens ou vídeo."
    )
    parser.add_argument(
        "--conf",
        type=float,
        default=Config.CNN_CONF_THRESHOLD,
        help=f"Limiar de confiança para detecção (padrão: {Config.CNN_CONF_THRESHOLD})"
    )
    parser.add_argument(
        "--no-blur",
        action="store_true",
        help="Desativa o desfoque facial de privacidade na tela durante testes de bancada."
    )
    parser.add_argument(
        "--save",
        type=str,
        default=None,
        help="Caminho opcional para salvar o resultado da imagem com anotações (ex: resultado.jpg)"
    )
    return parser.parse_args()


def draw_hud(
    frame: np.ndarray,
    fps: float,
    person_count: int,
    violation_count: int,
    source_name: str
):
    """Desenha painel informativo superior (HUD) na janela de vídeo."""
    h, w = frame.shape[:2]
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, 42), (25, 25, 25), -1)
    cv2.addWeighted(overlay, 0.75, frame, 0.25, 0, frame)

    text = f"BioShield AI | Fonte: {source_name} | FPS: {fps:.1f} | Pessoas: {person_count} | Suspeitas: {violation_count}"
    cv2.putText(frame, text, (15, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.60, (0, 255, 200), 2)


def draw_visual_feedback(
    frame: np.ndarray,
    persons,
    epis,
    person_epis,
    state_machine: EpiStateMachine
):
    """Renderiza caixas delimitadoras e etiquetas de conformidade de EPIs."""
    # Desenha EPIs detectados (caixas menores, cor azul/ciano)
    for epi in epis:
        x1, y1, x2, y2 = epi.bbox
        epi_name = epi.epi_type.value if epi.epi_type else epi.class_name
        cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 200, 0), 2)
        cv2.putText(
            frame,
            f"{epi_name} ({epi.confidence:.2f})",
            (x1, max(15, y1 - 6)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (255, 200, 0),
            1
        )

    # Desenha pessoas e status de conformidade
    for person in persons:
        x1, y1, x2, y2 = person.bbox
        tid = person.track_id
        present = person_epis.get(tid, set()) if tid is not None else set()
        missing = state_machine.required_epis - present

        is_compliant = len(missing) == 0
        box_color = (0, 220, 0) if is_compliant else (0, 0, 255)  # Verde ou Vermelho

        cv2.rectangle(frame, (x1, y1), (x2, y2), box_color, 2)

        # Informações sobre a pessoa
        track_str = f"Track #{tid}" if tid is not None else "Pessoa"
        status_str = "CONFORME" if is_compliant else f"FALTA: {', '.join([e.value for e in missing])}"

        # Fundo para a legenda da pessoa
        cv2.rectangle(frame, (x1, y1 - 25), (x1 + 240, y1), box_color, -1)
        cv2.putText(
            frame,
            f"{track_str} | {status_str}",
            (x1 + 5, y1 - 7),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (255, 255, 255),
            1
        )


def main():
    args = parse_args()

    # Trata fonte: se for numérico converte para int (índice da webcam), senão string
    source = int(args.source) if args.source.isdigit() else args.source

    print("=" * 60)
    print("  BioShield AI — Módulo de Visão Computacional Edge")
    print(f"  Fonte configurada: {source}")
    print(f"  Modelo YOLO: {Config.MODEL_PATH}")
    print(f"  EPIs obrigatórios: {[e.value if hasattr(e, 'value') else e for e in Config.DEFAULT_REQUIRED_EPI]}")
    print(f"  Tolerância T_remocao: {Config.T_REMOCAO_SECONDS}s")
    print("=" * 60)

    camera = CameraStream(source=source)
    detector = YoloDetector(conf_threshold=args.conf)
    associator = EpiAssociator()
    state_machine = EpiStateMachine()
    backend_client = BackendClient()

    prev_time = time.time()
    fps = 0.0
    anonymize = Config.ANONYMIZE_STREAM and not args.no_blur

    try:
        while True:
            ret, frame = camera.read()
            if not ret or frame is None:
                # Se for imagem única ou pasta sem loop e acabou
                if camera.mode in ("image", "folder"):
                    print("[Edge] Fim da leitura de imagens.")
                    break
                time.sleep(0.05)
                continue

            current_time = time.time()
            fps = 0.9 * fps + 0.1 * (1.0 / max(1e-5, current_time - prev_time))
            prev_time = current_time

            # 1. Inferência com YOLO e rastreamento contínuo
            persons, epis = detector.track(frame)

            # 2. Associação geométrica de EPIs para cada pessoa
            person_epis = associator.associate(persons, epis)

            # 3. Máquina de regras temporais (T_remocao, Tipo A, Tipo B)
            violations = state_machine.update(person_epis, current_time=current_time)

            # 4. Caso haja violações confirmadas além da tolerância, gera evidência nítida e despacha
            if violations:
                print(f"[Edge] >>> {len(violations)} suspeita(s) de infração detectada(s)!")
                grouped: dict = {}
                for v in violations:
                    grouped.setdefault(v.track_id, []).append(v)

                snapshot_bytes = SnapshotGenerator.generate_jpeg(frame)

                for tid, viols in grouped.items():
                    occurred_at = viols[0].occurred_at
                    backend_client.send_infraction_suspect_async(
                        track_id=tid,
                        occurred_at=occurred_at,
                        violations=viols,
                        snapshot_jpeg=snapshot_bytes
                    )

            # 5. Visualização na tela
            if Config.SHOW_DISPLAY:
                display_frame = frame.copy()

                if anonymize and persons:
                    person_boxes = [p.bbox for p in persons]
                    display_frame = FrameBuffer.blur_faces(display_frame, person_boxes)

                draw_visual_feedback(display_frame, persons, epis, person_epis, state_machine)
                source_label = Path(str(source)).name if isinstance(source, str) else f"Cam #{source}"
                draw_hud(display_frame, fps, len(persons), len(violations), source_label)

                # Salva imagem anotada se solicitado
                if args.save:
                    cv2.imwrite(args.save, display_frame)
                    print(f"[Edge] Resultado anotado salvo em: {args.save}")
                    args.save = None  # Salva apenas uma vez

                cv2.imshow("BioShield AI - Monitoramento Edge", display_frame)

                # Se estiver no modo imagem ou pasta, espera um tempo ajustável
                wait_time = 30 if camera.mode == "folder" else 1
                key = cv2.waitKey(wait_time) & 0xFF
                if key == ord('q'):
                    print("[Edge] Encerrando visualização a pedido do operador.")
                    break
                elif key == 32:  # Barra de espaço: pausa / avança
                    cv2.waitKey(0)

    except KeyboardInterrupt:
        print("[Edge] Encerrando pelo teclado (Ctrl+C)...")
    finally:
        camera.release()
        cv2.destroyAllWindows()
        print("[Edge] Recursos liberados com sucesso.")


if __name__ == "__main__":
    main()
