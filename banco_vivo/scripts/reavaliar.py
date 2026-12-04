"""Etapa 3 — compara a reavaliação às cegas com as notas registradas no banco.

Uso:  python scripts/reavaliar.py [--sessao coleta-01]

Lê qualidade/reavaliacao_bruta/<id>.json (notas reestimadas sem ver as antigas) e o arquivo
destinos/<id>.json (notas antigas), e grava em qualidade/reavaliacao.csv uma linha por atributo:
nota antiga, nota nova e diferença (nova - antiga). Não altera os destinos.
Linhas já existentes (mesmo id, atributo e data) são substituídas; as de outras datas ficam.
Imprime o resumo: diferença absoluta média, % de notas com |dif| <= 1 e <= 2, maior diferença.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import RAIZ, ler_destino  # noqa: E402

PASTA = RAIZ / "qualidade" / "reavaliacao_bruta"
ARQ = RAIZ / "qualidade" / "reavaliacao.csv"
CAMPOS = ["id", "atributo", "nota_antiga", "conf_antiga", "nota_nova", "conf_nova", "diferenca",
          "sessao_antiga", "sessao_reavaliacao", "data_reavaliacao"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sessao", default="coleta-01")
    a = ap.parse_args()
    linhas = {}
    if ARQ.exists():
        with open(ARQ, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                linhas[(r["id"], r["atributo"], r["data_reavaliacao"])] = r
    novas = []
    for p in sorted(PASTA.glob("*.json")):
        re_ = json.loads(p.read_text(encoding="utf-8"))
        d = ler_destino(re_["id"])
        if d is None:
            continue
        for atr, n in re_["notas"].items():
            antiga = d["atributos"].get(atr, {})
            va, vn = antiga.get("valor"), n.get("valor")
            dif = None if va is None or vn is None else round(vn - va, 2)
            r = dict(id=re_["id"], atributo=atr, nota_antiga=va, conf_antiga=antiga.get("confianca"),
                     nota_nova=vn, conf_nova=n.get("confianca"), diferenca=dif,
                     sessao_antiga=antiga.get("sessao"), sessao_reavaliacao=re_.get("sessao", a.sessao),
                     data_reavaliacao=re_.get("data"))
            linhas[(r["id"], atr, str(r["data_reavaliacao"]))] = r
            novas.append(r)
    ARQ.parent.mkdir(exist_ok=True)
    with open(ARQ, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        for k in sorted(linhas):
            w.writerow(linhas[k])
    difs = [abs(r["diferenca"]) for r in novas if r["diferenca"] is not None]
    if difs:
        print(f"{len(difs)} notas comparadas; |dif| média {sum(difs) / len(difs):.2f}; "
              f"|dif|<=1: {100 * sum(x <= 1 for x in difs) / len(difs):.0f}%; "
              f"|dif|<=2: {100 * sum(x <= 2 for x in difs) / len(difs):.0f}%; maior {max(difs)}")
        for r in sorted(novas, key=lambda r: -abs(r["diferenca"] or 0))[:8]:
            print(f"  {r['id']} {r['atributo']}: {r['nota_antiga']} -> {r['nota_nova']}")


if __name__ == "__main__":
    main()
