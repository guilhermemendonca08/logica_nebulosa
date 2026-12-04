"""Testes com assert simples. Rodar de dentro de modelo_fuzzy/:
    python testes/rodar_testes.py        (ou: python -m pytest testes, se houver pytest)
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import banco  # noqa: E402
import experimentos  # noqa: E402
from fuzzy import Variavel, forca_por_soma, forca_por_soma_enumerando, gauss, trap, tri  # noqa: E402
from modelo import AJUSTADO, ARTIGO, CHAVES, Modelo, calcular_entradas, config  # noqa: E402


def destinos_fixture():
    validos, excluidos = banco.carregar_vivo(banco.PASTA_FIXTURE)
    return validos


# --- E1: replicação ----------------------------------------------------------
def test_e1_replicacao():
    casos = json.loads(experimentos.CASOS_ARTIGO.read_text(encoding="utf-8"))["casos"]
    m = Modelo(ARTIGO)
    for c, esperado in zip(casos, experimentos.M1_ESPERADO):
        score, _ = m.avaliar_entradas({k: (c[k], 1.0) for k in experimentos.ENTRADAS_ARTIGO})
        assert abs(score - esperado) <= 0.05, (c["local"], score, esperado)


# --- Convolução max-min = enumeração explícita das regras ---------------------
def test_convolucao_igual_enumeracao_graus_aleatorios():
    rng = np.random.default_rng(1)
    casos_pesos = [
        [[1, 2, 3]] * 3 + [[1, 2, 3, 4, 5]] + [[1, 2, 3]] * 2,          # artigo (1215 regras)
        [[1, 2, 3]] * 3 + [[1, 2, 3, 4, 5]] + [[1, 2, 3]] * 3,          # com clima (3645)
        [[3, 6, 9], [2, 4, 6], [8 / 3, 16 / 3, 8]],                      # final da hierarquia
    ]
    for pesos in casos_pesos:
        for _ in range(20):
            graus = [rng.random(len(p)) * (rng.random(len(p)) > 0.3) for p in pesos]
            a, b = forca_por_soma(graus, pesos), forca_por_soma_enumerando(graus, pesos)
            assert a.keys() == b.keys()
            assert all(abs(a[s] - b[s]) < 1e-12 for s in a)


def test_convolucao_igual_enumeracao_no_modelo():
    perfis = banco.carregar_perfis() + banco.perfis_sorteados(5, semente=7)
    for cfg in (ARTIGO, AJUSTADO, config(AJUSTADO, hierarquia=False), config(ARTIGO, clima=True)):
        m = Modelo(cfg)
        for d in destinos_fixture():
            for p in perfis[:6]:
                s1, _ = m.avaliar(d, p)
                s2, _ = m.avaliar(d, p, enumerar=True)
                assert abs(s1 - s2) < 1e-9, (cfg, d["id"], p["nome"], s1, s2)


# --- Contagem de regras --------------------------------------------------------
def test_contagem_regras():
    assert Modelo(ARTIGO).n_regras == 1215
    assert Modelo(config(AJUSTADO, hierarquia=False)).n_regras == 3645 + 2     # + as 2 regras de veto
    assert Modelo(AJUSTADO).n_regras == 78 + 2
    assert Modelo(config(AJUSTADO, clima=False)).n_regras == 60 + 2
    assert Modelo(config(AJUSTADO, tipo_veto=False, luxo_veto=False)).n_regras == 78
    m = Modelo(AJUSTADO)
    assert [s.n_regras for s in m.subsistemas.values()] == [27, 9, 15]
    assert m.final.n_regras == 27
    assert len(Modelo(ARTIGO).unico.regras()) == 1215          # a lista explícita bate


def test_regra_extrema_do_artigo():
    """A melhor combinação (todos os termos de peso máximo) leva a MuitoAlto, e a pior, a MuitoBaixo."""
    regras = Modelo(ARTIGO).unico.regras()
    assert regras[0][1] == "MuitoBaixo" and regras[-1][1] == "MuitoAlto"


def test_pesos_da_camada_final():
    m = Modelo(AJUSTADO)
    pesos = {v.nome: v.pesos for v in m.final.entradas}
    assert np.allclose(pesos["atratividade"], [3, 6, 9])
    assert np.allclose(pesos["viabilidade"], [2, 4, 6])
    assert np.allclose(pesos["bem_estar"], [8 / 3, 16 / 3, 8])
    assert np.allclose(Modelo(config(AJUSTADO, clima=False)).final.entradas[0].pesos, [2, 4, 6])


# --- Incerteza: c = 1 é o caso singleton ---------------------------------------
def test_naosingleton_com_largura_zero_e_singleton():
    v = Variavel("x", 0, 10, {"A": trap(0, 0, 3, 4), "B": tri(3, 5, 7), "C": gauss(8, 0.7)})
    for x in np.linspace(-1, 11, 25):
        assert np.allclose(v.graus(x, 0.0), v.graus(x))
        assert np.allclose(v.graus(x, 1e-6), v.graus(x), atol=1e-4)   # largura minúscula ≈ singleton
        assert np.all(v.graus(x, 2.0) >= v.graus(x) - 1e-12)           # mais largo: graus maiores ou iguais


def test_confianca_1_igual_sem_incerteza():
    perfis = banco.carregar_perfis()
    com, sem = Modelo(AJUSTADO), Modelo(config(AJUSTADO, incerteza=False))
    for d in destinos_fixture():
        d1 = dict(d, valores={k: (v, 1.0) for k, (v, _) in d["valores"].items()})   # tudo com c = 1
        for p in perfis:
            assert abs(com.avaliar(d1, p)[0] - sem.avaliar(d1, p)[0]) < 1e-9


# --- Equações de entrada --------------------------------------------------------
def _destino(**notas):
    val = {a: (5.0, 1.0) for a in banco.NOTAS}
    val.update({c: (100.0, 1.0) for c in banco.CUSTOS})
    val["custo.moderado.alta"] = (200.0, 1.0)
    val["temporada.meses_alta"] = ([1, 7], 1.0)
    val["clima.chuva_mm_mensal"] = ([150.0] * 12, 1.0)
    val.update({k.replace("__", "."): (v, 1.0) for k, v in notas.items()})
    return {"id": "t", "nome": "t", "uf": "ZZ", "valores": val}


PERFIL = {"nome": "t", "tipos": ["praia", "serra"], "beleza": 7, "seguranca": 6, "acomodacao": 6,
          "transporte": 5, "atividades": ["trilha"], "orcamento": 2000, "dias": 5, "pessoas": 2,
          "mes": 1, "estilo": "moderado", "tipo_passeio": "casal"}


def test_equacoes_de_entrada():
    d = _destino(tipo__praia=9, tipo__serra=3, beleza=9, seguranca=8, acomodacao=8, transporte=7,
                 atividade__trilha=6, passeio__casal=8)
    art = calcular_entradas(d, PERFIL, ARTIGO)
    assert art["tipo"][0] == 20 - (9 + 3)                     # composto, artigo
    assert art["beleza"][0] == 2                              # |7 - 9|: o artigo pune o excesso
    assert art["infraestrutura"][0] == abs((6 + 5 + 10) - (8 + 7 + 6))
    assert abs(art["orcamento"][0] - (2000 - 200 * 5 * 2) / 5.5) < 1e-9   # janeiro = alta temporada
    assert art["passeio"][0] == 8 and "clima" not in art
    aj = calcular_entradas(d, PERFIL, AJUSTADO)
    assert aj["tipo"][0] == 10 - 3                            # tipo_min: o tipo mais fraco (serra 3)
    assert aj["beleza"][0] == 0 and aj["seguranca"][0] == 0   # pelo_menos: destino melhor não perde
    assert aj["orcamento"][0] == (2000 - 2000) / 2000         # orcamento_pct
    assert aj["clima"][0] == 10 - 150 / 30                    # clima
    junho = calcular_entradas(d, dict(PERFIL, mes=6), AJUSTADO)
    assert junho["orcamento"][0] == (2000 - 100 * 10) / 2000  # junho = baixa temporada


def test_cada_chave_muda_so_o_que_deve():
    d = _destino(beleza=9)
    perfil = dict(PERFIL, orcamento=3000)          # orçamento diferente do custo (2000)
    base = calcular_entradas(d, perfil, ARTIGO)
    for k in CHAVES:
        e = calcular_entradas(d, perfil, config(ARTIGO, **{k: True}))
        mudou = {n for n in e if n not in base or abs(e[n][0] - base[n][0]) > 1e-12}
        esperado = {"pelo_menos": {"beleza"}, "orcamento_pct": {"orcamento"}, "tipo_min": {"tipo"}, "tipo_veto": set(), "luxo_veto": set(),
                    "clima": {"clima"}, "incerteza": set(), "hierarquia": set()}[k]
        assert mudou == esperado, (k, mudou)


# --- Conversões do banco vivo ---------------------------------------------------
def _reg(v, c):
    return {"valor": v, "confianca": c}


def test_conversoes_banco_vivo():
    bruto = {"atributos": {
        "infra.acomodacao_qualidade": _reg(6, 0.5), "infra.hospedagens_osm": _reg(1000, 1.0),
        "transporte.aeroporto_km": _reg(150, 0.9),                         # sem transporte.acesso
        "seguranca.percepcao_turista": _reg(8, 0.6), "seguranca.taxa_homicidios": _reg(120, 1.0),
        "clima.chuva_mm_mensal": _reg([10] * 11, 0.9)}}                     # lista inválida (11 meses)
    v = banco.converter_vivo(bruto)
    assert np.allclose(v["acomodacao"], ((6 * 0.5 + 10 * 1.0) / 1.5, 0.75))
    assert np.allclose(v["transporte"], (5.0, 0.45))                      # 10·(1 - 150/300); conf 0,9/2
    assert np.allclose(v["seguranca"], ((8 * 0.6 + 0 * 1.0) / 1.6, 0.8))  # 10 - 120/10 -> limitado a 0
    assert v["clima.chuva_mm_mensal"] is None and v["beleza"] is None
    # só a contagem do OSM (5000 hospedagens): limitada a 10; a fonte ausente conta como confiança 0
    assert np.allclose(banco.converter_vivo({"atributos": {"infra.hospedagens_osm": _reg(5000, 1)}})["acomodacao"],
                       (10.0, 0.5))


def test_custo_do_dia_soma_o_passeio():
    # issue #67: a diária do banco é hospedagem ÷ 2 + alimentação; o modelo soma o passeio
    bruto = {"atributos": {"custo.diaria.moderado.baixa": _reg(300, 0.6), "custo.passeio": _reg(100, 0.3)}}
    assert np.allclose(banco.converter_vivo(bruto)["custo.moderado.baixa"], (400, (300 * 0.6 + 100 * 0.3) / 400))
    # passeio gratuito: o custo e a confiança da diária não mudam
    bruto["atributos"]["custo.passeio"] = _reg(0, 0.5)
    assert np.allclose(banco.converter_vivo(bruto)["custo.moderado.baixa"], (300, 0.6))
    # formato antigo (sem custo.passeio): a diária já inclui o passeio
    del bruto["atributos"]["custo.passeio"]
    assert np.allclose(banco.converter_vivo(bruto)["custo.moderado.baixa"], (300, 0.6))


def test_banco_manual():
    man = banco.carregar_manual()
    assert len(man) == 20
    fln = next(d for d in man if d["nome"] == "Florianópolis")
    assert fln["id"] == "SC-florianopolis"
    assert fln["valores"]["custo.moderado.alta"][0] == 320 * 1.7
    assert all(c == 1.0 for _, c in fln["valores"].values())
    assert "clima.chuva_mm_mensal" not in fln["valores"]


# --- Fixture e política de dados ausentes ---------------------------------------
def test_leitura_da_fixture():
    validos, excluidos = banco.carregar_vivo(banco.PASTA_FIXTURE)
    assert len(validos) == 3 and not excluidos
    assert all(d["uf"] == "ZZ" and "fictícia" in d["nome"] for d in validos)
    serra = next(d for d in validos if d["id"] == "ZZ-serra-imaginaria")
    assert serra["incompleto"] and serra["imputados"] == ["atividade.mergulho"]
    assert serra["valores"]["atividade.mergulho"] == (7.0, 0.0)          # mediana de 8 e 6, confiança 0
    vila = next(d for d in validos if d["id"] == "ZZ-vila-imaginaria")
    assert not vila["incompleto"] and np.isclose(vila["valores"]["transporte"][1], 0.2)   # só uma das 2 fontes


def test_exclusao_com_mais_de_2_imputados():
    def d(i, faltando):
        val = {a: (5.0 + i, 0.5) for a in banco.ATRIBUTOS[:4]}
        val.update({a: None for a in faltando})
        return {"id": f"d{i}", "nome": f"d{i}", "uf": "ZZ", "valores": val, "imputados": []}
    atrs = banco.ATRIBUTOS[:4]
    validos, excluidos = banco.imputar([d(0, []), d(1, atrs[:2]), d(2, atrs[:3])], atrs)
    assert [x["id"] for x in validos] == ["d0", "d1"] and excluidos[0]["id"] == "d2"
    assert validos[1]["valores"][atrs[0]] == (5.0, 0.0)                  # mediana dos presentes


# --- Ranking ---------------------------------------------------------------------
def test_kendall_e_desempate():
    assert experimentos.kendall([0, 1, 2], [0, 1, 2]) == 1.0
    assert experimentos.kendall([0, 1, 2], [2, 1, 0]) == -1.0
    c = experimentos.comparar(["a", "b", "c", "d"], ["a", "c", "b", "d"])
    assert c["mesmo_1o"] and c["top3"] == 1.0 and abs(c["tau"] - 4 / 6) < 1e-12
    linhas, empates = experimentos.rankear(Modelo(AJUSTADO), destinos_fixture(), banco.carregar_perfis()[0])
    assert len(linhas) == 3 and empates >= 0


# --- Veto do tipo (issue #84) ------------------------------------------------------
def test_veto_do_tipo():
    from fuzzy import aplicar_veto
    f = np.array([0.0, 0.2, 0.9, 1.0, 0.3])
    assert np.array_equal(aplicar_veto(f, 0.0), f)
    assert np.allclose(aplicar_veto(f, 0.4), [0.4, 0.2, 0.6, 0.6, 0.3])
    perfil = dict(PERFIL, tipos=["praia"])
    sem, com = config(AJUSTADO, tipo_veto=False), AJUSTADO
    ruim = _destino(tipo__praia=0, beleza=10, seguranca=10, passeio__casal=10)   # tudo bom, menos o tipo
    bom = _destino(tipo__praia=9, beleza=10, seguranca=10, passeio__casal=10)
    assert abs(Modelo(com).avaliar(ruim, perfil)[0] - 4.0) < 1e-6       # só o veto: centróide de MuitoBaixo
    assert Modelo(sem).avaliar(ruim, perfil)[0] > 8                      # sem o veto, a soma compensa
    assert Modelo(com).avaliar(bom, perfil)[0] == Modelo(sem).avaliar(bom, perfil)[0]
    assert Modelo(com).n_regras == Modelo(sem).n_regras + 1


def test_veto_de_luxo():
    from modelo import OFERTA_LUXO
    assert [float(OFERTA_LUXO.graus(x)[0]) for x in (0, 6, 7, 8, 10)] == [1.0, 1.0, 0.5, 0.0, 0.0]
    luxo = dict(PERFIL, tipos=["praia"], estilo="luxo")
    sem, com = config(AJUSTADO, luxo_veto=False), AJUSTADO
    sem_luxo = _destino(tipo__praia=9, beleza=10, seguranca=10, passeio__casal=10, oferta_luxo=0)
    com_luxo = _destino(tipo__praia=9, beleza=10, seguranca=10, passeio__casal=10, oferta_luxo=9)
    assert abs(Modelo(com).avaliar(sem_luxo, luxo)[0] - 4.0) < 1e-6         # só o veto dispara
    assert Modelo(com).avaliar(com_luxo, luxo)[0] == Modelo(sem).avaliar(com_luxo, luxo)[0]
    moderado = dict(luxo, estilo="moderado")                                  # só vale para o estilo luxo
    assert Modelo(com).avaliar(sem_luxo, moderado)[0] == Modelo(sem).avaliar(sem_luxo, moderado)[0]
    sem_dado = _destino(tipo__praia=9)                                        # sem oferta_luxo: sem veto
    assert Modelo(com).avaliar(sem_dado, luxo)[0] == Modelo(sem).avaliar(sem_dado, luxo)[0]


def test_servidor_igual_ao_modelo():
    """O Raio-X do frontend refaz a inferência passo a passo; o score tem de ser o do Modelo, com veto (issue #98)."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "frontend"))
    import servidor
    luxo = dict(PERFIL, tipos=["praia"], estilo="luxo")
    casos = [(d, p) for d in destinos_fixture() for p in banco.carregar_perfis()]
    casos += [(_destino(tipo__praia=0, beleza=10, seguranca=10, passeio__casal=10), dict(PERFIL, tipos=["praia"])),
              (_destino(tipo__praia=9, beleza=10, seguranca=10, passeio__casal=10, oferta_luxo=0), luxo)]
    vetados = 0
    for cfg in (AJUSTADO, ARTIGO, config(AJUSTADO, hierarquia=False), config(AJUSTADO, incerteza=False)):
        m = Modelo(cfg)
        for d, p in casos:
            exp = servidor.ESTADO.explicar_destino(m, d, p)
            assert abs(exp["score"] - m.avaliar(d, p)[0]) < 1e-9, (cfg, d["id"], p["nome"] if "nome" in p else p)
            vetados += max(exp.get("veto", {"tipo": 0.0}).values()) > 0.99
    assert vetados >= 2      # os dois casos montados disparam o veto (tipo e luxo) no ajustado
# --- Personas e E6 ---------------------------------------------------------------
def test_personas_completas():
    perfis = banco.carregar_perfis()
    assert len(perfis) == 8 and len({p["nome"] for p in perfis}) == 8
    for p in perfis:
        for campo in ("tipos", "beleza", "seguranca", "acomodacao", "transporte", "atividades", "orcamento",
                      "dias", "pessoas", "mes", "estilo", "tipo_passeio", "bio", "personalidade", "foto"):
            assert campo in p, (p["nome"], campo)
        assert (banco.ARQ_PERFIS.parent / p["foto"]).exists(), p["foto"]
    assert {t for p in perfis for t in p["tipos"]} == {"praia", "serra", "natureza", "cidade"}
    assert {p["estilo"] for p in perfis} == {"economico", "moderado", "luxo"}
    assert {p["tipo_passeio"] for p in perfis} == {"sozinho", "casal", "familia", "amigos"}


def test_e6_itens_cegos():
    destinos, p = destinos_fixture(), banco.carregar_perfis()[0]
    m_aj, m_ar = Modelo(AJUSTADO), Modelo(ARTIGO)
    a = experimentos.itens_e6(destinos, p, m_aj, m_ar)
    b = experimentos.itens_e6(destinos, p, m_aj, m_ar)
    assert a == b                                          # mesma semente, mesma lista
    ids = [x["id"] for x in a]
    assert len(ids) == len(set(ids)) == len(destinos)      # 3 destinos: todos entram, sem repetição
    assert all(x["ajustado"] or x["artigo"] or x["sorteado"] for x in a)
    assert not any(x["sorteado"] and (x["ajustado"] or x["artigo"]) for x in a)


def test_e6_estatisticas():
    assert abs(experimentos._kappa_quadratico([1, 2, 3, 4, 5], [1, 2, 3, 4, 5]) - 1) < 1e-12
    assert experimentos._p_permutacao([1.0] * 8) == 2 / 256
    assert experimentos._p_permutacao([1.0, -1.0]) == 1.0


def test_personas_de_validacao():
    """E6-V (issue #91): 8 personas novas, diferentes das de ajuste, cobrindo tipos, estilos, passeios e atividades."""
    val, ajuste = banco.carregar_perfis(banco.ARQ_VALIDACAO), banco.carregar_perfis()
    assert len(val) == 8 and len({p["nome"] for p in val}) == 8
    assert not {p["nome"] for p in val} & {p["nome"] for p in ajuste}
    for p in val:
        for campo in ("tipos", "beleza", "seguranca", "acomodacao", "transporte", "atividades", "orcamento",
                      "dias", "pessoas", "mes", "estilo", "tipo_passeio", "bio"):
            assert campo in p, (p["nome"], campo)
    assert {t for p in val for t in p["tipos"]} == set(banco.TIPOS)
    assert {p["estilo"] for p in val} == set(banco.ESTILOS)
    assert {p["tipo_passeio"] for p in val} == set(banco.PASSEIOS)
    assert {a for p in val for a in p["atividades"]} == set(banco.ATIVIDADES)
    assert set(experimentos.CONJUNTOS_E6) == {"e6", "e6v"}
