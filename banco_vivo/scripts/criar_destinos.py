"""Cria o arquivo-esqueleto destinos/<id>.json para destinos da fila que ainda não têm arquivo.

Uso:  python scripts/criar_destinos.py --prioridade 1
      python scripts/criar_destinos.py --ids SP-ubatuba RJ-cabo-frio
      python scripts/criar_destinos.py --prioridade 2 --limite 10

Não sobrescreve arquivos existentes. Coordenadas ficam nulas até rodar scripts/ibge.py.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import HOJE, PASTA_DESTINOS, RAIZ, gravar_destino, gravar_fila, ler_fila  # noqa: E402

REGIOES = {k: v for k, v in json.loads((RAIZ / "scripts" / "regioes.json").read_text(encoding="utf-8")).items()
           if not k.startswith("_")}


def esqueleto(linha):
    cfg = REGIOES.get(linha["id"], {})
    cod = linha["municipio_base_ibge"]
    return {
        "id": linha["id"],
        "nome": linha["nome"],
        "uf": linha["uf"],
        "tipo_destino": cfg.get("tipo_destino", "municipio"),
        "municipio_base_ibge": cfg.get("municipio_base_ibge", cod),
        "municipios_ibge": cfg.get("municipios_ibge", [cod]),
        "coordenadas": None,
        "mtur_categoria": linha["mtur_categoria"] or None,
        "criado_em": HOJE,
        "atualizado_em": HOJE,
        "atributos": {},
        "observacoes": cfg.get("observacao", ""),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prioridade", type=int)
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--limite", type=int)
    ap.add_argument("--sessao", default="")
    a = ap.parse_args()
    fila = ler_fila()
    alvo = [l for l in fila if l["status"] != "descartado"
            and ((a.ids and l["id"] in a.ids) or (a.prioridade and int(l["prioridade"]) == a.prioridade))]
    criados = 0
    for l in alvo:
        if a.limite and criados >= a.limite:
            break
        if (PASTA_DESTINOS / f"{l['id']}.json").exists():
            continue
        gravar_destino(esqueleto(l))
        l["status"] = "em_andamento"
        l["sessao"] = a.sessao or l["sessao"]
        l["atualizado_em"] = HOJE
        criados += 1
    gravar_fila(fila)
    print(f"{criados} esqueleto(s) criado(s) em {PASTA_DESTINOS}")


if __name__ == "__main__":
    main()
