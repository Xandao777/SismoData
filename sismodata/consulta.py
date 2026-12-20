import argparse
import json

from .banco import resumo


def main():
    parser = argparse.ArgumentParser(description="Resumo diario do catalogo sismico em UTC.")
    parser.add_argument("--json", action="store_true", help="Imprime o resultado em JSON.")
    args = parser.parse_args()
    try:
        resultado = resumo()
    except ValueError as erro:
        raise SystemExit(str(erro)) from None

    if args.json:
        print(json.dumps(resultado, ensure_ascii=False, indent=2))
        return
    print(" | ".join(f"{k.capitalize()}: {v}" for k, v in resultado["totais"].items()))
    print(f"{'Dia UTC':<12} {'Eventos':>8} {'Maior mag.':>11} {'Prof. media (km)':>16}")
    for dia in resultado["dias"]:
        print(f"{dia['dia_utc']:<12} {dia['total']:>8} {dia['maior_magnitude']:>11.2f} "
              f"{dia['profundidade_media_km']:>16.2f}")


if __name__ == "__main__":
    main()

