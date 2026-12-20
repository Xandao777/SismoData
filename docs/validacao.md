# Validação local

Rodada de 19/12/2026, com Prefect 3.7.6 via Docker e o feed público do USGS.

| Execução no Prefect | Estado | Revisões novas | Alterações na Silver | Bronze / Silver / Gold |
| --- | --- | ---: | ---: | --- |
| [Coleta real](http://127.0.0.1:4214/runs/flow-run/f73b6ea3-2079-48b4-bd71-5e94acc5c482) | Completed | 113 | 113 | 113 revisões / 113 eventos / 7 dias |
| [Reprocessamento da Bronze](http://127.0.0.1:4214/runs/flow-run/060fbd05-25f4-4afa-9afe-83280c8fc53c) | Completed | 0 | 0 | 113 revisões / 113 eventos / 7 dias |

Os links apontam para o Prefect local da máquina de teste. Para repetir, inicie o deployment `catalogo-sismico/periodico` com `modo=coleta`, consulte o resumo, execute novamente com `modo=reprocessar` e compare. O número de eventos recebidos do USGS varia com o dia.

Na rodada, o [comando de consulta](../README.md#rodar-do-zero) retornou 7 linhas. A soma dos totais diários deu 113, igual à quantidade de eventos na Silver. Conferi também os valores de cada dia antes e depois do reprocessamento: ficaram iguais.

## Retentativa

No [teste controlado](http://127.0.0.1:4214/runs/flow-run/4740f4b5-dc8b-4572-b31b-3728c4cf6db3), simulei um timeout só na primeira tentativa da tarefa de extração. O Prefect registrou a retentativa após 5 segundos. A segunda chamada foi real e retornou 113 registros. Esse teste não escreveu no banco.

## Testes automatizados

Os **8 testes** da imagem Docker passaram. Eles cobrem reprocessamento sem duplicidade, revisão posterior e atrasada, camada Gold após mudança de dia, deduplicação no lote, coordenada inválida, conflito de revisão com rollback e preservação do GeoJSON na Bronze.

```bash
docker compose exec worker python -m unittest discover -s tests -v
```
