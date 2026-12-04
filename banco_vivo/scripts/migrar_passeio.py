"""Migração única da issue #67: tira o passeio das diárias e cria o atributo custo.passeio.

Antes da issue #67, cada custo.diaria.<faixa>.<temporada> observado era hospedagem ÷ 2 + alimentação + 1 passeio
médio. A separação de cada registro (quanto do total era passeio) foi lida das evidências por subagentes e está em
brutos/migracao_passeio.json, um objeto por destino:

  {"id", "registros": {"<atributo>": {"valor_original", "passeio", "trecho"}},
   "custo_passeio": {"classe": "lido"|"gratuito"|"estimado"|"sem_preco", "valor", "de", "evidencia"}, "duvida"}

O script, para cada destino ainda sem custo.passeio:
  1. subtrai o passeio de cada diária observada (só se o valor atual é o valor_original), com a conta na evidência;
  2. numa alta derivada pela R4 (alta = baixa sem temporada de lazer), acompanha a nova baixa;
  3. cria custo.passeio: lido → o valor; gratuito → 0; estimado ou sem preço → null com motivo (a R6 do
     derivar_custos.py completa com a mediana do banco).
Depois, rode derivar_custos.py --todos (o coordenador, com F_BANCO e P_BANCO recalculados).

Uso (da pasta banco_vivo/):  python scripts/migrar_passeio.py [--resumo]
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import HOJE, RAIZ, gravar_destino, ler_destino  # noqa: E402

ARQ = RAIZ / "brutos" / "migracao_passeio.json"
FAIXAS = ["economico", "moderado", "luxo"]
SESSAO = "migrar_passeio"


def migrar(d, m):
    """Aplica a migração m ao destino d (in place). Devolve uma lista de avisos."""
    a, avisos = d["atributos"], []
    for nome, r in m["registros"].items():
        atual = a.get(nome) or {}
        p = r["passeio"]
        if atual.get("valor") != r["valor_original"] or atual.get("metodo") == "derivado":
            avisos.append(f"{nome}: valor atual {atual.get('valor')} ≠ original {r['valor_original']}; não mexido")
            continue
        if p:
            novo = r["valor_original"] - p
            atual["valor"] = round(novo) if float(novo).is_integer() else round(novo, 2)
            atual["evidencia"] = (atual.get("evidencia", "").rstrip() +
                                  f" Sem o passeio (issue #67): {r['valor_original']} − {p} = {atual['valor']}.")
    for fx in FAIXAS:                                         # R4: alta derivada = baixa
        b, al = a.get(f"custo.diaria.{fx}.baixa") or {}, a.get(f"custo.diaria.{fx}.alta") or {}
        if (al.get("metodo") == "derivado" and "R4" in al.get("evidencia", "") and b.get("valor") is not None
                and al.get("valor") != b["valor"]):
            al["evidencia"] = al["evidencia"].rstrip() + f" Sem o passeio (issue #67): alta = baixa ({b['valor']})."
            al["valor"] = b["valor"]
    cp = m["custo_passeio"]
    origem = a.get(cp.get("de") or "") or {}
    if cp["classe"] in ("lido", "gratuito"):
        a["custo.passeio"] = {
            "valor": cp["valor"], "unidade": "R$_pessoa_dia", "metodo": "pesquisa_web",
            "confianca": min(0.5, float(origem.get("confianca", 0.3))), "fontes": origem.get("fontes", []),
            "evidencia": cp["evidencia"].rstrip() + f" (Separado de {cp['de']}, issue #67.)",
            "coletado_em": origem.get("coletado_em", HOJE), "sessao": origem.get("sessao", SESSAO)}
        if not a["custo.passeio"]["fontes"]:
            avisos.append("custo.passeio sem fontes na origem")
    else:
        motivo = ("passeio estimado na coleta, sem preço observado" if cp["classe"] == "estimado"
                  else "sem preço de passeio lido")
        a["custo.passeio"] = {"valor": None, "motivo": f"{motivo} (issue #67): {cp['evidencia'].strip()}",
                              "coletado_em": origem.get("coletado_em", HOJE),
                              "sessao": origem.get("sessao", SESSAO)}
    return avisos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--resumo", action="store_true", help="só mostra o que faria")
    args = ap.parse_args()
    migracoes = {m["id"]: m for m in json.loads(ARQ.read_text(encoding="utf-8"))}
    n = 0
    for arq in sorted((RAIZ / "destinos").glob("*.json")):
        d = ler_destino(arq.stem)
        if "custo.passeio" in d["atributos"]:
            continue                                          # já migrado
        m = migracoes.get(d["id"]) or {
            "registros": {}, "custo_passeio": {"classe": "sem_preco", "de": None,
                                               "evidencia": "sem custo observado no destino."}}
        for x in migrar(d, m):
            print(f"{d['id']}: {x}")
        n += 1
        if not args.resumo:
            d["atualizado_em"] = HOJE
            gravar_destino(d)
    print(f"{n} destino(s) {'a migrar' if args.resumo else 'migrado(s)'}")


if __name__ == "__main__":
    main()
