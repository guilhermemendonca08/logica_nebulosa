"""Mescla os resultados da pesquisa web (brutos/web/<id>.json) nos arquivos de destino.

Formato de brutos/web/<id>.json (escrito pela pesquisa da Etapa 2, um por destino):
  {"id": "<id>", "sessao": "coleta-01",
   "atributos": {"<nome do atributo>": <registro no formato do ESQUEMA>, ...},
   "notas": "texto livre: fontes que bloquearam, dúvidas, etc."}

Uso:
  python scripts/mesclar_web.py --verificar RJ-paraty   # só valida o arquivo bruto (não grava nada)
  python scripts/mesclar_web.py                        # mescla todos e atualiza o status na fila
  python scripts/mesclar_web.py --ids RJ-paraty

Só atributos de pesquisa (estimado_llm / pesquisa_web) são mesclados; atributos medidos por
script (oficial / medido_api) nunca são sobrescritos por aqui.
Status na fila: 'completo' se todos os atributos do catálogo têm valor não nulo; senão 'parcial'.
Depois de mesclar, os custos que faltam são derivados (derivar_custos.py, issue #22) antes do status:
um custo derivado conta como valor.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import HOJE, PASTA_BRUTOS, gravar_destino, gravar_fila, ler_destino, ler_fila  # noqa: E402
from validar import CATALOGO, sem_passeio, validar_registro  # noqa: E402
from derivar_custos import F_BANCO_FIXO, N_BANCO_FIXO, derivar  # noqa: E402

PASTA_DESTINOS = Path(__file__).resolve().parent.parent / "destinos"

PASTA_WEB = PASTA_BRUTOS / "web"
PESQUISA = {"estimado_llm", "pesquisa_web"}
MEDIDOS = {"seguranca.taxa_homicidios", "populacao", "infra.hospedagens_osm", "infra.restaurantes_osm",
           "transporte.aeroporto_km", "clima.chuva_mm_mensal", "clima.temp_media_mensal"}
ESPERADOS = sorted(CATALOGO - MEDIDOS)


def verificar(bruto, id_esperado=None):
    erros, avisos = [], []
    if id_esperado and bruto.get("id") != id_esperado:
        erros.append(f"campo id {bruto.get('id')!r} difere do nome do arquivo ({id_esperado})")
    for nome, r in bruto.get("atributos", {}).items():
        if nome in MEDIDOS:
            erros.append(f"'{nome}' é medido por script; não deve vir da pesquisa web")
            continue
        validar_registro(nome, r, erros, avisos)
        if isinstance(r, dict) and r.get("valor") is not None and r.get("metodo") not in PESQUISA:
            erros.append(f"'{nome}': metodo {r.get('metodo')!r} (esperado estimado_llm ou pesquisa_web)")
    erro = sem_passeio(bruto.get("atributos", {}))
    if erro:
        erros.append(erro)
    faltam = [n for n in ESPERADOS if n not in bruto.get("atributos", {})]
    if faltam:
        avisos.append(f"atributos não tratados (nem valor nem null): {', '.join(faltam)}")
    return erros, avisos


def status(d):
    return "completo" if all(d["atributos"].get(n, {}).get("valor") is not None for n in CATALOGO) else "parcial"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--verificar", nargs="*")
    a = ap.parse_args()
    if a.verificar is not None:
        ids = a.verificar or [p.stem for p in sorted(PASTA_WEB.glob("*.json"))]
        total = 0
        for i in ids:
            bruto = json.loads((PASTA_WEB / f"{i}.json").read_text(encoding="utf-8"))
            erros, avisos = verificar(bruto, i)
            total += len(erros)
            print(f"--- {i}: {len(erros)} erro(s), {len(avisos)} aviso(s)")
            for e in erros:
                print(f"  [ERRO] {e}")
            for x in avisos:
                print(f"  [aviso] {x}")
        sys.exit(1 if total else 0)

    ids = a.ids or [p.stem for p in sorted(PASTA_WEB.glob("*.json"))]
    F_BANCO, n_banco = F_BANCO_FIXO, N_BANCO_FIXO      # fixo: um lote não reescreve outros lotes
    fila = ler_fila()
    por_id = {l["id"]: l for l in fila}
    for i in ids:
        bruto = json.loads((PASTA_WEB / f"{i}.json").read_text(encoding="utf-8"))
        erros, _ = verificar(bruto, i)
        if erros:
            print(f"{i}: NÃO mesclado, {len(erros)} erro(s); rode --verificar {i}")
            continue
        d = ler_destino(i)
        if d is None:
            print(f"{i}: sem arquivo de destino; rode criar_destinos.py antes")
            continue
        n = 0
        for nome, r in bruto["atributos"].items():
            atual = d["atributos"].get(nome)
            if atual and atual.get("metodo") in ("oficial", "medido_api"):
                continue
            d["atributos"][nome] = r
            n += 1
        derivados = derivar(d, F_BANCO, n_banco)      # custos que faltam (issue #22; ver derivar_custos.py)
        gravar_destino(d)
        if i in por_id:
            por_id[i]["status"] = status(d)
            por_id[i]["sessao"] = bruto.get("sessao", por_id[i]["sessao"])
            por_id[i]["atualizado_em"] = HOJE
        print(f"{i}: {n} atributo(s) mesclado(s), {len(derivados)} custo(s) derivado(s); status {status(d)}")
    gravar_fila(fila)


if __name__ == "__main__":
    main()
