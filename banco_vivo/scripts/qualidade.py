"""Etapa 3 — alertas de coerência entre notas estimadas e dados medidos.

Uso:  python scripts/qualidade.py [--sessao coleta-01]

Gera/atualiza qualidade/alertas.csv. NÃO corrige nada: cada alerta é um convite a revisar as
fontes. Regras (limiares escolhidos por nós, ajustáveis aqui):
  R-MERGULHO   atividade.mergulho >= 6 com tipo.praia <= 3 (destino sem litoral relevante:
               conferir se há rios, lagoas ou grutas que justifiquem — ex.: flutuação em Bonito)
  R-HOSPEDAGEM infra.acomodacao_qualidade >= 7 com infra.hospedagens_osm < 30
  R-SEGURANCA  |percepcao_turista - (10 - taxa_homicidios/10)| >= 4  (a mesma conversão que o
               modelo usa em modelo_fuzzy/banco.py; a taxa é do município inteiro e a percepção é
               do turista, então diferença não é erro, mas merece justificativa) E a percepção pesa
               de fato no modelo: confiança >= 0,5, ou a nota combinada (média das duas ponderada
               pela confiança, como em banco.py) fica a >= 2 da nota da taxa. Uma percepção de
               confiança 0,3 (só ausência de alertas) quase não move a nota combinada e não gera alerta.
               A percepção NÃO é limitada pela taxa: a taxa já entra no modelo; limitar contaria duas vezes.
  R-CUSTO      custo alta < custo baixa, ou economico > moderado > luxo fora de ordem
Alertas já registrados (mesmo id + regra) mantêm o status e a resolução escritos à mão.
"""
import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import HOJE, PASTA_DESTINOS, RAIZ, ler_destino  # noqa: E402

ARQ = RAIZ / "qualidade" / "alertas.csv"
CAMPOS = ["id", "regra", "detalhe", "detectado_em", "sessao", "status", "resolucao"]


def v(d, nome):
    r = d["atributos"].get(nome)
    return None if not r else r.get("valor")


def c(d, nome):
    r = d["atributos"].get(nome)
    return 0.0 if not r or r.get("valor") is None else float(r.get("confianca") or 0.0)


def alertas(d):
    out = []
    mer, praia = v(d, "atividade.mergulho"), v(d, "tipo.praia")
    if mer is not None and praia is not None and mer >= 6 and praia <= 3:
        out.append(("R-MERGULHO", f"mergulho={mer} com tipo.praia={praia}"))
    aq, osm = v(d, "infra.acomodacao_qualidade"), v(d, "infra.hospedagens_osm")
    if aq is not None and osm is not None and aq >= 7 and osm < 30:
        out.append(("R-HOSPEDAGEM", f"acomodacao_qualidade={aq} com hospedagens_osm={osm}"))
    per, tx = v(d, "seguranca.percepcao_turista"), v(d, "seguranca.taxa_homicidios")
    if per is not None and tx is not None:
        esperado = max(0.0, min(10.0, 10 - tx / 10))
        cp, ct = c(d, "seguranca.percepcao_turista"), c(d, "seguranca.taxa_homicidios")
        combinada = (per * cp + esperado * ct) / (cp + ct) if cp + ct > 0 else per   # como em banco.py
        if abs(per - esperado) >= 4 and (cp >= 0.5 or abs(combinada - esperado) >= 2):
            out.append(("R-SEGURANCA", f"percepcao={per} (conf {cp}); taxa={tx} -> nota implícita {esperado:.1f} "
                                       f"(dif. {per - esperado:+.1f}); nota combinada no modelo {combinada:.1f}"))
    for e in ("economico", "moderado", "luxo"):
        b, a = v(d, f"custo.diaria.{e}.baixa"), v(d, f"custo.diaria.{e}.alta")
        if b is not None and a is not None and a < b:
            out.append(("R-CUSTO", f"{e}: alta {a} < baixa {b}"))
    for t in ("baixa", "alta"):
        xs = [v(d, f"custo.diaria.{e}.{t}") for e in ("economico", "moderado", "luxo")]
        if None not in xs and not (xs[0] <= xs[1] <= xs[2]):
            out.append(("R-CUSTO", f"{t}: econ/mod/luxo fora de ordem {xs}"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sessao", default="coleta-01")
    a = ap.parse_args()
    antigos = {}
    if ARQ.exists():
        with open(ARQ, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                antigos[(r["id"], r["regra"], r["detalhe"])] = r
    novos = dict(antigos)
    n = 0
    for p in sorted(PASTA_DESTINOS.glob("*.json")):
        d = ler_destino(p.stem)
        for regra, det in alertas(d):
            k = (d["id"], regra, det)
            if k not in novos:
                novos[k] = dict(id=d["id"], regra=regra, detalhe=det, detectado_em=HOJE, sessao=a.sessao,
                                status="aberto", resolucao="")
                n += 1
    ARQ.parent.mkdir(exist_ok=True)
    with open(ARQ, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        for k in sorted(novos):
            w.writerow(novos[k])
    print(f"{n} alerta(s) novo(s); {len(novos)} no total em {ARQ}")
    for k in sorted(novos):
        if novos[k]["status"] == "aberto":
            print(f"  {k[0]} {k[1]}: {k[2]}")


if __name__ == "__main__":
    main()
