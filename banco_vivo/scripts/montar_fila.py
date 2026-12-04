"""Monta (ou atualiza) banco_vivo/fila.csv.

Prioridades:
  1   os 20 destinos do protótipo anterior (comparação banco manual x banco vivo)
  2-6 municípios do Mapa do Turismo, pela categorização 2019 (última com letras): A=2, B=3, C=4, D=5, E=6
  7   municípios que estão no Mapa do Turismo 2026 mas não tinham categoria em 2019 (mtur_categoria vazia)

Fontes (cache em brutos/mtur/):
  categorizacao_2019.csv  <- dados.turismo.gov.br, dataset "categorizacao", recurso 2019 (xls convertido)
  categorizacao_2026.csv  <- sistema.mapa.turismo.gov.br, relatório de categorização simplificado (xlsx convertido)

Reexecutável: preserva status, sessao e atualizado_em das linhas que já existem e acrescenta
as novas. Municípios cobertos por um destino-região (scripts/regioes.json, chave 'engloba')
ficam com status 'descartado' e a relação anotada em 'observacao'.
"""
import csv
import json
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import ARQ_FILA, PASTA_BRUTOS, RAIZ, gravar_fila, ler_fila  # noqa: E402

PROTOTIPO = [  # (id, nome, uf, código IBGE do município base)
    ("SC-florianopolis", "Florianópolis", "SC", "4205407"),
    ("CE-jericoacoara", "Jericoacoara", "CE", "2307254"),
    ("PE-fernando-de-noronha", "Fernando de Noronha", "PE", "2605459"),
    ("PE-porto-de-galinhas", "Porto de Galinhas", "PE", "2607208"),
    ("RJ-arraial-do-cabo", "Arraial do Cabo", "RJ", "3300258"),
    ("RJ-paraty", "Paraty", "RJ", "3303807"),
    ("RJ-rio-de-janeiro", "Rio de Janeiro", "RJ", "3304557"),
    ("RS-gramado", "Gramado", "RS", "4309100"),
    ("SP-campos-do-jordao", "Campos do Jordão", "SP", "3509700"),
    ("MS-bonito", "Bonito", "MS", "5002209"),
    ("BA-chapada-diamantina", "Chapada Diamantina", "BA", "2919306"),
    ("GO-chapada-dos-veadeiros", "Chapada dos Veadeiros", "GO", "5200605"),
    ("MA-lencois-maranhenses", "Lençóis Maranhenses", "MA", "2101707"),
    ("PR-foz-do-iguacu", "Foz do Iguaçu", "PR", "4108304"),
    ("MG-ouro-preto", "Ouro Preto", "MG", "3146107"),
    ("BA-salvador", "Salvador", "BA", "2927408"),
    ("RJ-ilha-grande", "Ilha Grande", "RJ", "3300100"),
    ("SC-balneario-camboriu", "Balneário Camboriú", "SC", "4202008"),
    ("AL-maragogi", "Maragogi", "AL", "2704500"),
    ("MG-monte-verde", "Monte Verde", "MG", "3110509"),
]
PRIORIDADE_LETRA = {"A": 2, "B": 3, "C": 4, "D": 5, "E": 6}


def slug(texto):
    s = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return "-".join("".join(ch if ch.isalnum() else " " for ch in s).split())


def ler_csv(nome):
    with open(PASTA_BRUTOS / "mtur" / nome, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main():
    cat19 = {r["COD_IBGE"]: r for r in ler_csv("categorizacao_2019.csv")}
    cat26 = {r["Código IBGE"]: r for r in ler_csv("categorizacao_2026.csv")}
    regioes = json.loads((RAIZ / "scripts" / "regioes.json").read_text(encoding="utf-8"))
    englobado_por = {}
    for id_, cfg in regioes.items():
        if id_.startswith("_"):
            continue
        for cod in cfg.get("engloba", []):
            englobado_por[cod] = id_

    def obs_mtur(cod):
        partes = []
        if cod in cat26:
            partes.append(f"MTur 2026: {cat26[cod]['Categoria']}")
        else:
            partes.append("fora do Mapa do Turismo 2026")
        return "; ".join(partes)

    novas = {}
    for id_, nome, uf, cod in PROTOTIPO:
        letra = cat19.get(cod, {}).get("CLUSTER") or ""
        obs = "protótipo anterior; " + obs_mtur(cod)
        if id_ in regioes:
            obs += "; destino-região/distrito (ver scripts/regioes.json)"
        novas[id_] = dict(id=id_, nome=nome, uf=uf, municipio_base_ibge=cod, mtur_categoria=letra,
                          prioridade=1, status="pendente", observacao=obs)
    ids_prototipo = {p[0] for p in PROTOTIPO}
    bases_prototipo = {p[3]: p[0] for p in PROTOTIPO if p[0] not in regioes or
                       regioes[p[0]]["tipo_destino"] == "municipio"}

    todos = {}
    for cod, r in cat19.items():
        todos[cod] = (r["MUNICIPIO"], r["UF"], r["CLUSTER"])
    for cod, r in cat26.items():
        if cod not in todos:
            todos[cod] = (r["Município"], r["UF"], "")
    for cod, (nome, uf, letra) in todos.items():
        id_ = f"{uf}-{slug(nome)}"
        if id_ in ids_prototipo or cod in bases_prototipo:
            continue
        prio = PRIORIDADE_LETRA.get(letra, 7)
        obs = obs_mtur(cod)
        status = "pendente"
        if cod in englobado_por:
            status = "descartado"
            obs = f"englobado por {englobado_por[cod]}; " + obs
        elif cod == "3300100":
            obs = "sobrepõe RJ-ilha-grande (mesmo município base); mantido como destino do continente e da baía; " + obs
        if id_ in novas:  # homônimos na mesma UF (não deve ocorrer)
            id_ = f"{id_}-{cod}"
        novas[id_] = dict(id=id_, nome=nome, uf=uf, municipio_base_ibge=cod, mtur_categoria=letra,
                          prioridade=prio, status=status, observacao=obs)

    antigas = {l["id"]: l for l in ler_fila()} if ARQ_FILA.exists() else {}
    for id_, l in novas.items():
        if id_ in antigas:  # preserva o andamento da coleta
            desfeito = (antigas[id_].get("status") == "descartado" and l["status"] != "descartado"
                        and antigas[id_].get("observacao", "").startswith("englobado por"))
            for c in ("status", "sessao", "atualizado_em"):
                if desfeito:  # deixou de ser englobado por um destino-região: volta à fila
                    break
                if antigas[id_].get(c) and not (c == "status" and antigas[id_][c] == "pendente"):
                    l[c] = antigas[id_][c]
            if (not desfeito and antigas[id_].get("observacao")
                    and antigas[id_]["observacao"] != l["observacao"]):
                extra = antigas[id_]["observacao"].replace(l["observacao"], "").strip("; ")
                if extra and extra not in l["observacao"]:
                    l["observacao"] += "; " + extra
    for id_, l in antigas.items():  # nunca apaga linhas da fila
        novas.setdefault(id_, l)
    gravar_fila(list(novas.values()))
    cont = {}
    for l in novas.values():
        cont[(l["prioridade"], l["status"])] = cont.get((l["prioridade"], l["status"]), 0) + 1
    print(f"fila.csv: {len(novas)} linhas")
    for k in sorted(cont, key=lambda k: (int(k[0]), k[1])):
        print(f"  prioridade {k[0]} / {k[1]}: {cont[k]}")


if __name__ == "__main__":
    main()
