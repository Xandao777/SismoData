# SismoData

Trabalho final de Orquestração de Workflows. Projeto individual de Alexandre Avelar Januario.

## Problema

O catálogo do USGS recebe eventos novos e revisões de eventos já publicados. Se alguém apenas concatenar os arquivos baixados ao longo da semana, o mesmo terremoto pode aparecer várias vezes no relatório. O SismoData guarda os registros originais, mantém a revisão mais recente de cada evento e calcula um resumo por dia em UTC.

A fonte é o feed público de magnitude 4,5+ dos últimos sete dias. O histórico local cresce conforme o pipeline roda: não é um catálogo completo nem um sistema de alerta. Um evento que sai da janela continua no histórico local. A fonte não informa remoções nesse feed; o projeto não tenta reconciliar exclusões nem revisões que nunca apareceram na janela consultada.

## Arquitetura

```text
USGS (GeoJSON) ──► extrair ──► validar e tipar ──► gravar no SQLite
                                                    │
                                         Bronze → Silver → Gold
```

| Camada | O que guarda | Chave |
| --- | --- | --- |
| Bronze | GeoJSON original de cada revisão recebida. | ID do evento + timestamp de revisão |
| Silver | Uma linha por evento, com data UTC, magnitude, profundidade, coordenadas e local. | ID do evento |
| Gold | Total de eventos, maior magnitude e profundidade média por dia UTC. | Data UTC |

O Prefect agenda a coleta a cada seis horas, em UTC. A tarefa de extração tem duas retentativas automáticas (5 e 15 segundos). Se o feed vier com um registro inválido, a validação falha antes da gravação. A execução e seus logs ficam visíveis na interface.

## Por que essas escolhas?

- **Prefect:** o fluxo é curto, com etapas em Python que também consigo testar isoladamente. As tarefas e as retentativas ficam explícitas, sem precisar manter um segundo orquestrador. Não há modelo de ML neste trabalho.
- **SQLite para os dados:** o laboratório tem um único worker e não precisa de um banco analítico separado. O arquivo fica no volume Docker. O PostgreSQL do Compose é usado pelo servidor do Prefect para seus próprios metadados.
- **Gravação idempotente:** a Bronze não duplica a mesma revisão. A Silver só aceita uma revisão mais nova que a atual. A Gold é refeita dentro da mesma transação se a Silver mudar, inclusive quando uma revisão move o evento de um dia para outro. Se nada mudar, a Gold não é recriada. A transação também impede deixar as camadas pela metade se houver um erro.
- **Reprocessamento:** o modo `reprocessar` usa as revisões já guardadas na Bronze, sem consultar a API. Dá pra repetir a mesma entrada e comparar os resultados, mesmo que o USGS publique algo novo.

## Rodar do zero

Com o Docker Desktop aberto e acesso à internet, rode na pasta do projeto:

```bash
docker compose up -d --build
docker compose ps -a
```

Abra o [Prefect local](http://127.0.0.1:4214). O container `deploy` registra o pool e o deployment; aparecer como `Exited (0)` é normal. Não é necessária chave de API.

1. Em **Deployments**, abra **catalogo-sismico / periodico** e clique em **Run**. Use `modo=coleta`.
2. Em **Runs**, abra a execução e aguarde **Completed**. No log, confira quantos registros vieram do USGS e quantas linhas foram gravadas em cada camada.
3. Para ver os resultados e executar a suíte:

```bash
docker compose exec worker python -m sismodata.consulta
docker compose exec worker python -m unittest discover -s tests -v
```

4. Para confirmar que repetir a mesma entrada não duplica nada, rode o mesmo deployment com `modo=reprocessar`. No log dessa execução, confira **Novas revisões = 0** e **alterações na Silver = 0**. O comando de consulta deve retornar os mesmos totais. Faça o teste entre duas coletas agendadas para comparar a mesma base.

O SQLite fica em `/dados/sismos.sqlite3` no volume Docker. `docker compose down` encerra o ambiente sem apagar os volumes.

## Verificação

A [validação](docs/validacao.md) mostra a coleta real, o reprocessamento e o teste controlado de retentativa.

## Vídeo

**Link do pitch:** https://www.youtube.com/watch?v=mDZWsP4K2fA

## Fontes

- [USGS: formato GeoJSON](https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php)
- [USGS: feed de magnitude 4,5+ da última semana](https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_week.geojson)
- [Prefect: documentação da versão 3](https://docs.prefect.io/v3/)
