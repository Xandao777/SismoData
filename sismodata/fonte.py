import json
import math
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.request import Request, urlopen

URL = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_week.geojson"


@dataclass(frozen=True)
class Evento:
    id: str
    revisao_ms: int
    ocorrido_ms: int
    dia_utc: str
    magnitude: float
    profundidade_km: float
    latitude: float
    longitude: float
    local: str | None
    bruto: str

    def silver(self):
        return (self.id, self.revisao_ms, self.ocorrido_ms, self.dia_utc,
                self.magnitude, self.profundidade_km, self.latitude, self.longitude, self.local)


def baixar():
    pedido = Request(URL, headers={"User-Agent": "SismoData-projeto-academico/1.0"})
    with urlopen(pedido, timeout=20) as resposta:
        bruto = resposta.read(8_000_001)
    if len(bruto) > 8_000_000:
        raise ValueError("Feed maior que o limite de 8 MB.")
    documento = json.loads(bruto)
    if not isinstance(documento, dict) or documento.get("type") != "FeatureCollection":
        raise ValueError("Resposta fora do formato GeoJSON esperado.")
    eventos = documento.get("features")
    if not isinstance(eventos, list):
        raise ValueError("O GeoJSON nao traz a lista de eventos.")
    contagem = documento.get("metadata", {}).get("count")
    if type(contagem) is not int or contagem != len(eventos):
        raise ValueError("A contagem do feed nao bate com o corpo da resposta.")
    return eventos


def numero(valor):
    if type(valor) not in (float, int) or not math.isfinite(valor):
        raise ValueError("Valor numerico invalido.")
    return float(valor)


def normalizar(bruto):
    id_evento = bruto["id"]
    prop = bruto["properties"]
    geo = bruto["geometry"]
    if (not isinstance(id_evento, str) or not id_evento.strip()
            or bruto["type"] != "Feature" or geo["type"] != "Point"):
        raise ValueError("Identificador ou geometria invalida.")
    atualizado, ocorrido = prop["updated"], prop["time"]
    if type(atualizado) is not int or type(ocorrido) is not int or min(atualizado, ocorrido) <= 0:
        raise ValueError("Data invalida.")
    lon, lat, profundidade = map(numero, geo["coordinates"])
    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
        raise ValueError("Coordenadas fora da faixa.")
    magnitude = numero(prop["mag"])
    dia = datetime.fromtimestamp(ocorrido / 1000, timezone.utc).date().isoformat()
    local = prop.get("place")
    local = local.strip() or None if isinstance(local, str) else None
    return Evento(id_evento, atualizado, ocorrido, dia, magnitude, profundidade, lat, lon,
                  local, json.dumps(bruto, sort_keys=True, ensure_ascii=False, separators=(",", ":")))


def transformar(eventos):
    registros = {}
    for bruto in eventos:
        try:
            e = normalizar(bruto)
        except (KeyError, TypeError, ValueError, OverflowError, OSError) as erro:
            id_evento = bruto.get("id", "?") if isinstance(bruto, dict) else "?"
            raise ValueError(f"Evento {id_evento!r} invalido: a carga foi cancelada.") from erro
        chave = (e.id, e.revisao_ms)
        existente = registros.get(chave)
        if existente and existente.bruto != e.bruto:
            raise ValueError(f"Evento {e.id} com duas versoes para a mesma revisao.")
        registros[chave] = e
    return list(registros.values())

