"""Cotação de referência do dólar para converter preços observados em US$ (decisão do coordenador, 2026-11-27).

Por que existe: em destinos do Norte e da Amazônia, várias tarifas só aparecem em US$. Converter cada uma
com a cotação do dia em que foi lida tornaria os destinos incomparáveis; o banco usa UMA cotação fixa,
oficial e reprodutível para todos: o dólar PTAX de venda do Banco Central numa data de referência.

Uso (da pasta banco_vivo/):
  python scripts/cambio.py                       # imprime a cotação de referência (do cache em brutos/cambio/)
  python scripts/cambio.py --data 2026-11-27     # busca/mostra a PTAX de outra data (para o coordenador)
  python scripts/cambio.py --converter 33        # US$ 33 em R$, com a cotação de referência

Regras de uso na pesquisa web (briefing e ESQUEMA):
  - converter só preço LIDO numa página (nunca de resumo de busca);
  - a evidência traz o valor original e a conta: "US$ 33 × 5,5430 (PTAX venda BCB, 2026-11-27) = R$ 183";
  - confiança 0,3; um "a partir de US$" de agregador vale só para o padrão econômico.
Mudar a data de referência é decisão do coordenador (PR de infra), como o F_BANCO de derivar_custos.py.
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import http_get  # noqa: E402

DATA_REFERENCIA = "2026-11-27"
PTAX_REFERENCIA = 5.5430          # conferido na API em 2026-11-27 (cotacaoVenda); ver brutos/cambio/
API = ("https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/"
       "CotacaoDolarDia(dataCotacao=@dataCotacao)?@dataCotacao='{}'&$format=json")


def ptax_venda(data_iso):
    d = date.fromisoformat(data_iso)
    bruto = http_get(API.format(d.strftime("%m-%d-%Y")), f"cambio/ptax_{data_iso}.json")
    valores = json.loads(bruto)["value"]
    if not valores:
        sys.exit(f"sem PTAX em {data_iso} (fim de semana ou feriado?)")
    return valores[-1]["cotacaoVenda"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=DATA_REFERENCIA)
    ap.add_argument("--converter", type=float, help="valor em US$ a converter")
    a = ap.parse_args()
    taxa = ptax_venda(a.data)
    if a.data == DATA_REFERENCIA and abs(taxa - PTAX_REFERENCIA) > 1e-4:
        sys.exit(f"PTAX de {a.data} na API ({taxa}) difere da constante ({PTAX_REFERENCIA}); confira")
    print(f"PTAX venda {a.data}: R$ {taxa:.4f} por US$ (Banco Central)")
    if a.converter is not None:
        print(f"US$ {a.converter:g} × {taxa:.4f} = R$ {a.converter * taxa:.0f}")


if __name__ == "__main__":
    main()
