"""Valida cada banco_vivo/destinos/*.json contra o ESQUEMA.md.

Uso:  python scripts/validar.py            (todos os destinos)
      python scripts/validar.py SC-florianopolis BA-salvador

Termina com código 1 se houver qualquer ERRO. AVISOS não reprovam.
"""
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "destinos"

TIPOS = ["praia", "serra", "natureza", "cidade"]
ATIVIDADES = ["trilha", "mergulho", "barco", "radical", "noturna"]
PASSEIOS = ["sozinho", "casal", "familia", "amigos"]
NOTAS = ([f"tipo.{t}" for t in TIPOS] + ["beleza", "seguranca.percepcao_turista",
         "infra.acomodacao_qualidade", "transporte.acesso"]
         + [f"atividade.{a}" for a in ATIVIDADES] + [f"passeio.{p}" for p in PASSEIOS])
CUSTOS = [f"custo.diaria.{e}.{t}" for e in ("economico", "moderado", "luxo") for t in ("baixa", "alta")]
PASSEIO = "custo.passeio"     # desde a issue #67, fora da diária
CATALOGO = set(NOTAS + CUSTOS + [PASSEIO,
    "seguranca.taxa_homicidios", "populacao", "infra.hospedagens_osm", "infra.restaurantes_osm",
    "transporte.aeroporto_km", "clima.chuva_mm_mensal", "clima.temp_media_mensal",
    "temporada.meses_alta"])
MENSAIS = {"clima.chuva_mm_mensal", "clima.temp_media_mensal"}
CONTAGENS = {"infra.hospedagens_osm", "infra.restaurantes_osm", "populacao"}
METODOS = {"oficial", "medido_api", "pesquisa_web", "estimado_llm", "derivado"}  # derivado: derivar_custos.py
CAMPOS_DESTINO = ["id", "nome", "uf", "tipo_destino", "municipio_base_ibge", "municipios_ibge",
                  "coordenadas", "mtur_categoria", "criado_em", "atualizado_em", "atributos"]
CAMPOS_REGISTRO = ["valor", "unidade", "metodo", "confianca", "fontes", "evidencia",
                   "coletado_em", "sessao"]
UFS = set("AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split())
SEM_LITORAL = set("AC AM RO RR TO MT MS GO DF MG".split())
TETO_PRAIA_FLUVIAL = 4        # issue #80: tipo.praia mede praia de mar
TETO_SERRA_QUENTE, LIMITE_SERRA_C = 4, 20.0   # issue #86: serra pede mês mais frio abaixo de 20 °C
DATA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ID = re.compile(r"^[A-Z]{2}-[a-z0-9]+(-[a-z0-9]+)*$")


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def validar_registro(nome, r, erros, avisos):
    p = f"atributo '{nome}'"
    if not isinstance(r, dict):
        erros.append(f"{p}: registro não é objeto")
        return
    if not (nome in CATALOGO or nome.startswith("extra.")):
        erros.append(f"{p}: nome fora do catálogo (use prefixo 'extra.')")
    if "valor" not in r:
        erros.append(f"{p}: falta 'valor'")
        return
    if not r.get("coletado_em") or not DATA.match(str(r.get("coletado_em"))):
        erros.append(f"{p}: 'coletado_em' ausente ou fora do formato AAAA-MM-DD")
    if r["valor"] is None:
        if not str(r.get("motivo", "")).strip():
            erros.append(f"{p}: valor nulo sem 'motivo'")
        return
    for c in CAMPOS_REGISTRO:
        if c not in r:
            erros.append(f"{p}: falta o campo obrigatório '{c}'")
    if r.get("metodo") not in METODOS:
        erros.append(f"{p}: metodo inválido {r.get('metodo')!r}")
    c = r.get("confianca")
    if not num(c) or not (0.3 <= c <= 1.0):
        erros.append(f"{p}: confianca {c!r} fora de [0,3; 1]")
    fontes = r.get("fontes")
    if not isinstance(fontes, list) or not fontes:
        erros.append(f"{p}: 'fontes' vazia com valor não nulo")
    else:
        for f in fontes:
            if not isinstance(f, dict) or not f.get("url") or not f.get("acesso"):
                erros.append(f"{p}: fonte sem 'url' ou 'acesso': {f!r}")
    if not str(r.get("evidencia", "")).strip():
        erros.append(f"{p}: 'evidencia' vazia")
    elif len(str(r["evidencia"]).split()) > 80:
        avisos.append(f"{p}: evidência longa ({len(str(r['evidencia']).split())} palavras)")
    v = r["valor"]
    if nome in NOTAS:
        if not num(v) or not (0 <= v <= 10):
            erros.append(f"{p}: nota {v!r} fora de [0, 10]")
        if r.get("unidade") != "nota_0_10":
            avisos.append(f"{p}: unidade {r.get('unidade')!r} (esperado 'nota_0_10')")
    elif nome in MENSAIS:
        if not isinstance(v, list) or len(v) != 12 or not all(num(x) for x in v):
            erros.append(f"{p}: lista mensal precisa de 12 números")
    elif nome == "temporada.meses_alta":
        if (not isinstance(v, list) or not all(isinstance(m, int) and 1 <= m <= 12 for m in v)
                or len(set(v)) != len(v)):
            erros.append(f"{p}: precisa ser lista de meses distintos 1–12")
    elif nome in CUSTOS or nome == PASSEIO or nome in CONTAGENS or nome in ("seguranca.taxa_homicidios", "transporte.aeroporto_km"):
        if not num(v) or v < 0:
            erros.append(f"{p}: valor {v!r} deve ser número ≥ 0")


def sem_passeio(atributos):
    """Erro se há diária com valor e nenhum registro de custo.passeio (formato anterior à issue #67)."""
    if PASSEIO not in atributos and any((atributos.get(c) or {}).get("valor") is not None for c in CUSTOS):
        return (f"há custo.diaria.* com valor, mas falta '{PASSEIO}': desde a issue #67 a diária é só hospedagem "
                f"÷ 2 + alimentação, e o passeio vai em '{PASSEIO}' (valor, 0 se gratuito, ou null com motivo)")
    return None


def validar_destino(arq):
    erros, avisos = [], []
    try:
        d = json.loads(arq.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        return [f"JSON inválido: {e}"], []
    for c in CAMPOS_DESTINO:
        if c not in d:
            erros.append(f"falta o campo obrigatório '{c}'")
    if erros:
        return erros, avisos
    if not ID.match(d["id"]):
        erros.append(f"id {d['id']!r} fora do padrão <UF>-<slug>")
    if arq.stem != d["id"]:
        erros.append(f"nome do arquivo ({arq.stem}) difere do id ({d['id']})")
    if d["uf"] not in UFS or not d["id"].startswith(d["uf"] + "-"):
        erros.append(f"uf {d['uf']!r} inválida ou diferente do prefixo do id")
    if d["tipo_destino"] not in ("municipio", "regiao"):
        erros.append(f"tipo_destino {d['tipo_destino']!r} inválido")
    if d["municipio_base_ibge"] is not None and not re.match(r"^\d{7}$", str(d["municipio_base_ibge"])):
        erros.append(f"municipio_base_ibge {d['municipio_base_ibge']!r} não tem 7 dígitos")
    if not isinstance(d["municipios_ibge"], list):
        erros.append("municipios_ibge deve ser lista")
    co = d["coordenadas"]
    if co is not None:
        if not (isinstance(co, dict) and num(co.get("lat")) and num(co.get("lon"))):
            erros.append("coordenadas devem ter lat e lon numéricos")
        elif not (-34 <= co["lat"] <= 6 and -74 <= co["lon"] <= -28):
            erros.append(f"coordenadas fora do Brasil: {co}")
    if d["mtur_categoria"] not in (None, "A", "B", "C", "D", "E"):
        erros.append(f"mtur_categoria {d['mtur_categoria']!r} inválida")
    for c in ("criado_em", "atualizado_em"):
        if not DATA.match(str(d[c])):
            erros.append(f"{c} fora do formato AAAA-MM-DD")
    if not isinstance(d["atributos"], dict):
        erros.append("atributos deve ser objeto")
    else:
        for nome, r in d["atributos"].items():
            validar_registro(nome, r, erros, avisos)
        erro = sem_passeio(d["atributos"])
        if erro:
            erros.append(erro)
        praia = (d["atributos"].get("tipo.praia") or {}).get("valor")
        if d["uf"] in SEM_LITORAL and num(praia) and praia > TETO_PRAIA_FLUVIAL:
            erros.append(f"tipo.praia = {praia} numa UF sem litoral: praia de rio, lago ou represa vale no máximo "
                         f"{TETO_PRAIA_FLUVIAL}, e a nota dela vai em extra.praia_fluvial (issue #80)")
        serra = (d["atributos"].get("tipo.serra") or {}).get("valor")
        temp = (d["atributos"].get("clima.temp_media_mensal") or {}).get("valor")
        if num(serra) and serra > TETO_SERRA_QUENTE and isinstance(temp, list) and temp and min(temp) >= LIMITE_SERRA_C:
            erros.append(f"tipo.serra = {serra} com o mês mais frio a {min(temp):.1f} °C: sem clima de serra "
                         f"({LIMITE_SERRA_C:.0f} °C ou mais), tipo.serra vale no máximo {TETO_SERRA_QUENTE}, e a nota do "
                         "relevo vai em extra.serra_relevo (issue #86)")
    return erros, avisos


def main(ids):
    arqs = [PASTA / f"{i}.json" for i in ids] if ids else sorted(PASTA.glob("*.json"))
    total_e = total_a = 0
    for arq in arqs:
        if not arq.exists():
            print(f"[ERRO] {arq.name}: arquivo não encontrado")
            total_e += 1
            continue
        erros, avisos = validar_destino(arq)
        total_e += len(erros)
        total_a += len(avisos)
        if erros or avisos:
            print(f"--- {arq.name}")
            for e in erros:
                print(f"  [ERRO] {e}")
            for a in avisos:
                print(f"  [aviso] {a}")
    print(f"\n{len(arqs)} destino(s) verificados: {total_e} erro(s), {total_a} aviso(s).")
    return 1 if total_e else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
