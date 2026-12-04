"""Recalcula as linhas de fila.csv de um lote a partir dos arquivos do lote, e confere a fila.

Por que existe: cada lote muda só as suas linhas de fila.csv, mas lotes vizinhos ocupam linhas
vizinhas, e o git acusa conflito em linhas adjacentes. A saída é não resolver o conflito à mão:
pegue a fila do main e reaplique as linhas do seu lote com este script.

Regras do status, por destino do lote:
  - sem destinos/<id>.json                            -> mantém a linha como está
  - com arquivo, mas a pesquisa web ainda não mesclada -> em_andamento
  - pesquisa web mesclada (brutos/web/<id>.json)       -> completo ou parcial (mesma regra de mesclar_web.py)
  `sessao` vem do bruto da web (se houver) e `atualizado_em` do arquivo do destino.

Uso (da pasta banco_vivo/):
  python scripts/sincronizar_fila.py --lote 7          # reaplica as linhas do lote 7
  python scripts/sincronizar_fila.py --ids ES-x GO-y   # idem, para ids avulsos
  python scripts/sincronizar_fila.py --verificar       # só confere a fila (usado no CI); código 1 se houver erro
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.stdout.reconfigure(encoding="utf-8")
from comum import ARQ_FILA, PASTA_BRUTOS, PASTA_DESTINOS, gravar_fila, ler_destino, ler_fila  # noqa: E402
from mesclar_web import status  # noqa: E402
from montar_lotes import ids_do_lote  # noqa: E402

PASTA_WEB = PASTA_BRUTOS / "web"
STATUS_VALIDOS = {"pendente", "em_andamento", "parcial", "completo", "descartado"}


def web_mesclada(d, bruto):
    return bruto is not None and all(n in d["atributos"] for n in bruto.get("atributos", {}))


def sincronizar(ids):
    fila = ler_fila()
    por_id = {l["id"]: l for l in fila}
    for i in ids:
        if i not in por_id:
            print(f"{i}: não está na fila (ignorado)")
            continue
        d = ler_destino(i)
        if d is None:
            print(f"{i}: sem arquivo de destino; linha mantida ({por_id[i]['status']})")
            continue
        arq_web = PASTA_WEB / f"{i}.json"
        bruto = json.loads(arq_web.read_text(encoding="utf-8")) if arq_web.exists() else None
        l = por_id[i]
        antes = l["status"]
        l["status"] = status(d) if web_mesclada(d, bruto) else "em_andamento"
        if bruto and bruto.get("sessao"):
            l["sessao"] = bruto["sessao"]
        l["atualizado_em"] = d.get("atualizado_em", l["atualizado_em"])
        print(f"{i}: {antes} -> {l['status']} ({l['sessao']})")
    gravar_fila(fila)


def verificar():
    erros = []
    texto = ARQ_FILA.read_text(encoding="utf-8")
    if any(m in texto for m in ("<<<<<<<", ">>>>>>>", "\n=======\n")):
        erros.append("fila.csv tem marcadores de conflito do git")
    fila = ler_fila()
    ids = Counter(l["id"] for l in fila)
    erros += [f"id repetido na fila: {i} ({c}x)" for i, c in ids.items() if c > 1]
    por_id = {l["id"]: l for l in fila}
    for l in fila:
        if l["status"] not in STATUS_VALIDOS:
            erros.append(f"{l['id']}: status inválido '{l['status']}'")
        arq = PASTA_DESTINOS / f"{l['id']}.json"
        if l["status"] in ("parcial", "completo") and not arq.exists():
            erros.append(f"{l['id']}: status {l['status']} sem destinos/{l['id']}.json")
    for arq in sorted(PASTA_DESTINOS.glob("*.json")):
        if arq.stem not in por_id:
            erros.append(f"destinos/{arq.name} não tem linha na fila")
        elif por_id[arq.stem]["status"] in ("pendente", "descartado"):
            erros.append(f"{arq.stem}: tem arquivo, mas a fila diz '{por_id[arq.stem]['status']}' "
                         f"(rode sincronizar_fila.py para o seu lote)")
    for e in erros:
        print(f"[ERRO] {e}")
    print(f"fila.csv: {len(fila)} linhas, {len(erros)} erro(s)")
    return 1 if erros else 0


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--lote", type=int)
    g.add_argument("--ids", nargs="+")
    g.add_argument("--verificar", action="store_true")
    a = ap.parse_args()
    if a.verificar:
        sys.exit(verificar())
    sincronizar(ids_do_lote(a.lote) if a.lote is not None else a.ids)


if __name__ == "__main__":
    main()
