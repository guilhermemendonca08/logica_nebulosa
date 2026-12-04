"""Divide a fila em lotes fixos de coleta (banco_vivo/lotes.csv) e gera o texto da issue de cada lote.

Um lote é a unidade de trabalho de uma pessoa/sessão: ~20 destinos consecutivos da fila (mesma
ordem de fila.csv: prioridade, UF, nome), o que agrupa destinos da mesma região. A numeração é
estável: lotes já criados nunca são renumerados nem alterados; destinos novos entram em lotes novos.

Uso (da pasta banco_vivo/):
  python scripts/montar_lotes.py                      # cria lotes para os pendentes da prioridade <= 3
  python scripts/montar_lotes.py --prioridade-max 4   # idem, até a prioridade 4
  python scripts/montar_lotes.py --prioridade-max 4 --intercalar   # lotes que alternam UFs e regiões
  python scripts/montar_lotes.py --listar             # resumo dos lotes (status de cada um na fila)
  python scripts/montar_lotes.py --corpo 7            # imprime o corpo (markdown) da issue do lote 7
  python scripts/montar_lotes.py --ids 7              # imprime só os ids do lote 7, um por linha

Quem cria as issues é o coordenador (ver CONTRIBUTING.md), por exemplo:
  gh issue create --label lote --title "Lote 07: ES-x … GO-y" --body "$(python scripts/montar_lotes.py --corpo 7)"
"""
import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.stdout.reconfigure(encoding="utf-8")
from comum import RAIZ, ler_fila  # noqa: E402

ARQ_LOTES = RAIZ / "lotes.csv"
CAMPOS = ["lote", "id"]
TAMANHO = 20


def ler_lotes():
    """Lista de (lote, id) na ordem do arquivo."""
    if not ARQ_LOTES.exists():
        return []
    with open(ARQ_LOTES, encoding="utf-8", newline="") as f:
        return [(int(l["lote"]), l["id"]) for l in csv.DictReader(f)]


def ids_do_lote(n):
    ids = [i for lote, i in ler_lotes() if lote == n]
    if not ids:
        sys.exit(f"lote {n} não existe em {ARQ_LOTES.name}")
    return ids


REGIOES = {"N": ["AC", "AM", "AP", "PA", "RO", "RR", "TO"],
           "NE": ["AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"],
           "CO": ["DF", "GO", "MS", "MT"], "SE": ["ES", "MG", "RJ", "SP"], "S": ["PR", "RS", "SC"]}


def intercalar(linhas):
    """Reordena as linhas (já na ordem da fila) alternando UFs e regiões dentro de cada prioridade.

    Cada lote passa a misturar estados e regiões (variedade de tipos de destino e de clima), em vez de
    ~20 destinos do mesmo estado. A prioridade continua mandando: nenhuma linha de prioridade maior
    entra antes de acabar a menor.
    """
    ordem_uf, filas = [], {}
    maior = max(len(v) for v in REGIOES.values())
    for j in range(maior):                       # N, NE, CO, SE, S, N, NE, ...: regiões alternadas
        for ufs in REGIOES.values():
            if j < len(ufs):
                ordem_uf.append(ufs[j])
    saida = []
    for p in sorted({int(l["prioridade"]) for l in linhas}):
        filas = {}
        for l in linhas:
            if int(l["prioridade"]) == p:
                filas.setdefault(l["uf"], []).append(l)
        extras = sorted(set(filas) - set(ordem_uf))
        while any(filas.values()):
            for uf in ordem_uf + extras:
                if filas.get(uf):
                    saida.append(filas[uf].pop(0))
    return saida


def montar(prioridade_max, inicio, tamanho, misturar=False):
    lotes = ler_lotes()
    ja = {i for _, i in lotes}
    proximo = max((n for n, _ in lotes), default=inicio - 1) + 1
    linhas = [l for l in ler_fila()
              if l["status"] in ("pendente", "em_andamento")
              and int(l["prioridade"]) <= prioridade_max and l["id"] not in ja]
    if misturar:
        linhas = intercalar(linhas)
    candidatos = [l["id"] for l in linhas]
    novos = []
    for k in range(0, len(candidatos), tamanho):
        for i in candidatos[k:k + tamanho]:
            novos.append((proximo, i))
        proximo += 1
    if not novos:
        print("nenhum destino novo para lotear")
        return
    with open(ARQ_LOTES, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(CAMPOS)
        w.writerows(lotes + novos)
    criados = sorted({n for n, _ in novos})
    print(f"{len(novos)} destinos em {len(criados)} lote(s) novo(s): {criados[0]}–{criados[-1]}")


def listar():
    fila = {l["id"]: l for l in ler_fila()}
    por_lote = {}
    for n, i in ler_lotes():
        por_lote.setdefault(n, []).append(i)
    for n, ids in por_lote.items():
        st = Counter(fila[i]["status"] if i in fila else "fora_da_fila" for i in ids)
        resumo = ", ".join(f"{s} {c}" for s, c in st.most_common())
        print(f"lote {n:02d}: {ids[0]} … {ids[-1]} ({len(ids)}) — {resumo}")


def corpo(n):
    fila = {l["id"]: l for l in ler_fila()}
    ids = ids_do_lote(n)
    L = [f"Lote de coleta **{n:02d}**: {len(ids)} destinos (`banco_vivo/lotes.csv`).", "",
         "**Para pegar este lote:** atribua a issue a você (*Assignees → assign yourself* ou "
         f"`gh issue edit <nº> --add-assignee @me`) e comente. Quem estiver atribuído primeiro fica com o lote.",
         "Depois siga [CONTRIBUTING.md](../blob/main/CONTRIBUTING.md): ramo "
         f"`lote-{n:02d}`, sessão `lote-{n:02d}`, PR com `Closes #<nº desta issue>`.", "",
         "| id | nome | UF | IBGE | MTur | prioridade |", "|---|---|---|---|---|---|"]
    for i in ids:
        l = fila.get(i, {})
        L.append(f"| `{i}` | {l.get('nome', '?')} | {l.get('uf', '?')} | {l.get('municipio_base_ibge', '')} "
                 f"| {l.get('mtur_categoria', '')} | {l.get('prioridade', '')} |")
    L += ["", "Ids (para colar no comando dos scripts):", "", "```", " ".join(ids), "```"]
    print("\n".join(L))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prioridade-max", type=int, default=3)
    ap.add_argument("--inicio", type=int, default=6, help="número do 1º lote se lotes.csv ainda não existe")
    ap.add_argument("--tamanho", type=int, default=TAMANHO)
    ap.add_argument("--intercalar", action="store_true",
                    help="alterna UFs e regiões dentro de cada prioridade (lotes variados)")
    ap.add_argument("--listar", action="store_true")
    ap.add_argument("--corpo", type=int)
    ap.add_argument("--ids", type=int)
    a = ap.parse_args()
    if a.corpo is not None:
        corpo(a.corpo)
    elif a.ids is not None:
        print("\n".join(ids_do_lote(a.ids)))
    elif a.listar:
        listar()
    else:
        montar(a.prioridade_max, a.inicio, a.tamanho, a.intercalar)


if __name__ == "__main__":
    main()
