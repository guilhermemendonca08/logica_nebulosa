"""Deriva os custos que faltam a partir dos custos observados, com a mesma regra para todos os destinos.

Por que existe (issue #22): a pesquisa web raramente acha tarifa de alta temporada para as três faixas, e
muitas cidades não têm hotel de luxo distinto do moderado. Sem estes valores, o modelo imputava a mediana
do banco inteiro (um preço de luxo "médio nacional" para uma cidade sem luxo) ou excluía o destino dos
rankings (mais de 2 atributos imputados). A regra abaixo usa só o que foi observado em cada destino e um
único parâmetro do banco, igual para todos.

Regras, nesta ordem (só preenchem valores nulos ou já derivados; um valor observado nunca é tocado):

  R1. Luxo inexistente: se custo.diaria.luxo.baixa é null e o motivo diz que não há luxo distinto do
      moderado, luxo.baixa = moderado.baixa e luxo.alta = moderado.alta (observada ou derivada): o melhor
      padrão disponível no destino é o moderado. Se o motivo diz só que faltou preço (há luxo, sem
      tarifa), continua null.
  R2. Fator de alta f do destino:
        - sem temporada de lazer (temporada.meses_alta null ou []): f = 1 (sem sobrepreço sazonal);
        - com temporada e pares observados (baixa e alta da mesma faixa, nenhum derivado): f = mediana
          de alta/baixa nesses pares;
        - com temporada e sem par observado: f = F_BANCO, a mediana dos f próprios do banco, FIXADA
          em F_BANCO_FIXO (assim um lote não reescreve destinos de outros lotes).
      f é limitado a [1, 3].
  R3. Alta ausente: custo.diaria.<faixa>.alta = <faixa>.baixa × f.
  R5. Sem temporada de lazer (temporada.meses_alta null): temporada.meses_alta = [] (nenhum mês de alta).
      É a mesma premissa de R2/R4 (f = 1, alta = baixa) escrita no próprio atributo, para que o modelo não
      conte a temporada como imputada (o que excluía dos rankings cidades de negócios com mais 2 faltas).
      O motivo original fica na evidência; as fontes são as gerais do destino (tipo.cidade, beleza).
  R4. Sem temporada de lazer, uma alta observada (o "preço alto da faixa" ou o pico de feira dos lotes
      06/10) é trocada por alta = baixa (f = 1): o modelo trataria esses preços como sazonais nos meses de
      temporada imputados. O valor anterior fica na evidência.
  R6. Passeio sem preço observado (issue #67): custo.passeio null → P_BANCO, a mediana dos passeios observados
      no banco (os gratuitos contam como 0), FIXADA em P_BANCO_FIXO pelo mesmo motivo do F_BANCO. Só vale
      para destinos no formato novo (com o atributo custo.passeio); num arquivo sem ele, a diária ainda inclui
      o passeio.

Os valores derivados têm metodo "derivado", confianca 0.3, as fontes dos registros de origem e a conta
na evidência. Rodar de novo recalcula só os derivados.

Uso (da pasta banco_vivo/):
  python scripts/derivar_custos.py --ids <ids>     # só estes (num lote: só os ids do lote)
  python scripts/derivar_custos.py --todos         # todos (coordenador, em PR de infra)
  python scripts/derivar_custos.py --todos --recalcular-fator --resumo   # mostra as medianas atuais do banco
"""
import argparse
import json
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import HOJE, RAIZ, gravar_destino, ler_destino  # noqa: E402

FAIXAS = ["economico", "moderado", "luxo"]
CONF = 0.3
F_MIN, F_MAX = 1.0, 3.0
SESSAO = "derivar_custos"
# motivo de luxo null que indica ausência de luxo distinto (e não só falta de preço)
SEM_LUXO = re.compile(r"n[ãa]o h[áa] (hotel|hospedagem)|nenhum hotel|nenhuma hospedagem|sem hotel de luxo"
                      r"|sem hospedagem de luxo|distint|n[ãa]o se distingu|igual ao moderado"
                      r"|j[áa] (comp[õo]e|entra n|é) ?(a faixa|o) moderad", re.I)


def k(faixa, t):
    return f"custo.diaria.{faixa}.{t}"


def observado(r):
    return isinstance(r, dict) and r.get("valor") is not None and r.get("metodo") != "derivado"


def tem_temporada(a):
    r = a.get("temporada.meses_alta") or {}
    return bool(r.get("valor"))


def fator_proprio(a):
    """Mediana de alta/baixa nos pares observados, ou None."""
    razoes = []
    for fx in FAIXAS:
        b, al = a.get(k(fx, "baixa")), a.get(k(fx, "alta"))
        if observado(b) and observado(al) and b["valor"] > 0:
            razoes.append(al["valor"] / b["valor"])
    return statistics.median(razoes) if razoes else None


# F_BANCO fixado: recalculá-lo a cada execução faria um lote novo reescrever destinos de outros lotes
# (a mediana muda com cada destino). Só o coordenador o atualiza, num PR de infra, com
# `python scripts/derivar_custos.py --recalcular-fator --todos` (ver ESQUEMA, "Custos derivados").
F_BANCO_FIXO, N_BANCO_FIXO, DATA_FATOR = 1.3581294396211523, 238, "2026-11-28"
# P_BANCO (R6): mediana dos custo.passeio observados (R$/pessoa/dia), fixada da mesma forma.
P_BANCO_FIXO, N_PASSEIO_FIXO, DATA_PASSEIO = 60, 248, "2026-11-28"


def fator_banco(pasta):
    """Mediana do fator próprio nos destinos com temporada (para o coordenador recalcular F_BANCO_FIXO)."""
    fs = []
    for p in sorted(pasta.glob("*.json")):
        a = json.loads(p.read_text(encoding="utf-8"))["atributos"]
        if tem_temporada(a):
            f = fator_proprio(a)
            if f is not None:
                fs.append(min(F_MAX, max(F_MIN, f)))
    return (statistics.median(fs), len(fs)) if fs else (1.0, 0)


def passeio_banco(pasta):
    """Mediana dos passeios observados (gratuitos = 0), para o coordenador recalcular P_BANCO_FIXO."""
    ps = []
    for p in sorted(pasta.glob("*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))["atributos"].get("custo.passeio")
        if observado(r):
            ps.append(r["valor"])
    return (statistics.median(ps), len(ps)) if ps else (0, 0)


def _fontes(*regs):
    vistas, out = set(), []
    for r in regs:
        for f in (r or {}).get("fontes", []):
            if f.get("url") not in vistas:
                vistas.add(f.get("url"))
                out.append(f)
    return out


def _derivado(valor, unidade, fontes, evidencia):
    return {"valor": round(valor), "unidade": unidade, "metodo": "derivado", "confianca": CONF,
            "fontes": fontes, "evidencia": evidencia, "coletado_em": HOJE, "sessao": SESSAO}


def derivar(d, F_BANCO, n_banco, P_BANCO=None, n_passeio=None):
    """Aplica R1–R6 ao destino d (in place). Devolve a lista de atributos alterados."""
    if P_BANCO is None:
        P_BANCO, n_passeio = P_BANCO_FIXO, N_PASSEIO_FIXO
    a = d["atributos"]
    mudou = []

    def precisa(nome):           # null, ausente ou derivado antes: pode (re)derivar
        r = a.get(nome)
        return r is None or r.get("valor") is None or r.get("metodo") == "derivado"

    # R1 — luxo inexistente: luxo.baixa = moderado.baixa (a alta do luxo sai depois, pela R3)
    lx, md = a.get(k("luxo", "baixa")), a.get(k("moderado", "baixa"))
    motivo = (lx or {}).get("motivo", "")
    derivado_antes = (lx or {}).get("metodo") == "derivado" and "R1" in (lx or {}).get("evidencia", "")
    if precisa(k("luxo", "baixa")) and (SEM_LUXO.search(motivo) or derivado_antes) and observado(md):
        novo = _derivado(md["valor"], md.get("unidade", "R$_pessoa_dia"), _fontes(md),
                         f"Derivado (R1, issue #22): sem luxo distinto do moderado no destino, "
                         f"luxo = moderado ({md['valor']}).")
        if a.get(k("luxo", "baixa")) != novo:
            a[k("luxo", "baixa")] = novo
            mudou.append(k("luxo", "baixa"))

    # R5 — sem temporada de lazer: temporada.meses_alta = [] (nenhum mês de alta; coerente com R4, alta = baixa)
    tp = a.get("temporada.meses_alta")
    if tp is None or tp.get("valor") is None or (tp.get("metodo") == "derivado" and tp.get("valor") == []):
        motivo = (tp or {}).get("motivo") or ""
        if tp and tp.get("metodo") == "derivado":
            motivo = tp.get("evidencia", "").split("Motivo original: ", 1)[-1]
        fontes = _fontes(*(a.get(n) for n in ("tipo.cidade", "beleza", "temporada.meses_alta")))[:3]
        if fontes:
            novo = {"valor": [], "unidade": "meses", "metodo": "derivado", "confianca": CONF, "fontes": fontes,
                    "evidencia": "Derivado (R5, issue #22): sem temporada de lazer definida nas fontes, lista vazia "
                                 "(nenhum mês de alta; com R4, alta = baixa). Motivo original: " + motivo[:200],
                    "coletado_em": HOJE, "sessao": SESSAO}
            if tp != novo:
                a["temporada.meses_alta"] = novo
                mudou.append("temporada.meses_alta")

    # R6 — passeio sem preço observado: passeio = P_BANCO (só no formato novo, com o atributo presente)
    ps = a.get("custo.passeio")
    if ps is not None and (ps.get("valor") is None or ps.get("metodo") == "derivado"):
        motivo = ps.get("motivo") or ps.get("evidencia", "").split("Motivo original: ", 1)[-1]
        fontes = _fontes(*(a.get(n) for n in ("custo.diaria.moderado.baixa", "tipo.cidade", "beleza")))[:3]
        if fontes:
            novo = _derivado(P_BANCO, "R$_pessoa_dia", fontes,
                             f"Derivado (R6, issue #67): sem preço de passeio observado no destino, passeio = mediana "
                             f"dos passeios observados no banco (R$ {P_BANCO}, {n_passeio} destinos, fixada em "
                             f"{DATA_PASSEIO}). Motivo original: " + motivo[:200])
            if ps != novo:
                a["custo.passeio"] = novo
                mudou.append("custo.passeio")

    # R2 — fator de alta
    if not tem_temporada(a):
        f, origem = 1.0, "sem temporada de lazer: sem sobrepreço sazonal"
    else:
        fp = fator_proprio(a)
        if fp is not None:
            f, origem = min(F_MAX, max(F_MIN, fp)), "razão alta/baixa observada no próprio destino"
        else:
            f, origem = F_BANCO, f"mediana do fator observado em {n_banco} destinos com temporada"

    # R3 / R4 — alta
    for fx in FAIXAS:
        nb, na = k(fx, "baixa"), k(fx, "alta")
        b, al = a.get(nb), a.get(na)
        if b is None or b.get("valor") is None:
            continue
        r4 = (not tem_temporada(a)) and observado(al) and al["valor"] != b["valor"]
        if not (precisa(na) or r4):
            continue
        ev = f"Derivado (R3, issue #22): baixa {b['valor']} × fator {f:.2f} ({origem})."
        if r4:
            ev = (f"Derivado (R4, issue #22): sem temporada de lazer, alta = baixa ({b['valor']}). "
                  f"Valor anterior {al['valor']} ({al.get('metodo')}, sessão {al.get('sessao')}).")
        elif (al or {}).get("metodo") == "derivado" and "R4" in al.get("evidencia", ""):
            continue                                   # R4 já aplicado: mantém o registro do valor anterior
        valor, fontes = b["valor"] * f, _fontes(b, al if r4 else None)
        md_alta = a.get(k("moderado", "alta")) or {}
        if (fx == "luxo" and not r4 and "R1" in b.get("evidencia", "") and b.get("metodo") == "derivado"
                and md_alta.get("valor") is not None):
            # luxo inexistente: a alta do luxo acompanha a alta do moderado (mantém luxo >= moderado)
            valor, fontes = md_alta["valor"], _fontes(md_alta)
            ev = f"Derivado (R1, issue #22): sem luxo distinto do moderado no destino, luxo = moderado ({md_alta['valor']})."
        novo = _derivado(valor, b.get("unidade", "R$_pessoa_dia"), fontes, ev)
        if a.get(na) != novo:
            a[na] = novo
            mudou.append(na)
    return mudou


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--todos", action="store_true", help="todos os destinos (só o coordenador, em PR de infra)")
    ap.add_argument("--resumo", action="store_true")
    ap.add_argument("--recalcular-fator", action="store_true",
                    help="usa a mediana atual do banco em vez de F_BANCO_FIXO (atualize a constante depois)")
    a = ap.parse_args()
    if not a.ids and not a.todos:
        sys.exit("passe --ids <ids do seu lote> (ou --todos, só o coordenador)")
    pasta = RAIZ / "destinos"
    if a.recalcular_fator:
        F_BANCO, n = fator_banco(pasta)
        P_BANCO, n_p = passeio_banco(pasta)
        print(f"F_BANCO recalculado = {F_BANCO:.3f} (mediana de {n} destinos); atualize F_BANCO_FIXO e N_BANCO_FIXO")
        print(f"P_BANCO recalculado = {P_BANCO} (mediana de {n_p} destinos); atualize P_BANCO_FIXO e N_PASSEIO_FIXO")
    else:
        F_BANCO, n = F_BANCO_FIXO, N_BANCO_FIXO
        P_BANCO, n_p = P_BANCO_FIXO, N_PASSEIO_FIXO
        print(f"F_BANCO = {F_BANCO:.3f} (fixado em {DATA_FATOR}, mediana de {n} destinos); "
              f"P_BANCO = R$ {P_BANCO} (fixado em {DATA_PASSEIO}, mediana de {n_p} destinos)")
    ids = a.ids or [p.stem for p in sorted(pasta.glob("*.json"))]
    total, destinos = 0, 0
    for i in ids:
        d = ler_destino(i)
        if d is None:
            continue
        mudou = derivar(d, F_BANCO, n, P_BANCO, n_p)
        if mudou:
            total += len(mudou)
            destinos += 1
            if not a.resumo:
                d["atualizado_em"] = HOJE
                gravar_destino(d)
    print(f"{total} valor(es) {'a derivar' if a.resumo else 'derivado(s)'} em {destinos} destino(s)")


if __name__ == "__main__":
    main()
