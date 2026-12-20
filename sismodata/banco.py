import json
import sqlite3
from contextlib import closing
from pathlib import Path

BANCO = Path("/dados/sismos.sqlite3")
ESQUEMA = """
CREATE TABLE IF NOT EXISTS bronze (
    evento_id TEXT NOT NULL, revisao_ms INTEGER NOT NULL, geojson TEXT NOT NULL,
    PRIMARY KEY (evento_id, revisao_ms)
);
CREATE TABLE IF NOT EXISTS silver (
    evento_id TEXT PRIMARY KEY NOT NULL, revisao_ms INTEGER NOT NULL,
    ocorrido_ms INTEGER NOT NULL, dia_utc TEXT NOT NULL, magnitude REAL NOT NULL,
    profundidade_km REAL NOT NULL, latitude REAL NOT NULL, longitude REAL NOT NULL, local TEXT
);
CREATE INDEX IF NOT EXISTS silver_dia ON silver(dia_utc);
CREATE TABLE IF NOT EXISTS gold (
    dia_utc TEXT PRIMARY KEY NOT NULL, total INTEGER NOT NULL,
    maior_magnitude REAL NOT NULL, profundidade_media_km REAL NOT NULL
);
"""

UPSERT = """
INSERT INTO silver VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(evento_id) DO UPDATE SET
    revisao_ms=excluded.revisao_ms, ocorrido_ms=excluded.ocorrido_ms, dia_utc=excluded.dia_utc,
    magnitude=excluded.magnitude, profundidade_km=excluded.profundidade_km,
    latitude=excluded.latitude, longitude=excluded.longitude, local=excluded.local
WHERE excluded.revisao_ms > silver.revisao_ms
"""


def aplicar(eventos, caminho=BANCO):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(caminho, timeout=30)) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(ESQUEMA)
        with db:
            db.execute("BEGIN IMMEDIATE")
            antes = db.total_changes
            for e in eventos:
                row = db.execute(
                    "SELECT geojson FROM bronze WHERE evento_id=? AND revisao_ms=?",
                    (e.id, e.revisao_ms),
                ).fetchone()
                if row and row[0] != e.bruto:
                    raise ValueError(f"Revisao {e.revisao_ms} do evento {e.id} mudou sem trocar a chave.")
                if not row:
                    db.execute("INSERT INTO bronze VALUES (?, ?, ?)", (e.id, e.revisao_ms, e.bruto))
            novas = db.total_changes - antes
            antes = db.total_changes
            db.executemany(UPSERT, [e.silver() for e in sorted(eventos, key=lambda e: e.revisao_ms)])
            atualizados = db.total_changes - antes
            if atualizados:
                db.execute("DELETE FROM gold")
                db.execute("""
                    INSERT INTO gold
                    SELECT dia_utc, count(*), max(magnitude), round(avg(profundidade_km), 2)
                    FROM silver GROUP BY dia_utc
                """)
            contagens = {t: db.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
                         for t in ("bronze", "silver", "gold")}
    return {"novas_revisoes": novas, "alteracoes_silver": atualizados, **contagens}


def ler_bronze(caminho=BANCO):
    if not caminho.is_file():
        raise ValueError("Ainda nao ha dados. Rode a coleta real primeiro.")
    with closing(sqlite3.connect(caminho)) as db:
        return [json.loads(x[0]) for x in db.execute("SELECT geojson FROM bronze ORDER BY revisao_ms")]


def resumo(caminho=BANCO):
    if not caminho.is_file():
        raise ValueError("Ainda nao ha dados. Rode a coleta real primeiro.")
    with closing(sqlite3.connect(caminho)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        totais = {t: db.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
                  for t in ("bronze", "silver", "gold")}
        dias = [dict(x) for x in db.execute("SELECT * FROM gold ORDER BY dia_utc DESC")]
        consistencia = sum(d["total"] for d in dias) == totais["silver"]
    return {"totais": totais, "soma_gold_igual_silver": consistencia, "dias": dias}

