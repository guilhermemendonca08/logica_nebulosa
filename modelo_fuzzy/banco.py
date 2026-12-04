"""Leitura dos dois bancos de destinos e conversão para uma representação única.

Representação interna de um destino:
    {"id", "nome", "uf", "banco": "vivo" | "manual",
     "valores": {atributo: (valor, confiança)},
     "imputados": [atributos que estavam ausentes]}

Atributos internos (ATRIBUTOS): notas 0-10 (tipos, beleza, segurança, acomodação,
transporte, atividades, passeio), custos do dia em R$/pessoa (diária + passeio, no banco vivo),
meses de alta temporada
e chuva mensal (só no banco vivo).
"""
import json
import unicodedata
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
PASTA_VIVO = RAIZ / "banco_vivo" / "destinos"
PASTA_SNAPSHOTS = RAIZ / "banco_vivo" / "snapshots"
ARQ_MANUAL = Path(__file__).resolve().parent / "dados" / "destinos_manual.json"
PASTA_FIXTURE = Path(__file__).resolve().parent / "testes" / "fixtures"
ARQ_PERFIS = Path(__file__).resolve().parent / "dados" / "perfis_teste.json"
ARQ_VALIDACAO = Path(__file__).resolve().parent / "dados" / "personas_validacao.json"   # E6-V (issue #91)

TIPOS = ["praia", "serra", "natureza", "cidade"]
ATIVIDADES = ["trilha", "mergulho", "barco", "radical", "noturna"]
PASSEIOS = ["sozinho", "casal", "familia", "amigos"]
ESTILOS = ["economico", "moderado", "luxo"]
NOTAS = ([f"tipo.{t}" for t in TIPOS] + ["beleza", "seguranca", "acomodacao", "transporte"]
         + [f"atividade.{a}" for a in ATIVIDADES] + [f"passeio.{p}" for p in PASSEIOS])
CUSTOS = [f"custo.{e}.{t}" for e in ESTILOS for t in ("baixa", "alta")]
ATRIBUTOS = NOTAS + CUSTOS + ["temporada.meses_alta", "clima.chuva_mm_mensal"]
MAX_IMPUTADOS = 2       # mais que isso: o destino sai dos rankings


def slug(texto):
    s = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return "-".join("".join(ch if ch.isalnum() else " " for ch in s).split())


# ---------------------------------------------------------------------------
# Banco vivo (formato de banco_vivo/ESQUEMA.md)
# ---------------------------------------------------------------------------
def _registro(atributos, nome):
    """(valor, confiança) de um atributo do banco vivo, ou None se ausente/nulo."""
    r = atributos.get(nome)
    if not isinstance(r, dict) or r.get("valor") is None:
        return None
    return r["valor"], float(r.get("confianca", 0.3))


def _combinar(partes):
    """Média dos valores ponderada pela confiança. A confiança resultante é a média
    das confianças, com a parte ausente contando como 0. Se tudo falta: None."""
    presentes = [p for p in partes if p is not None]
    if not presentes:
        return None
    pesos = [c for _, c in presentes]
    if sum(pesos) == 0:
        valor = float(np.mean([v for v, _ in presentes]))
    else:
        valor = sum(v * c for v, c in presentes) / sum(pesos)
    return valor, sum(pesos) / len(partes)


def _limitar(reg, lo=0.0, hi=10.0):
    return None if reg is None else (float(np.clip(reg[0], lo, hi)), reg[1])


def converter_vivo(bruto):
    """Um arquivo destinos/<id>.json -> {atributo interno: (valor, conf) ou None}."""
    a = bruto.get("atributos", {})
    val = {n: _registro(a, n) for n in
           [f"tipo.{t}" for t in TIPOS] + ["beleza"] + [f"atividade.{x}" for x in ATIVIDADES]
           + [f"passeio.{p}" for p in PASSEIOS]}

    # Acomodação: nota estimada + 10·log10(1 + hospedagens no OSM)/log10(1001), até 10
    hosp = _registro(a, "infra.hospedagens_osm")
    hosp = None if hosp is None else (min(10.0, 10 * np.log10(1 + hosp[0]) / np.log10(1001)), hosp[1])
    val["acomodacao"] = _limitar(_combinar([_registro(a, "infra.acomodacao_qualidade"), hosp]))

    # Transporte: nota de acesso + 10·(1 - km até o aeroporto/300), limitado a [0, 10]
    aero = _registro(a, "transporte.aeroporto_km")
    aero = None if aero is None else (float(np.clip(10 * (1 - aero[0] / 300), 0, 10)), aero[1])
    val["transporte"] = _limitar(_combinar([_registro(a, "transporte.acesso"), aero]))

    # Segurança: percepção do turista + (10 - homicídios por 100 mil/10), limitado a [0, 10]
    hom = _registro(a, "seguranca.taxa_homicidios")
    hom = None if hom is None else (float(np.clip(10 - hom[0] / 10, 0, 10)), hom[1])
    val["seguranca"] = _limitar(_combinar([_registro(a, "seguranca.percepcao_turista"), hom]))

    # Custo do dia = diária (hospedagem ÷ 2 + alimentação) + passeio (issue #67). A confiança é a média das
    # duas, ponderada pela parte de cada uma no total. Sem `custo.passeio` no arquivo (formato anterior à
    # issue #67, como nos snapshots antigos), a diária já inclui o passeio e é usada como está.
    passeio = _registro(a, "custo.passeio")
    for e in ESTILOS:
        for t in ("baixa", "alta"):
            diaria = _registro(a, f"custo.diaria.{e}.{t}")
            if diaria is not None and passeio is not None:
                total = diaria[0] + passeio[0]
                conf = (diaria[0] * diaria[1] + passeio[0] * passeio[1]) / total if total > 0 else diaria[1]
                diaria = (total, conf)
            val[f"custo.{e}.{t}"] = diaria
    # Oferta de luxo (chave luxo_veto, issue #88): 0 se não há luxo distinto do moderado (diária de luxo
    # <= moderada, como a regra R1 dos custos deixa); senão, a nota R4 da hospedagem (10 = "incluindo luxo",
    # 7 = "poucas opções de luxo", 4 = "limitada e simples"). Opcional: sem ela, não há veto.
    lux, mod = _registro(a, "custo.diaria.luxo.baixa"), _registro(a, "custo.diaria.moderado.baixa")
    r4 = _registro(a, "infra.acomodacao_qualidade")
    if lux is not None and mod is not None and lux[0] <= mod[0]:
        val["oferta_luxo"] = (0.0, lux[1])
    else:
        val["oferta_luxo"] = r4
    val["temporada.meses_alta"] = _registro(a, "temporada.meses_alta")
    chuva = _registro(a, "clima.chuva_mm_mensal")
    val["clima.chuva_mm_mensal"] = chuva if chuva is not None and len(chuva[0]) == 12 else None
    return val


def _mediana(lista_valores, atributo):
    """Valor típico do banco para imputar um atributo ausente."""
    if atributo == "temporada.meses_alta":     # meses que são alta em pelo menos metade
        return [m for m in range(1, 13) if sum(m in v for v in lista_valores) >= len(lista_valores) / 2]
    if atributo == "clima.chuva_mm_mensal":    # mediana mês a mês
        return [float(x) for x in np.median(np.array(lista_valores, dtype=float), axis=0)]
    return float(np.median(lista_valores))


# Se NENHUM destino do banco tem o atributo, não há mediana: usa-se um valor neutro.
NEUTRO = {"temporada.meses_alta": [], "clima.chuva_mm_mensal": [100.0] * 12}


def imputar(destinos, atributos):
    """Dado ausente: mediana do banco para aquele atributo, com confiança 0.
    Marca o destino como incompleto e separa os que têm mais de MAX_IMPUTADOS."""
    for atr in atributos:
        presentes = [d["valores"][atr][0] for d in destinos if d["valores"][atr] is not None]
        if presentes:
            tipico = _mediana(presentes, atr)
        elif atr.startswith("custo."):
            outros = [d["valores"][c][0] for d in destinos for c in CUSTOS if d["valores"][c] is not None]
            tipico = float(np.median(outros)) if outros else 300.0
        else:
            tipico = NEUTRO.get(atr, 5.0)
        for d in destinos:
            if d["valores"][atr] is None:
                d["valores"][atr] = (tipico, 0.0)
                d["imputados"].append(atr)
    validos, excluidos = [], []
    for d in destinos:
        d["incompleto"] = bool(d["imputados"])
        if len(d["imputados"]) > MAX_IMPUTADOS:
            excluidos.append({"id": d["id"], "nome": d["nome"],
                              "motivo": f"{len(d['imputados'])} atributos imputados: " + ", ".join(d["imputados"])})
        else:
            validos.append(d)
    return validos, excluidos


def carregar_vivo(pasta=None):
    """Lê destinos/*.json no formato do ESQUEMA. Devolve (destinos válidos, excluídos)."""
    pasta = pasta or PASTA_VIVO
    destinos = []
    for arq in sorted(Path(pasta).glob("*.json")):
        bruto = json.loads(arq.read_text(encoding="utf-8"))
        destinos.append({"id": bruto["id"], "nome": bruto["nome"], "uf": bruto["uf"], "banco": "vivo",
                         "valores": converter_vivo(bruto), "imputados": []})
    return imputar(destinos, ATRIBUTOS)


def banco_vivo_tem_dados(pasta=None):
    pasta = pasta or PASTA_VIVO
    return Path(pasta).is_dir() and any(Path(pasta).glob("*.json"))


# ---------------------------------------------------------------------------
# Banco manual (20 destinos inventados do protótipo anterior)
# ---------------------------------------------------------------------------
def carregar_manual(arquivo=ARQ_MANUAL):
    """Confiança 1 em tudo e sem clima. 'diaria' é da baixa temporada; na alta,
    multiplica-se por 'fator_alta'."""
    destinos = []
    for d in json.loads(Path(arquivo).read_text(encoding="utf-8"))["destinos"]:
        val = {f"tipo.{t}": (d["tipos"][t], 1.0) for t in TIPOS}
        val.update({f"atividade.{a}": (d["atividades"][a], 1.0) for a in ATIVIDADES})
        val.update({f"passeio.{p}": (d["passeio"][p], 1.0) for p in PASSEIOS})
        for n in ("beleza", "seguranca", "acomodacao", "transporte"):
            val[n] = (d[n], 1.0)
        for e in ESTILOS:
            val[f"custo.{e}.baixa"] = (d["diaria"][e], 1.0)
            val[f"custo.{e}.alta"] = (d["diaria"][e] * d["fator_alta"], 1.0)
        val["temporada.meses_alta"] = (d["meses_alta"], 1.0)
        destinos.append({"id": f"{d['uf']}-{slug(d['nome'])}", "nome": d["nome"], "uf": d["uf"],
                         "banco": "manual", "valores": val, "imputados": [], "incompleto": False})
    return destinos


# ---------------------------------------------------------------------------
# Perfis de usuário
# ---------------------------------------------------------------------------
def carregar_perfis(arquivo=ARQ_PERFIS):
    """As 8 personas de teste (FICTÍCIAS, em dados/perfis_teste.json). Além das preferências que o
    modelo lê, cada uma tem retrato, história e personalidade, que o avaliador do E6 lê."""
    dados = json.loads(Path(arquivo).read_text(encoding="utf-8"))
    return dados["personas"] if "personas" in dados else dados["membros"]


def perfis_sorteados(n=100, semente=2017):
    """Gerador simples de perfis aleatórios (semente fixa = sempre os mesmos):
    1 ou 2 tipos; notas pedidas (beleza, segurança, acomodação, transporte) inteiras
    de 3 a 10; 0 a 2 atividades; 2 a 10 dias; 1 a 5 pessoas; mês, estilo e passeio
    uniformes; orçamento = (R$ 100 a R$ 1.200 por pessoa por dia, uniforme) x dias x
    pessoas, arredondado para R$ 100."""
    rng = np.random.default_rng(semente)
    perfis = []
    for i in range(n):
        dias, pessoas = int(rng.integers(2, 11)), int(rng.integers(1, 6))
        perfis.append({
            "nome": f"sorteado_{i + 1:03d}",
            "tipos": [str(t) for t in rng.choice(TIPOS, size=int(rng.integers(1, 3)), replace=False)],
            "beleza": int(rng.integers(3, 11)), "seguranca": int(rng.integers(3, 11)),
            "acomodacao": int(rng.integers(3, 11)), "transporte": int(rng.integers(3, 11)),
            "atividades": [str(a) for a in rng.choice(ATIVIDADES, size=int(rng.integers(0, 3)), replace=False)],
            "orcamento": float(round(rng.uniform(100, 1200) * dias * pessoas, -2)),
            "dias": dias, "pessoas": pessoas, "mes": int(rng.integers(1, 13)),
            "estilo": str(rng.choice(ESTILOS)), "tipo_passeio": str(rng.choice(PASSEIOS)),
        })
    return perfis
