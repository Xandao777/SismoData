import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from sismodata.banco import aplicar, ler_bronze, resumo
from sismodata.fonte import transformar

DIA_1 = 1704067200000
DIA_2 = DIA_1 + 86_400_000


def evento(id_evento="abc", quando=DIA_1, revisao=DIA_1 + 100, mag=5):
    return {
        "type": "Feature", "id": id_evento,
        "properties": {"time": quando, "updated": revisao, "mag": mag, "place": "Teste"},
        "geometry": {"type": "Point", "coordinates": [-44, -20, 13]},
    }


class PipelineTest(unittest.TestCase):
    def setUp(self):
        temporario = TemporaryDirectory()
        self.addCleanup(temporario.cleanup)
        self.db = Path(temporario.name) / "sismos.sqlite3"

    def carregar(self, *entradas):
        return aplicar(transformar(entradas), self.db)

    def test_reexecutar_mesmas_revisoes_nao_altera_tabelas(self):
        self.carregar(evento(), evento("def"))
        antes = resumo(self.db)
        r = self.carregar(*ler_bronze(self.db))
        self.assertEqual((r["novas_revisoes"], r["alteracoes_silver"]), (0, 0))
        self.assertEqual(resumo(self.db), antes)

    def test_revisao_nova_substitui_silver_e_move_gold_de_dia(self):
        self.carregar(evento())
        self.carregar(evento(quando=DIA_2, revisao=DIA_2 + 400, mag=5.8))
        r = resumo(self.db)
        self.assertEqual(r["totais"], {"bronze": 2, "silver": 1, "gold": 1})
        self.assertEqual(r["dias"][0]["dia_utc"], "2024-01-02")
        self.assertEqual(r["dias"][0]["maior_magnitude"], 5.8)

    def test_uma_revisao_atrasada_nao_reverte_silver(self):
        self.carregar(evento(revisao=DIA_1 + 500, mag=6))
        r = self.carregar(evento(revisao=DIA_1 + 200, mag=5))
        self.assertEqual((r["novas_revisoes"], r["alteracoes_silver"]), (1, 0))
        self.assertEqual(resumo(self.db)["dias"][0]["maior_magnitude"], 6)

    def test_lote_deduplica_repeticoes(self):
        r = self.carregar(evento(), evento(), evento("def"))
        self.assertEqual(r["bronze"], 2)
        self.assertEqual(resumo(self.db)["dias"][0]["total"], 2)

    def test_coordenada_invalida_nao_vira_zero(self):
        e = evento()
        e["geometry"]["coordinates"] = [-44, -190, 13]
        with self.assertRaisesRegex(ValueError, "a carga foi cancelada"):
            self.carregar(e)
        self.assertFalse(self.db.exists())

    def test_conflito_na_mesma_revisao_reverte_lote(self):
        self.carregar(evento())
        antes = resumo(self.db)
        with self.assertRaisesRegex(ValueError, "mudou sem trocar a chave"):
            self.carregar(evento("def"), evento(mag=7))
        self.assertEqual(resumo(self.db), antes)

    def test_banco_preserva_campos_originais(self):
        e = evento()
        e["properties"]["extra"] = "mantido na Bronze"
        self.carregar(e)
        self.assertEqual(ler_bronze(self.db), [e])
        with closing(sqlite3.connect(self.db)) as con:
            self.assertEqual(con.execute("SELECT latitude, longitude FROM silver").fetchone(), (-20, -44))

    def test_resumo_gold_bate_com_silver(self):
        self.carregar(evento(), evento("def", quando=DIA_2, revisao=DIA_2 + 100))
        r = resumo(self.db)
        self.assertEqual(r["totais"]["gold"], 2)
        self.assertTrue(r["soma_gold_igual_silver"])


if __name__ == "__main__":
    unittest.main()
