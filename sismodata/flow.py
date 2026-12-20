from typing import Literal

from prefect import flow, get_run_logger, task
from prefect.cache_policies import NO_CACHE

from . import banco, fonte


@task(name="extrair-usgs", retries=2, retry_delay_seconds=[5, 15], cache_policy=NO_CACHE)
def extrair():
    eventos = fonte.baixar()
    get_run_logger().info("USGS: %d registros recebidos.", len(eventos))
    return eventos


@task(name="ler-bronze", cache_policy=NO_CACHE)
def recuperar():
    eventos = banco.ler_bronze()
    get_run_logger().info("Reprocessamento offline: %d revisoes da Bronze.", len(eventos))
    return eventos


@task(name="validar-e-tipar", cache_policy=NO_CACHE)
def preparar(eventos):
    validados = fonte.transformar(eventos)
    get_run_logger().info("%d revisoes validas e unicas.", len(validados))
    return validados


@task(name="gravar-bronze-silver-gold", cache_policy=NO_CACHE)
def gravar(eventos):
    resultado = banco.aplicar(eventos)
    get_run_logger().info(
        "Novas revisoes: %d | alteracoes na Silver: %d | Bronze: %d | Silver: %d | Gold: %d dias",
        resultado["novas_revisoes"], resultado["alteracoes_silver"],
        resultado["bronze"], resultado["silver"], resultado["gold"],
    )
    return resultado


@flow(name="catalogo-sismico", persist_result=False)
def pipeline(modo: Literal["coleta", "reprocessar"] = "coleta"):
    eventos = extrair() if modo == "coleta" else recuperar()
    return gravar(preparar(eventos))

