"""
Definição das classes de EPI e mapeamento com o modelo YOLO.
Compatível com a modelagem do banco de dados e contrato OpenAPI (docs/openapi.yaml).
"""

from enum import Enum
from typing import Optional


class EpiType(str, Enum):
    """Tipos canônicos de EPI aceitos no BioShield AI."""
    MASCARA = "MASCARA"
    LUVAS = "LUVAS"
    AVENTAL = "AVENTAL"
    TOUCA = "TOUCA"
    PROTETOR_FACIAL = "PROTETOR_FACIAL"


# Dicionário de sinônimos / labels comuns gerados em datasets de treino (Roboflow, COCO, etc.)
# Mapeia rótulos em minúsculas para o EpiType correspondente.
EPI_LABEL_MAPPING = {
    # Máscara
    "mascara": EpiType.MASCARA,
    "mask": EpiType.MASCARA,
    "face_mask": EpiType.MASCARA,
    "surgical_mask": EpiType.MASCARA,
    "n95": EpiType.MASCARA,

    # Luvas
    "luva": EpiType.LUVAS,
    "luvas": EpiType.LUVAS,
    "glove": EpiType.LUVAS,
    "gloves": EpiType.LUVAS,

    # Avental
    "avental": EpiType.AVENTAL,
    "apron": EpiType.AVENTAL,
    "gown": EpiType.AVENTAL,
    "protective_suit": EpiType.AVENTAL,

    # Touca
    "touca": EpiType.TOUCA,
    "cap": EpiType.TOUCA,
    "head_cover": EpiType.TOUCA,
    "hair_net": EpiType.TOUCA,

    # Protetor facial
    "protetor_facial": EpiType.PROTETOR_FACIAL,
    "face_shield": EpiType.PROTETOR_FACIAL,
    "faceshield": EpiType.PROTETOR_FACIAL,
    "shield": EpiType.PROTETOR_FACIAL,
}

# Rótulos que identificam a pessoa
PERSON_LABELS = {"person", "pessoa", "human", "pedestrian"}


def normalize_class_name(raw_name: str) -> Optional[EpiType]:
    """
    Converte um nome de classe do modelo (ex: 'face_mask', 'gloves')
    para a enum canônica EpiType. Retorna None se não for um EPI monitorado.
    """
    clean_name = raw_name.lower().strip().replace("-", "_")
    return EPI_LABEL_MAPPING.get(clean_name)


def is_person_class(raw_name: str) -> bool:
    """Verifica se a classe detectada corresponde a uma pessoa."""
    clean_name = raw_name.lower().strip().replace("-", "_")
    return clean_name in PERSON_LABELS
