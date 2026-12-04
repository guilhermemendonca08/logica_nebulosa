"""Experimentos E1-E7. Uso (dentro de modelo_fuzzy/):

    python experimentos.py                    # roda tudo e gera RESULTADOS.md
    python experimentos.py e3 e7              # só alguns
    python experimentos.py --fixture          # força a fixture fictícia
    python experimentos.py e6v                # E6-V: o E6 com as personas de validação
    python experimentos.py resumo_avaliacao   # resume as notas do E6 e do E6-V (notas_*.csv)

Usa banco_vivo/destinos/ se houver arquivos; se não, a fixture fictícia de
testes/fixtures/ (com aviso). Grava CSVs em resultados/ e figuras em resultados/figuras/.
"""
import csv
import json
import random
import sys
import time
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

import banco  # noqa: E402
from modelo import (AJUSTADO, ARTIGO, CHAVES, SAIDA, TERMOS, TERMOS_CLIMA,  # noqa: E402
                    Modelo, config)

PASTA = Path(__file__).resolve().parent
RES, FIG = PASTA / "resultados", PASTA / "resultados" / "figuras"
CASOS_ARTIGO = PASTA / "dados" / "casos_artigo.json"
M1_ESPERADO = [15.87, 14.00, 14.00, 12.00, 16.00, 16.00, 16.00, 14.00]   # replicacao.json, modelo M1
ENTRADAS_ARTIGO = ["tipo", "beleza", "seguranca", "orcamento", "infraestrutura", "passeio"]
RESUMO = {}            # números que vão para RESULTADOS.md

# Cores (paleta categórica de referência, em ordem fixa) e tinta de texto
CORES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"]
TINTA, TINTA2, GRADE = "#0b0b0b", "#52514e", "#e4e3df"
plt.rcParams.update({"figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb",
                     "axes.edgecolor": GRADE, "axes.labelcolor": TINTA2, "text.color": TINTA,
                     "xtick.color": TINTA2, "ytick.color": TINTA2, "axes.grid": True,
                     "grid.color": GRADE, "grid.linewidth": 0.6, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.axisbelow": True, "font.size": 10, "axes.titlesize": 11})


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------
def gravar_csv(nome, linhas):
    (RES / nome).parent.mkdir(parents=True, exist_ok=True)
    with open(RES / nome, "w", newline="", encoding="utf-8-sig") as f:   # -sig: abre certo no Excel
        if not linhas:
            f.write("sem dados\n")
            return
        w = csv.DictWriter(f, fieldnames=list(linhas[0]), delimiter=";")
        w.writeheader()
        for ln in linhas:
            w.writerow({k: (f"{v:.4f}".replace(".", ",") if isinstance(v, float) else v) for k, v in ln.items()})


def salvar_fig(fig, nome):
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / nome, dpi=150, bbox_inches="tight")
    plt.close(fig)


def rankear(modelo, destinos, perfil):
    """Ranking de um perfil. Desempate: maior confiança média das entradas; depois,
    ordem alfabética. Scores iguais até a 3ª casa contam como empate."""
    linhas = []
    for d in destinos:
        s, det = modelo.avaliar(d, perfil)
        linhas.append({"id": d["id"], "nome": d["nome"], "uf": d["uf"], "score": s,
                       "conf": det["confianca"], "incompleto": d.get("incompleto", False)})
    linhas.sort(key=lambda x: (-round(x["score"], 3), -x["conf"], x["nome"]))
    empates = sum(round(a["score"], 3) == round(b["score"], 3) for a, b in zip(linhas, linhas[1:]))
    return linhas, empates


def rodar(cfg, destinos, perfis):
    """Rankings de todos os perfis. Devolve {nome do perfil: linhas}, empates e tempo."""
    m = Modelo(cfg)
    t0 = time.perf_counter()
    rankings, empates = {}, 0
    for p in perfis:
        rankings[p["nome"]], e = rankear(m, destinos, p)
        empates += e
    tempo = (time.perf_counter() - t0) / max(1, len(perfis) * len(destinos))
    return {"rankings": rankings, "empates": empates, "tempo": tempo, "n_regras": m.n_regras}


def kendall(a, b):
    """τ-b de Kendall entre duas listas (posições ou scores dos mesmos itens).
    Pares empatados não contam como concordantes nem discordantes. Sem empates, τ-b = τ-a."""
    n = len(a)
    if n < 2:
        return float("nan")
    pares = [(np.sign(a[i] - a[j]), np.sign(b[i] - b[j])) for i in range(n) for j in range(i + 1, n)]
    s = sum(x * y for x, y in pares)
    na, nb = sum(x != 0 for x, _ in pares), sum(y != 0 for _, y in pares)
    return float(s / np.sqrt(na * nb)) if na and nb else float("nan")


def comparar(ref, novo):
    """Compara duas ordens (listas de ids com os mesmos destinos)."""
    pos = {d: i for i, d in enumerate(novo)}
    k = min(3, len(ref))
    return {"mesmo_1o": ref[0] == novo[0], "top3": len(set(ref[:k]) & set(novo[:k])) / k,
            "tau": kendall(list(range(len(ref))), [pos[d] for d in ref])}


def comparar_execucoes(r_ref, r_novo):
    """Média das comparações, perfil a perfil (mesmos destinos, mesmos perfis)."""
    cs = [comparar([x["id"] for x in r_ref["rankings"][p]], [x["id"] for x in r_novo["rankings"][p]])
          for p in r_ref["rankings"]]
    taus = [c["tau"] for c in cs if not np.isnan(c["tau"])]
    return {"mesmo_1o_pct": 100 * float(np.mean([c["mesmo_1o"] for c in cs])),
            "top3_pct": 100 * float(np.mean([c["top3"] for c in cs])),
            "tau_medio": float(np.mean(taus)) if taus else float("nan")}


_BANCO = {}


def carregar_banco(forcar_fixture=False):
    """Banco vivo, se houver dados; senão, a fixture fictícia."""
    if "destinos" not in _BANCO:
        if banco.banco_vivo_tem_dados() and not forcar_fixture:
            origem = "banco vivo (banco_vivo/destinos/)"
            validos, excluidos = banco.carregar_vivo()
        else:
            origem = "FIXTURE FICTÍCIA (testes/fixtures/): o banco vivo ainda está vazio"
            validos, excluidos = banco.carregar_vivo(banco.PASTA_FIXTURE)
            print("AVISO: usando a fixture fictícia; os números NÃO dizem nada sobre destinos reais.")
        _BANCO.update(destinos=validos, excluidos=excluidos, origem=origem)
        RESUMO["banco"] = {"origem": origem, "n_validos": len(validos), "n_excluidos": len(excluidos),
                           "n_incompletos": sum(d["incompleto"] for d in validos),
                           "fixture": origem.startswith("FIXTURE")}
        gravar_csv("excluidos.csv", excluidos)
    return _BANCO["destinos"]


def todos_perfis():
    return banco.carregar_perfis() + banco.perfis_sorteados(100, semente=2017)


def fmt(x, casas=1):
    return "–" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{casas}f}".replace(".", ",")


# ---------------------------------------------------------------------------
# Figura 1: pertinências (publicadas) + clima (nossa)
# ---------------------------------------------------------------------------
def figura_pertinencias():
    paineis = [("tipo", 0, 10, TERMOS["tipo"]), ("beleza", 0, 10, TERMOS["beleza"]),
               ("segurança", 0, 10, TERMOS["seguranca"]), ("orçamento (US$)", -500, 500, TERMOS["orcamento"]),
               ("infraestrutura", 0, 10, TERMOS["infraestrutura"]), ("passeio", 0, 10, TERMOS["passeio"]),
               ("clima (nosso)", 0, 10, TERMOS_CLIMA), ("saída: score", 0, 20, SAIDA.termos)]
    fig, axs = plt.subplots(2, 4, figsize=(14, 5.6))
    for ax, (nome, lo, hi, termos) in zip(axs.flat, paineis):
        x = np.linspace(lo, hi, 501)
        for i, (rot, f) in enumerate(termos.items()):
            ax.plot(x, f(x), lw=2, color=CORES[i], label=rot)
        ax.set_title(nome)
        ax.set_ylim(-0.03, 1.08)
        ax.legend(fontsize=7, frameon=False, loc="center right")
    fig.suptitle("Funções de pertinência: as 6 entradas e a saída são do artigo; o clima é alteração nossa "
                 "(termos do pior para o melhor)", fontsize=11)
    fig.tight_layout()
    salvar_fig(fig, "f1_pertinencias.png")


# ---------------------------------------------------------------------------
# E1 — replicação
# ---------------------------------------------------------------------------
def e1():
    casos = json.loads(CASOS_ARTIGO.read_text(encoding="utf-8"))["casos"]
    m = Modelo(ARTIGO)
    linhas = []
    for c, esperado in zip(casos, M1_ESPERADO):
        score, _ = m.avaliar_entradas({k: (c[k], 1.0) for k in ENTRADAS_ARTIGO})
        linhas.append({"experimento": c["experimento"], "local": c["local"], "score_artigo": c["score_artigo"],
                       "m1_anterior": esperado, "nosso": score, "bate_m1": abs(score - esperado) <= 0.05})
    gravar_csv("e1_replicacao.csv", linhas)
    erro = float(np.sqrt(np.mean([(ln["nosso"] - ln["score_artigo"]) ** 2 for ln in linhas])))
    ordem = {}       # τ-b entre os scores do artigo e os nossos (arredondados em 2 casas)
    for exp in (1, 2):
        g = [ln for ln in linhas if ln["experimento"] == exp]
        nossos = [round(ln["nosso"], 2) for ln in g]
        empates = sum(nossos[i] == nossos[j] for i in range(len(g)) for j in range(i + 1, len(g)))
        ordem[exp] = (kendall([ln["score_artigo"] for ln in g], nossos), empates)
    RESUMO["e1"] = {"bate": sum(ln["bate_m1"] for ln in linhas), "n": len(linhas), "rmse_artigo": erro,
                    "linhas": linhas, "ordem": ordem}
    print(f"E1: {RESUMO['e1']['bate']}/{len(linhas)} casos iguais ao M1 (±0,05); RMSE contra o artigo = {erro:.2f}")

    fig, ax = plt.subplots(figsize=(9, 3.8))
    x = np.arange(len(linhas))
    ax.bar(x - 0.2, [ln["score_artigo"] for ln in linhas], 0.38, color=CORES[0], label="publicado no artigo")
    ax.bar(x + 0.2, [ln["nosso"] for ln in linhas], 0.38, color=CORES[1], label="nosso (regras inferidas)")
    ax.set_xticks(x, [f"E{ln['experimento']} {ln['local']}" for ln in linhas], rotation=20, fontsize=8)
    ax.set_ylabel("score (0 a 20)")
    ax.set_ylim(0, 20)
    ax.legend(frameon=False, ncol=2, loc="upper right")
    ax.set_title("E1: mesmas entradas do artigo. Bandarban tem a mesma entrada em E1 e E2 e o artigo dá 11,54 e 9,47")
    salvar_fig(fig, "f2_e1_replicacao.png")


# ---------------------------------------------------------------------------
# E2 — banco manual x banco vivo
# ---------------------------------------------------------------------------
def e2():
    vivo = carregar_banco()
    manual = banco.carregar_manual()
    chave = {(d["uf"], banco.slug(d["nome"])): d for d in vivo}
    por_id = {d["id"]: d for d in vivo}
    pares = []                                       # (manual, vivo) presentes nos dois
    for d in manual:
        v = por_id.get(d["id"]) or chave.get((d["uf"], banco.slug(d["nome"])))
        if v is not None:
            pares.append((d, v))
    RESUMO["e2"] = {"n_comuns": len(pares)}
    if len(pares) < 2:
        print(f"E2: só {len(pares)} destino(s) presente(s) nos dois bancos; comparação adiada.")
        gravar_csv("e2_rankings.csv", [])
        gravar_csv("e2_diferencas_atributos.csv", [])
        return
    cfg = config(AJUSTADO, clima=False)               # o banco manual não tem clima
    perfis = banco.carregar_perfis()
    # mesmo id nos dois lados, para comparar as ordens
    man = [dict(m, id=v["id"]) for m, v in pares]
    viv = [v for _, v in pares]
    r_man, r_viv = rodar(cfg, man, perfis), rodar(cfg, viv, perfis)
    linhas, comps = [], []
    for p in perfis:
        a, b = r_man["rankings"][p["nome"]], r_viv["rankings"][p["nome"]]
        comps.append(comparar([x["id"] for x in a], [x["id"] for x in b]))
        for i, (x, y) in enumerate(zip(a, b)):
            linhas.append({"perfil": p["nome"], "posicao": i + 1, "manual": x["nome"], "score_manual": x["score"],
                           "vivo": y["nome"], "score_vivo": y["score"]})
    gravar_csv("e2_rankings.csv", linhas)

    difs = []
    for m, v in pares:
        for atr in banco.NOTAS + banco.CUSTOS:
            a, b = m["valores"][atr][0], v["valores"][atr][0]
            rel = atr.startswith("custo.")
            difs.append({"destino": m["nome"], "atributo": atr, "manual": float(a), "vivo": float(b),
                         "diferenca": float(100 * (b - a) / a if rel else b - a),
                         "unidade": "% (custo)" if rel else "pontos 0-10",
                         "confianca_vivo": v["valores"][atr][1], "imputado_no_vivo": atr in v["imputados"]})
    difs.sort(key=lambda d: -abs(d["diferenca"]) if d["unidade"] == "pontos 0-10" else 0)
    gravar_csv("e2_diferencas_atributos.csv", difs)
    por_atr = {}
    for d in difs:
        if not d["imputado_no_vivo"]:
            por_atr.setdefault(d["atributo"], []).append(abs(d["diferenca"]))
    media_atr = sorted(((a, float(np.mean(v))) for a, v in por_atr.items()), key=lambda t: -t[1])
    RESUMO["e2"].update({
        "mesmo_1o": sum(c["mesmo_1o"] for c in comps), "n_perfis": len(comps),
        "top3_pct": 100 * np.mean([c["top3"] for c in comps]), "tau_medio": float(np.nanmean([c["tau"] for c in comps])),
        "top_notas": [d for d in difs if d["unidade"] == "pontos 0-10" and not d["imputado_no_vivo"]][:5],
        "media_atr_notas": [t for t in media_atr if not t[0].startswith("custo.")][:5],
        "media_atr_custos": [t for t in media_atr if t[0].startswith("custo.")][:3]})
    print(f"E2: {len(pares)} destinos comuns; mesmo 1º lugar em {RESUMO['e2']['mesmo_1o']}/{len(comps)} perfis")

    notas = [t for t in media_atr if not t[0].startswith("custo.")][:12][::-1]
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.barh([a for a, _ in notas], [v for _, v in notas], color=CORES[0], height=0.6)
    for i, (_, v) in enumerate(notas):
        ax.text(v + 0.05, i, fmt(v), va="center", fontsize=8, color=TINTA2)
    ax.set_xlabel("diferença média |vivo − manual| (pontos de 0 a 10)")
    ax.set_title(f"E2: onde o banco inventado mais difere do coletado ({len(pares)} destinos)")
    salvar_fig(fig, "f3_e2_diferencas.png")


# ---------------------------------------------------------------------------
# E3 — artigo x ajustado, uma chave de cada vez
# ---------------------------------------------------------------------------
def e3():
    destinos, perfis = carregar_banco(), todos_perfis()
    base = rodar(ARTIGO, destinos, perfis)
    linhas = [{"variante": "artigo", "n_regras": base["n_regras"], "mesmo_1o_pct": 100.0, "top3_pct": 100.0,
               "tau_medio": 1.0, "empates": base["empates"]}]
    for k in CHAVES:
        r = rodar(config(ARTIGO, **{k: True}), destinos, perfis)
        linhas.append({"variante": f"artigo + {k}", "n_regras": r["n_regras"], **comparar_execucoes(base, r),
                       "empates": r["empates"]})
    aj = rodar(AJUSTADO, destinos, perfis)
    linhas.append({"variante": f"ajustado ({len(CHAVES)} chaves)", "n_regras": aj["n_regras"], **comparar_execucoes(base, aj),
                   "empates": aj["empates"]})
    gravar_csv("e3_efeito_chaves.csv", linhas)
    top = []
    for p in banco.carregar_perfis():
        for nome, r in (("artigo", base), ("ajustado", aj)):
            for i, x in enumerate(r["rankings"][p["nome"]][:3]):
                top.append({"perfil": p["nome"], "variante": nome, "posicao": i + 1, "destino": x["nome"],
                            "score": x["score"], "confianca": x["conf"]})
    gravar_csv("e3_top3_perfis_teste.csv", top)
    RESUMO["e3"] = {"linhas": linhas, "n_perfis": len(perfis), "n_destinos": len(destinos)}
    print("E3: " + "; ".join(f"{ln['variante']}: 1º igual {ln['mesmo_1o_pct']:.0f}%" for ln in linhas[1:]))

    ls = linhas[1:][::-1]
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.8), sharey=True)
    axs[0].barh([ln["variante"] for ln in ls], [ln["mesmo_1o_pct"] for ln in ls], color=CORES[0], height=0.6)
    axs[0].set_xlim(0, 100)
    axs[0].set_xlabel("mesmo 1º lugar que o artigo (% dos perfis)")
    axs[1].barh([ln["variante"] for ln in ls], [ln["tau_medio"] for ln in ls], color=CORES[1], height=0.6)
    axs[1].set_xlim(-1, 1)
    axs[1].set_xlabel("τ de Kendall médio contra o artigo")
    for ax, campo, casas in ((axs[0], "mesmo_1o_pct", 0), (axs[1], "tau_medio", 2)):
        for i, ln in enumerate(ls):
            ax.text(ln[campo], i, " " + fmt(ln[campo], casas), va="center", fontsize=8, color=TINTA2)
    fig.suptitle(f"E3: efeito de ligar cada chave sozinha ({len(perfis)} perfis, {len(destinos)} destinos)")
    fig.tight_layout()
    salvar_fig(fig, "f4_e3_chaves.png")


# ---------------------------------------------------------------------------
# E4 — efeito da incerteza
# ---------------------------------------------------------------------------
def e4():
    destinos, perfis = carregar_banco(), todos_perfis()
    com, sem = rodar(AJUSTADO, destinos, perfis), rodar(config(AJUSTADO, incerteza=False), destinos, perfis)
    est = {d["id"]: {"nome": d["nome"], "dpos": [], "dscore": [], "conf": []} for d in destinos}
    for p in perfis:
        pos_sem = {x["id"]: i for i, x in enumerate(sem["rankings"][p["nome"]])}
        sc_sem = {x["id"]: x["score"] for x in sem["rankings"][p["nome"]]}
        for i, x in enumerate(com["rankings"][p["nome"]]):
            e = est[x["id"]]
            e["dpos"].append(pos_sem[x["id"]] - i)            # > 0: sobe com a incerteza
            e["dscore"].append(x["score"] - sc_sem[x["id"]])
            e["conf"].append(x["conf"])
    linhas = sorted(({"destino": e["nome"], "posicoes_ganhas_media": float(np.mean(e["dpos"])),
                      "delta_score_medio": float(np.mean(e["dscore"])), "confianca_media": float(np.mean(e["conf"]))}
                     for e in est.values()), key=lambda ln: -ln["posicoes_ganhas_media"])
    gravar_csv("e4_incerteza.csv", linhas)
    confs = [ln["confianca_media"] for ln in linhas]
    ds = [ln["delta_score_medio"] for ln in linhas]
    corr = float(np.corrcoef(confs, ds)[0, 1]) if len(linhas) >= 3 and np.std(confs) > 0 and np.std(ds) > 0 else float("nan")
    RESUMO["e4"] = {**comparar_execucoes(sem, com), "linhas": linhas, "corr": corr,
                    "dscore_abs": float(np.mean([abs(v) for e in est.values() for v in e["dscore"]])),
                    "dscore_medio": float(np.mean([v for e in est.values() for v in e["dscore"]])),
                    "pct_acima_meio": 100 * float(np.mean([x["score"] > 10 for r in sem["rankings"].values() for x in r]))}
    print(f"E4: mesmo 1º lugar com/sem incerteza em {RESUMO['e4']['mesmo_1o_pct']:.0f}% dos perfis")

    fig, ax = plt.subplots(figsize=(6.5, 4))
    ax.scatter(confs, ds, s=36, color=CORES[0], edgecolor="#fcfcfb", linewidth=1.5)
    ax.axhline(0, color=TINTA2, lw=0.8)
    for ln in linhas if len(linhas) <= 12 else linhas[:3] + linhas[-3:]:
        ax.annotate(ln["destino"], (ln["confianca_media"], ln["delta_score_medio"]), fontsize=7,
                    color=TINTA2, xytext=(4, 3), textcoords="offset points")
    ax.set_xlabel("confiança média das entradas do destino")
    ax.set_ylabel("Δ score médio (com − sem incerteza)")
    ax.set_title("E4: quanto a chave 'incerteza' muda o score de cada destino")
    salvar_fig(fig, "f5_e4_incerteza.png")


# ---------------------------------------------------------------------------
# E5 — banco "vivo": dois snapshots datados
# ---------------------------------------------------------------------------
def e5():
    pastas = sorted(p for p in banco.PASTA_SNAPSHOTS.glob("*") if p.is_dir()) if banco.PASTA_SNAPSHOTS.is_dir() else []
    if len(pastas) < 2:
        print(f"E5: há {len(pastas)} snapshot(s) em banco_vivo/snapshots/; são precisos 2. Nada a comparar.")
        RESUMO["e5"] = {"n_snapshots": len(pastas)}
        return
    antes, depois = pastas[-2], pastas[-1]
    (a, _), (b, _) = banco.carregar_vivo(antes), banco.carregar_vivo(depois)
    ia, ib = {d["id"]: d for d in a}, {d["id"]: d for d in b}
    comuns = sorted(set(ia) & set(ib))
    mud = []
    for i in comuns:
        for atr in banco.ATRIBUTOS:
            va, vb = ia[i]["valores"][atr][0], ib[i]["valores"][atr][0]
            if va != vb:
                mud.append({"destino": i, "atributo": atr, "antes": str(va), "depois": str(vb)})
    gravar_csv("e5_mudancas_atributos.csv", mud)
    res = {"antes": antes.name, "depois": depois.name, "novos": len(set(ib) - set(ia)),
           "removidos": len(set(ia) - set(ib)), "comuns": len(comuns), "atributos_mudados": len(mud)}
    if len(comuns) >= 2:
        perfis = todos_perfis()
        ra = rodar(AJUSTADO, [ia[i] for i in comuns], perfis)
        rb = rodar(AJUSTADO, [ib[i] for i in comuns], perfis)
        res.update(comparar_execucoes(ra, rb))
    gravar_csv("e5_snapshots.csv", [res])
    RESUMO["e5"] = {"n_snapshots": len(pastas), **res}
    print(f"E5: {antes.name} -> {depois.name}: {res}")


# ---------------------------------------------------------------------------
# E6 — avaliação cega (ajustado x artigo x sorteado)
# ---------------------------------------------------------------------------
# Para cada persona, uma lista embaralhada com o top-5 do modelo ajustado, o top-5 da variante "artigo"
# e 5 destinos sorteados fora dos dois (um destino nos dois tops entra uma vez só). O avaliador vê só a
# persona, o nome e a UF de cada destino (fichas.md / planilha.csv); a chave (chave.csv) diz de que grupo
# veio cada item. Cada avaliador grava as notas em resultados/<pasta>/notas_<avaliador>.csv.
# Dois conjuntos de personas: as de ajuste (E6; as correções #80-#88 saíram dos erros vistos nelas) e as de
# validação (E6-V; gravadas antes de o modelo rodar com elas e nunca usadas para ajustar nada, issue #91).
CONJUNTOS_E6 = {
    "e6": {"pasta": "e6", "titulo": "E6", "arquivo": None, "fig": "f7_e6_avaliacao.png"},
    "e6v": {"pasta": "e6_validacao", "titulo": "E6-V", "arquivo": banco.ARQ_VALIDACAO, "fig": "f8_e6v_validacao.png"},
}


def perfis_e6(conj):
    arq = CONJUNTOS_E6[conj]["arquivo"]
    return banco.carregar_perfis(arq) if arq else banco.carregar_perfis()
N_TOP, N_SORTEADOS = 5, 5
GRUPOS_E6 = [("ajustado", "top-5 do ajustado"), ("artigo", "top-5 do artigo"), ("sorteado", "sorteados")]
ESCALA_E6 = ["5 = excelente para essa pessoa: eu recomendaria com entusiasmo",
             "4 = boa escolha",
             "3 = razoável: serve, mas há opções claramente melhores",
             "2 = fraca: combina pouco",
             "1 = não combina com essa pessoa"]
NOMES_MES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro",
             "outubro", "novembro", "dezembro"]


def _ler_csv(arq):
    with open(arq, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=";"))


def _num(s):
    return float(str(s).replace(",", "."))


def itens_e6(destinos, perfil, m_aj, m_ar):
    """Os itens cegos de uma persona, já embaralhados (semente = nome da persona: sempre os mesmos
    para o mesmo banco). Cada item traz posição e score nas duas variantes."""
    r_aj, _ = rankear(m_aj, destinos, perfil)
    r_ar, _ = rankear(m_ar, destinos, perfil)
    pos_aj = {x["id"]: (i + 1, x["score"]) for i, x in enumerate(r_aj)}
    pos_ar = {x["id"]: (i + 1, x["score"]) for i, x in enumerate(r_ar)}
    top_aj, top_ar = [x["id"] for x in r_aj[:N_TOP]], [x["id"] for x in r_ar[:N_TOP]]
    rng = random.Random(f"e6-{perfil['nome']}")
    resto = sorted(set(pos_aj) - set(top_aj) - set(top_ar))
    sorteados = rng.sample(resto, min(N_SORTEADOS, len(resto)))
    ids = list(dict.fromkeys(top_aj + top_ar + sorteados))
    rng.shuffle(ids)
    por_id = {d["id"]: d for d in destinos}
    return [{"persona": perfil["nome"], "item": k, "id": i, "destino": por_id[i]["nome"], "uf": por_id[i]["uf"],
             "ajustado": i in top_aj, "artigo": i in top_ar, "sorteado": i in sorteados,
             "posicao_ajustado": pos_aj[i][0], "score_ajustado": pos_aj[i][1],
             "posicao_artigo": pos_ar[i][0], "score_artigo": pos_ar[i][1]} for k, i in enumerate(ids, 1)]


def ficha_persona(p):
    """O texto que o avaliador lê sobre a persona (sem nada do modelo)."""
    ativ = ", ".join(p["atividades"]) if p["atividades"] else "nenhuma em especial"
    reais = f"{p['orcamento']:,}".replace(",", ".")
    return [f"## {p['nome']}: {p.get('nome_completo', p['nome'])}, {p.get('idade', '?')} anos, "
            f"{p.get('profissao', '')}, de {p.get('cidade', '?')}", "",
            f"> \"{p.get('frase', '')}\"", "",
            p.get("bio", ""), "",
            f"- **Personalidade:** {', '.join(p.get('personalidade', []))}.",
            f"- **Como viaja:** {p.get('como_viaja', '')}",
            f"- **Evita:** {p.get('evita', '')}",
            f"- **Quer:** {' e '.join(p['tipos'])}; atividades: {ativ}.",
            f"- **Viagem:** {p['pessoas']} pessoa(s), {p['dias']} dias em {NOMES_MES[p['mes'] - 1]}, "
            f"estilo {p['estilo']}, orçamento total de R$ {reais} (hospedagem, alimentação e passeios no "
            "destino; a passagem fica de fora).",
            f"- **Exigências (0 a 10):** beleza ≥ {p['beleza']}, segurança ≥ {p['seguranca']}, "
            f"hospedagem ≥ {p['acomodacao']}, acesso e transporte ≥ {p['transporte']}.", ""]


def escrever_fichas(perfis, itens, conj="e6"):
    c = CONJUNTOS_E6[conj]
    L = [f"# {c['titulo']}: fichas para a avaliação cega", "",
         "Para cada persona abaixo, dê uma nota de 1 a 5 a cada destino da lista, pensando só em quanto ele "
         "combina com ESSA pessoa nessa viagem:", ""] + [f"- {e}" for e in ESCALA_E6] + [
         "", "Regras:",
         "- Considere o tipo de lugar, as atividades, a segurança, a hospedagem, o acesso ao destino "
         "(aeroporto, estrada), o custo no estilo pedido e a época do ano.",
         "- O orçamento não inclui a passagem. Não penalize a distância da cidade onde a persona mora.",
         "- Avalie cada destino por si: as notas podem se repetir. A ordem da lista é aleatória.",
         "- Em `conhece`, diga se você conhece o destino: `bem`, `pouco` ou `nao`. Se não conhece, dê a nota "
         "pelo que sabe da região e marque `nao`.",
         f"- As notas vão em `resultados/{c['pasta']}/notas_<avaliador>.csv` (copie `planilha.csv`).", ""]
    for p in perfis:
        L += ficha_persona(p) + ["| item | destino | UF |", "|---|---|---|"]
        L += [f"| {x['item']} | {x['destino']} | {x['uf']} |" for x in itens if x["persona"] == p["nome"]]
        L += [""]
    (RES / c["pasta"] / "fichas.md").write_text("\n".join(L), encoding="utf-8")


def e6(conj="e6"):
    c = CONJUNTOS_E6[conj]
    pasta = RES / c["pasta"]
    notas = sorted(pasta.glob("notas_*.csv"))
    if notas:
        print(f"{c['titulo']}: já há notas ({', '.join(a.name for a in notas)}); a chave e a planilha NÃO foram "
              "refeitas (apague as notas para refazer com o banco de hoje).")
        resumo_avaliacao(conj)
        return
    destinos, perfis = carregar_banco(), perfis_e6(conj)
    m_aj, m_ar = Modelo(AJUSTADO), Modelo(ARTIGO)
    itens = [x for p in perfis for x in itens_e6(destinos, p, m_aj, m_ar)]
    sn = lambda b: "sim" if b else "não"                                          # noqa: E731
    gravar_csv(f"{c['pasta']}/chave.csv", [{**x, "ajustado": sn(x["ajustado"]), "artigo": sn(x["artigo"]),
                                 "sorteado": sn(x["sorteado"])} for x in itens])
    gravar_csv(f"{c['pasta']}/planilha.csv", [{"persona": x["persona"], "item": x["item"], "destino": x["destino"],
                                    "uf": x["uf"], "nota_1a5": "", "conhece": "", "comentario": ""} for x in itens])
    escrever_fichas(perfis, itens, conj)
    RESUMO[conj] = {"n_personas": len(perfis), "n_itens": len(itens), "notas": False}
    print(f"{c['titulo']}: {len(itens)} itens cegos para {len(perfis)} personas em resultados/{c['pasta']}/ "
          "(sem notas ainda)")


def e6v():
    e6("e6v")


def _kappa_quadratico(a, b, k=5):
    """κ de Cohen com pesos quadráticos, para notas inteiras de 1 a k."""
    o = np.zeros((k, k))
    for x, y in zip(a, b):
        o[int(x) - 1, int(y) - 1] += 1
    o /= o.sum()
    e = np.outer(o.sum(1), o.sum(0))
    w = np.array([[(i - j) ** 2 for j in range(k)] for i in range(k)]) / (k - 1) ** 2
    return float(1 - (w * o).sum() / (w * e).sum()) if (w * e).sum() else float("nan")


def _p_permutacao(difs):
    """p bicaudal de um teste de permutação por troca de sinal (exato) para a média das diferenças
    pareadas (uma por persona)."""
    d = np.array(difs, dtype=float)
    obs = abs(d.mean())
    sinais = np.array(np.meshgrid(*[[-1, 1]] * len(d))).reshape(len(d), -1).T
    return float(np.mean(np.abs((sinais * d).mean(1)) >= obs - 1e-12))


def resumo_avaliacao(conj="e6"):
    """Lê resultados/<pasta>/notas_*.csv, liga à chave e compara ajustado x artigo x sorteado."""
    c0 = CONJUNTOS_E6[conj]
    pasta = RES / c0["pasta"]
    chave = ({(x["persona"], int(x["item"])): x for x in _ler_csv(pasta / "chave.csv")}
             if (pasta / "chave.csv").exists() else {})
    avaliacoes = {}
    for arq in sorted(pasta.glob("notas_*.csv")):
        notas = {}
        for ln in _ler_csv(arq):
            if ln.get("nota_1a5", "").strip():
                notas[(ln["persona"], int(ln["item"]))] = {"nota": _num(ln["nota_1a5"]),
                                                           "conhece": ln.get("conhece", "").strip().lower()}
        faltam = set(chave) - set(notas)
        if faltam:
            print(f"AVISO: {arq.name} sem nota em {len(faltam)} item(ns); eles ficam de fora.")
        avaliacoes[arq.stem.replace("notas_", "")] = notas
    if not chave or not avaliacoes:
        print(f"{c0['titulo']}: nenhuma nota em resultados/{c0['pasta']}/notas_*.csv ainda.")
        RESUMO[conj] = {"notas": False}
        return
    personas = list(dict.fromkeys(p for p, _ in chave))
    if len(avaliacoes) > 1:                    # média dos avaliadores, item a item
        comuns = set.intersection(*[set(n) for n in avaliacoes.values()])
        avaliacoes["média dos avaliadores"] = {
            k: {"nota": float(np.mean([n[k]["nota"] for n in avaliacoes.values()])), "conhece": ""} for k in comuns}

    medias, comparacoes, correl = [], [], []
    for av, notas in avaliacoes.items():
        def media(persona, grupo):
            ns = [v["nota"] for k, v in notas.items() if chave[k][grupo] == "sim" and (persona is None or k[0] == persona)]
            return float(np.mean(ns)) if ns else float("nan")
        for g, rot in GRUPOS_E6:
            ns = [v["nota"] for k, v in notas.items() if chave[k][g] == "sim"]
            medias.append({"avaliador": av, "grupo": rot, "n": len(ns), "nota_media": float(np.mean(ns)),
                           "desvio": float(np.std(ns, ddof=1)) if len(ns) > 1 else float("nan")})
        for a, b in (("ajustado", "sorteado"), ("artigo", "sorteado"), ("ajustado", "artigo")):
            difs = [media(p, a) - media(p, b) for p in personas]
            difs = [d for d in difs if not np.isnan(d)]
            comparacoes.append({"avaliador": av, "comparacao": f"{a} − {b}", "dif_media": float(np.mean(difs)),
                                "personas_a_favor": sum(d > 0 for d in difs), "personas_contra": sum(d < 0 for d in difs),
                                "n_personas": len(difs), "p_permutacao": _p_permutacao(difs)})
        for var in ("ajustado", "artigo"):     # a ordem do modelo acompanha a nota, dentro de cada persona?
            taus = []
            for p in personas:
                ks = [k for k in notas if k[0] == p]
                taus.append(kendall([-_num(chave[k][f"posicao_{var}"]) for k in ks], [notas[k]["nota"] for k in ks]))
            correl.append({"avaliador": av, "variante": var, "tau_medio": float(np.nanmean(taus))})
    concord = []
    nomes = [a for a in avaliacoes if a != "média dos avaliadores"]
    for i in range(len(nomes)):
        for j in range(i + 1, len(nomes)):
            na, nb = avaliacoes[nomes[i]], avaliacoes[nomes[j]]
            ks = sorted(set(na) & set(nb))
            a, b = [na[k]["nota"] for k in ks], [nb[k]["nota"] for k in ks]
            concord.append({"avaliadores": f"{nomes[i]} × {nomes[j]}", "n": len(ks),
                            "kappa_quadratico": _kappa_quadratico(a, b),
                            "iguais_pct": 100 * float(np.mean([x == y for x, y in zip(a, b)])),
                            "ate_1_ponto_pct": 100 * float(np.mean([abs(x - y) <= 1 for x, y in zip(a, b)]))})
    conhece = [{"avaliador": av, "conhece": c, "n": sum(v["conhece"] == c for v in notas.values())}
               for av, notas in avaliacoes.items() if av != "média dos avaliadores" for c in ("bem", "pouco", "nao")]
    gravar_csv(f"{c0['pasta']}/resumo_medias.csv", medias)
    gravar_csv(f"{c0['pasta']}/resumo_comparacoes.csv", comparacoes)
    gravar_csv(f"{c0['pasta']}/resumo_ordem.csv", correl)
    gravar_csv(f"{c0['pasta']}/resumo_concordancia.csv", concord)
    gravar_csv(f"{c0['pasta']}/resumo_conhece.csv", conhece)
    RESUMO[conj] = {"notas": True, "n_personas": len(personas), "n_itens": len(chave), "medias": medias,
                    "comparacoes": comparacoes, "ordem": correl, "concordancia": concord, "conhece": conhece}
    for c in comparacoes:
        print(f"{c0['titulo']} {c['avaliador']}: {c['comparacao']} = {c['dif_media']:+.2f} "
              f"({c['personas_a_favor']}/{c['n_personas']} personas; p = {c['p_permutacao']:.3f})")

    avs = list(avaliacoes)
    fig, ax = plt.subplots(figsize=(1.9 + 2.2 * len(avs), 3.8))
    larg = 0.26
    for gi, (g, rot) in enumerate(GRUPOS_E6):
        vals = [next(m["nota_media"] for m in medias if m["avaliador"] == av and m["grupo"] == rot) for av in avs]
        xs = np.arange(len(avs)) + (gi - 1) * (larg + 0.02)
        ax.bar(xs, vals, larg, color=CORES[gi], label=rot)
        for x, v in zip(xs, vals):
            ax.text(x, v + 0.05, fmt(v, 2), ha="center", fontsize=8, color=TINTA2)
    ax.set_xticks(np.arange(len(avs)), avs)
    ax.set_ylim(1, 5.3)
    ax.set_ylabel("nota média (1 a 5)")
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.1))
    ax.set_title(f"{c0['titulo']}: notas às cegas de {len(personas)} personas (avaliadores LLM)")
    salvar_fig(fig, c0["fig"])


# ---------------------------------------------------------------------------
# E7 — custo da hierarquia
# ---------------------------------------------------------------------------
def e7():
    destinos, perfis = carregar_banco(), todos_perfis()
    cfg_h, cfg_u = AJUSTADO, config(AJUSTADO, hierarquia=False)
    hier, unico = rodar(cfg_h, destinos, perfis), rodar(cfg_u, destinos, perfis)
    # Tempo "de livro" (enumerando todas as regras), numa amostra pequena
    amostra = [(d, p) for p in banco.carregar_perfis() for d in destinos[:20]]
    tempos_enum = {}
    for nome, cfg in (("hierarquia", cfg_h), ("unico", cfg_u)):
        m = Modelo(cfg)
        t0 = time.perf_counter()
        for d, p in amostra:
            m.avaliar(d, p, enumerar=True)
        tempos_enum[nome] = (time.perf_counter() - t0) / len(amostra)
    comp = comparar_execucoes(unico, hier)
    pares = [(x["score"], y["score"]) for p in unico["rankings"] for x in unico["rankings"][p]
             for y in hier["rankings"][p] if x["id"] == y["id"]]
    su, sh = np.array(pares).T
    linhas = [{"sistema": "único (hierarquia desligada)", "n_regras": unico["n_regras"],
               "ms_por_destino_enumerando": 1000 * tempos_enum["unico"],
               "ms_por_destino_convolucao": 1000 * unico["tempo"]},
              {"sistema": "hierárquico (ligada)", "n_regras": hier["n_regras"],
               "ms_por_destino_enumerando": 1000 * tempos_enum["hierarquia"],
               "ms_por_destino_convolucao": 1000 * hier["tempo"]}]
    gravar_csv("e7_hierarquia.csv", [{**ln, **comp} for ln in linhas])
    corr = float(np.corrcoef(su, sh)[0, 1]) if np.std(su) > 0 and np.std(sh) > 0 else float("nan")
    # Pares vetados pelo tipo (score 4 nos dois sistemas) empatam e inflam o τ e a correlação.
    vetado = (np.abs(su - 4) < 1e-6) & (np.abs(sh - 4) < 1e-6)
    a, b = su[~vetado], sh[~vetado]
    corr_sem = float(np.corrcoef(a, b)[0, 1]) if len(a) > 2 and np.std(a) > 0 and np.std(b) > 0 else float("nan")
    RESUMO["e7"] = {"linhas": linhas, **comp, "corr": corr, "pct_vetado": 100 * float(vetado.mean()),
                    "corr_sem_veto": corr_sem, "dif_media": float(np.mean(np.abs(su - sh))),
                    "media_unico": float(su.mean()), "media_hier": float(sh.mean()),
                    "n_perfis": len(perfis), "n_destinos": len(destinos), "n_amostra_tempo": len(amostra)}
    print(f"E7: {unico['n_regras']} x {hier['n_regras']} regras; 1º igual em {comp['mesmo_1o_pct']:.0f}%; "
          f"τ médio {comp['tau_medio']:.2f}")

    fig, ax = plt.subplots(figsize=(5.2, 4.6))
    ax.scatter(su, sh, s=14, color=CORES[0], alpha=0.5, edgecolor="none")
    lo, hi = min(su.min(), sh.min()) - 0.5, max(su.max(), sh.max()) + 0.5
    ax.plot([lo, hi], [lo, hi], color=TINTA2, lw=0.8, ls="--")
    ax.text(hi, hi, " y = x", fontsize=8, color=TINTA2, va="bottom", ha="right")
    ax.set_xlabel(f"score, sistema único ({unico['n_regras']} regras)")
    ax.set_ylabel(f"score, hierárquico ({hier['n_regras']} regras)")
    ax.set_title(f"E7: cada ponto é um par destino-perfil ({len(su)} pares)")
    salvar_fig(fig, "f6_e7_hierarquia.png")


# ---------------------------------------------------------------------------
# RESULTADOS.md (gerado a partir dos números)
# ---------------------------------------------------------------------------
def secao_e6(conj="e6"):
    c0 = CONJUNTOS_E6[conj]
    r = RESUMO.get(conj, {})
    if not r:
        return []
    if not r.get("notas"):
        return [f"**{c0['titulo']} (avaliação cega):** listas geradas em `resultados/{c0['pasta']}/` (fichas, planilha "
                f"e chave), ainda sem notas. Cada avaliador grava `resultados/{c0['pasta']}/notas_<avaliador>.csv`; "
                "depois, `python experimentos.py resumo_avaliacao`.", ""]
    avs = list(dict.fromkeys(m["avaliador"] for m in r["medias"]))
    nota = lambda av, g: next(m for m in r["medias"] if m["avaliador"] == av and m["grupo"] == g)   # noqa: E731
    comp = lambda av, c: next(x for x in r["comparacoes"] if x["avaliador"] == av and x["comparacao"] == c)  # noqa: E731
    tau = lambda av, v: next(x["tau_medio"] for x in r["ordem"] if x["avaliador"] == av and x["variante"] == v)  # noqa: E731
    if conj == "e6":
        quem = ("**Personas de ajuste** (`dados/perfis_teste.json`): as correções #80, #81, #84, #86 e #88 foram "
                "motivadas por erros vistos nelas, então o ganho do ajustado aqui está **inflado**. O número sem esse "
                "viés é o do E6-V, logo abaixo.")
    else:
        quem = ("**Personas de validação** (`dados/personas_validacao.json`, gravadas no commit 2f5f33b antes de o "
                "modelo rodar com elas; nada do modelo ou do banco foi ajustado com base nelas). **É o número para "
                "apresentar.**")
    L = [f"**{c0['titulo']} (avaliação cega por LLM):** para cada uma das {r['n_personas']} personas, uma lista "
         f"embaralhada com o top-5 do ajustado, o top-5 do artigo e 5 destinos sorteados ({r['n_itens']} itens; um "
         "destino nos dois tops aparece uma vez). O avaliador vê só a persona, o nome e a UF, e dá uma nota de 1 a 5. "
         + quem, "",
         "| Avaliador | Top-5 ajustado | Top-5 artigo | Sorteados | ajustado − sorteado | artigo − sorteado | ajustado − artigo |",
         "|---|---|---|---|---|---|---|"]
    for av in avs:
        cs = [comp(av, c) for c in ("ajustado − sorteado", "artigo − sorteado", "ajustado − artigo")]
        L += [f"| {av} | " + " | ".join(fmt(nota(av, g)["nota_media"], 2) for _, g in GRUPOS_E6) + " | "
              + " | ".join(f"{'+' if c['dif_media'] >= 0 else ''}{fmt(c['dif_media'], 2)} "
                           f"({c['personas_a_favor']}/{c['n_personas']}; p = {fmt(c['p_permutacao'], 3)})" for c in cs) + " |"]
    L += ["", "Nas diferenças: média por persona, quantas personas a favor e o p de um teste de permutação exato "
          f"(troca de sinal entre as personas). Com {r['n_personas']} personas, o menor p possível é "
          f"{fmt(2 / 2 ** r['n_personas'], 3)}.",
          "- **A ordem do modelo acompanha a nota?** τ-b de Kendall médio, dentro de cada persona, entre a posição "
          "no ranking e a nota: " + "; ".join(f"{av}: ajustado {fmt(tau(av, 'ajustado'), 2)}, artigo "
                                                 f"{fmt(tau(av, 'artigo'), 2)}" for av in avs) + "."]
    for c in r["concordancia"]:
        L += [f"- **Concordância entre avaliadores** ({c['avaliadores']}, {c['n']} itens): κ quadrático "
              f"{fmt(c['kappa_quadratico'], 2)}; nota igual em {fmt(c['iguais_pct'], 0)}% e diferença de até 1 ponto "
              f"em {fmt(c['ate_1_ponto_pct'], 0)}%."]
    conh = {}
    for c in r["conhece"]:
        conh.setdefault(c["avaliador"], {})[c["conhece"]] = c["n"]
    L += ["- **Quanto o avaliador conhece os destinos** (bem / pouco / não): " + "; ".join(
        f"{av}: {d.get('bem', 0)} / {d.get('pouco', 0)} / {d.get('nao', 0)}" for av, d in conh.items()) + "."]
    L += ["- **Cuidado:** o avaliador é um LLM, não uma pessoa. Parte das notas do banco também foi estimada por LLM, "
          "então a concordância pode sair inflada (o juiz e o banco podem compartilhar o mesmo viés). O juiz não "
          "vê os dados do banco nem os scores.", ""]
    return L


def escrever_resultados():
    b, r1 = RESUMO.get("banco", {}), RESUMO.get("e1")
    L = [f"# Resultados do modelo fuzzy", "",
         f"Gerado por `python experimentos.py` em {date.today().isoformat()}. "
         f"Banco usado: **{b.get('origem', '?')}**, com **{b.get('n_validos', '?')} destinos** nos rankings "
         f"({b.get('n_incompletos', 0)} incompletos, com algum dado imputado) e {b.get('n_excluidos', 0)} excluídos "
         f"(lista em `resultados/excluidos.csv`).", ""]
    if b.get("fixture"):
        L += ["> **ATENÇÃO:** o banco vivo ainda está vazio. Os números de E2 a E7 abaixo foram calculados com 3 "
              "destinos **fictícios** e só mostram que o código funciona. Com 3 destinos, o \"top-3 em comum\" é "
              "sempre 100% e o τ de Kendall tem só 3 pares. Rode de novo quando o banco crescer.", ""]
    n_pers = len(banco.carregar_perfis())
    L += [f"As {n_pers} personas de teste são **fictícias** (`dados/perfis_teste.json`), e os 100 perfis sorteados são sintéticos. "
          "Os valores do banco vivo são em parte **estimativas** (ver `metodo` e `confianca` em cada atributo). "
          "Nada aqui é uma verdade sobre os destinos: é o comportamento do modelo com esses dados.", ""]

    L += ["## O que vale para o artigo", ""]
    if r1:
        L += [f"- **E1 (replicação):** com as mesmas entradas publicadas, nossa variante \"artigo\" reproduz o modelo "
              f"M1 da versão anterior em **{r1['bate']} de {r1['n']} casos** (±0,05). Isso testa o nosso código, não o "
              f"artigo: as 1215 regras **não são publicadas**, e as nossas são **inferidas** (soma dos pesos em 5 faixas).",
              f"- Contra os scores **publicados**: RMSE = {fmt(r1['rmse_artigo'], 2)} ponto, cerca de {fmt(100 * r1['rmse_artigo'] / 20, 0)}% da escala "
              f"(escala de 0 a 20). Concordância da ordem com a do artigo (τ-b de Kendall, que trata empates): "
              f"experimento 1 = {fmt(r1['ordem'][1][0], 2)}, com {r1['ordem'][1][1]} par(es) empatado(s) no nosso "
              f"modelo; experimento 2 = {fmt(r1['ordem'][2][0], 2)}, com {r1['ordem'][2][1]} par(es) empatado(s). "
              "Nosso modelo dá muitos valores redondos (12, 14, 16): com essas entradas inteiras, as regras mais "
              "fortes disparam com força 1, e o centróide cai sempre nos mesmos pontos.",
              "- **Contradição do artigo:** Bandarban tem a mesma entrada nos dois experimentos e recebeu 11,54 e 9,47. "
              "Nenhum sistema determinístico produz os dois números; nós damos 14,00 nos dois. Não tentamos corrigir.", "",
              "| Caso | Artigo | Nosso |", "|---|---|---|"]
        L += [f"| E{ln['experimento']} {ln['local']} | {fmt(ln['score_artigo'], 2)} | {fmt(ln['nosso'], 2)} |" for ln in r1["linhas"]]
        L += [""]

    L += ["## O que vale para nossa leitura dele", ""]
    if "e3" in RESUMO:
        r = RESUMO["e3"]
        L += [f"**E3:** cada alteração do grupo ligada sozinha, comparada com a variante \"artigo\" "
              f"({r['n_perfis']} perfis: {n_pers} personas + 100 sorteados; {r['n_destinos']} destinos). "
              "Mede **quanto** cada chave muda o ranking, não se ela o melhora: não há gabarito "
              "(quem responde isso é a avaliação cega do E6, logo abaixo).", "",
              "| Variante | Regras | Mesmo 1º lugar | Top-3 em comum | τ médio | Empates |", "|---|---|---|---|---|---|"]
        L += [f"| {ln['variante']} | {ln['n_regras']} | {fmt(ln['mesmo_1o_pct'], 0)}% | {fmt(ln['top3_pct'], 0)}% | "
              f"{fmt(ln['tau_medio'], 2)} | {ln['empates']} |" for ln in r["linhas"]]
        L += ["", "\"Empates\" = pares vizinhos no ranking com o mesmo score (até a 3ª casa), somados em todos os "
              "perfis; foram resolvidos pela maior confiança média e, depois, pela ordem alfabética."]
        if "tipo_veto" in CHAVES:
            L += ["Com os vetos (`tipo_veto` e `luxo_veto`), os destinos vetados caem todos no score 4 e empatam: por isso os empates "
                  "sobem, e o τ passa a comparar também a ordem desse bloco, que só o desempate define. O 1º lugar e "
                  "o top-3 são as medidas mais limpas."]
        L += [""]

    L += secao_e6("e6") + secao_e6("e6v")
    L += ["## O que depende do banco", ""]
    r2 = RESUMO.get("e2", {})
    if r2.get("n_comuns", 0) >= 2:
        L += [f"- **E2 (banco manual × banco vivo):** mesmo modelo (ajustado, sem clima), mesmos "
              f"{r2['n_comuns']} destinos e as {n_pers} personas. Mesmo 1º lugar em **{r2['mesmo_1o']} de "
              f"{r2['n_perfis']}** perfis; top-3 em comum {fmt(r2['top3_pct'], 0)}%; τ médio {fmt(r2['tau_medio'], 2)}.",
              "  Atributos com maior diferença média (|vivo − inventado|, pontos de 0 a 10): "
              + "; ".join(f"{a} {fmt(v)}" for a, v in r2["media_atr_notas"]) + ".",
              "  Custos (diferença média em %): " + "; ".join(f"{a} {fmt(v, 0)}%" for a, v in r2["media_atr_custos"]) + ".",
              "  Maiores diferenças individuais: " + "; ".join(
                  f"{d['destino']} / {d['atributo']}: {fmt(d['manual'])} → {fmt(d['vivo'])}" for d in r2["top_notas"]) + ".",
              "  Lista completa em `resultados/e2_diferencas_atributos.csv`."]
    else:
        L += [f"- **E2 (banco manual × banco vivo):** ainda não há destinos presentes nos dois bancos "
              f"({r2.get('n_comuns', 0)} em comum). É o resultado central (o efeito do banco, o ponto fraco do "
              "artigo) e precisa ser rodado de novo quando a coleta cobrir os 20 destinos do protótipo."]
    if "e4" in RESUMO:
        r = RESUMO["e4"]
        lin = r["linhas"]
        L += [f"- **E4 (incerteza):** ligar a chave `incerteza` (com as outras {len(CHAVES) - 1} ligadas) mantém o mesmo 1º lugar em "
              f"{fmt(r['mesmo_1o_pct'], 0)}% dos perfis (τ médio {fmt(r['tau_medio'], 2)}); o score muda em média "
              f"{fmt(r['dscore_abs'], 2)} ponto. Correlação entre a confiança média do destino e a variação do score: "
              f"{fmt(r['corr'], 2)}.",
              f"  Mais sobe: {lin[0]['destino']} ({fmt(lin[0]['posicoes_ganhas_media'], 2)} posição em média, "
              f"confiança {fmt(lin[0]['confianca_media'], 2)}). Mais desce: {lin[-1]['destino']} "
              f"({fmt(lin[-1]['posicoes_ganhas_media'], 2)}, confiança {fmt(lin[-1]['confianca_media'], 2)}).",
              f"  Variação média do score (com − sem): {fmt(r['dscore_medio'], 2)}. Mecanismo esperado: um dado incerto "
              "vira um número fuzzy largo, que \"encosta\" em termos vizinhos; mais regras disparam e o centróide vai "
              f"para o meio da escala (10). Sem a incerteza, {fmt(r['pct_acima_meio'], 0)}% dos scores ficam acima "
              "de 10; para esses, o esperado é que a incerteza baixe mais o score dos destinos de menor confiança "
              + ("(não há destinos suficientes para medir)." if np.isnan(r["corr"]) else
                 "(aqui a correlação é praticamente nula: o efeito esperado não aparece)." if abs(r["corr"]) < 0.1 else
                 "(é o que se vê aqui: correlação positiva)." if r["corr"] > 0 else
                 "(aqui isso NÃO aparece: a correlação não é positiva).")]
    r5 = RESUMO.get("e5", {})
    if r5.get("n_snapshots", 0) >= 2:
        L += [f"- **E5 (banco ao longo do tempo):** {r5['antes']} → {r5['depois']}: {r5['novos']} destinos novos, "
              f"{r5['removidos']} removidos, {r5['atributos_mudados']} valores alterados nos {r5['comuns']} comuns. "
              f"Mesmo 1º lugar em {fmt(r5.get('mesmo_1o_pct'), 0)}% dos perfis."]
    else:
        L += [f"- **E5 (banco ao longo do tempo):** há {r5.get('n_snapshots', 0)} snapshot(s); são precisos 2."]
    L += [""]

    L += ["## O custo da hierarquia", ""]
    if "e7" in RESUMO:
        r = RESUMO["e7"]
        L += [f"**E7:** modelo ajustado com as outras 5 chaves iguais; {r['n_perfis']} perfis × {r['n_destinos']} destinos.", "",
              "| Sistema | Regras | ms/destino (enumerando as regras) | ms/destino (convolução max-min) |",
              "|---|---|---|---|"]
        L += [f"| {ln['sistema']} | {ln['n_regras']} | {fmt(ln['ms_por_destino_enumerando'], 2)} | "
              f"{fmt(ln['ms_por_destino_convolucao'], 2)} |" for ln in r["linhas"]]
        L += ["", f"- Mesmo 1º lugar: **{fmt(r['mesmo_1o_pct'], 0)}%** dos perfis; top-3 em comum: "
              f"**{fmt(r['top3_pct'], 0)}%**; τ de Kendall médio: **{fmt(r['tau_medio'], 2)}**.",
              f"- Os scores não são iguais: diferença média de {fmt(r['dif_media'], 2)} ponto (média "
              f"{fmt(r['media_unico'], 2)} no único × {fmt(r['media_hier'], 2)} no hierárquico; correlação "
              f"{fmt(r['corr'], 2)}). Por isso o que se compara é a **ordem**."]
        if r.get("pct_vetado", 0) > 0:
            L += [f"- **Cuidado com o τ e a correlação:** {fmt(r['pct_vetado'], 0)}% dos pares destino-perfil caem no "
                  "veto (score 4 nos dois sistemas). Eles empatam e ficam na mesma ordem no fim dos dois "
                  "rankings, o que infla o τ e a correlação; sem esses pares, a correlação é "
                  f"{fmt(r['corr_sem_veto'], 2)}. Compare pelo 1º lugar e pelo top-3."]
        L += [
              f"- O tempo \"enumerando\" é o de um motor Mamdani comum, que percorre todas as regras (amostra de "
              f"{r['n_amostra_tempo']} pares). Com a convolução max-min, o sistema único também fica rápido: o "
              f"ganho da hierarquia é **legibilidade** ({r['linhas'][1]['n_regras']} regras que dá para ler e explicar), não velocidade.",
              "- **O que se perde:** só há interação entre variáveis do mesmo grupo (não dá para escrever "
              "\"segurança baixa E orçamento folgado…\"); o agrupamento foi escolha do grupo; e cada etapa "
              "intermediária resume a informação em 3 níveis, além de o centróide nunca chegar às pontas da escala.", ""]

    L += ["## Limitações", "",
          "- As regras do artigo são **inferidas**; a replicação mostra que reproduzimos o nosso modelo anterior, "
          "não os números publicados.",
          f"- Personas **fictícias** ({n_pers} de ajuste e 8 de validação) e perfis **sintéticos** (100). A avaliação "
          "do E6 e do E6-V é feita por **LLM**, não por pessoas; ainda não há avaliação humana.",
          "- Parte dos valores do banco vivo é **estimada** por LLM, seguindo rubricas; as conversões "
          "(log das hospedagens, 300 km do aeroporto, homicídios/10) são escolhas nossas, documentadas no README.",
          "- Dado ausente vira a mediana do banco, com confiança 0; destinos com mais de 2 atributos imputados saem "
          "dos rankings.",
          "- Custo em dólar com câmbio fixo (R$ 5,50) na variante artigo; temporada sim/não.",
          "- O E3 mede quanto as alterações mudam o ranking; se elas o melhoram, só o E6-V responde sem o viés do "
          "ajuste, e com um juiz LLM.", ""]
    (PASTA / "RESULTADOS.md").write_text("\n".join(L), encoding="utf-8")
    (RES / "resumo.json").write_text(json.dumps(RESUMO, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


EXPERIMENTOS = {"e1": e1, "e2": e2, "e3": e3, "e4": e4, "e5": e5, "e6": e6, "e6v": e6v, "e7": e7}

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")    # console do Windows
    args =[a for a in sys.argv[1:] if not a.startswith("--")]
    if "resumo_avaliacao" in args:
        resumo_avaliacao("e6")
        resumo_avaliacao("e6v")
        sys.exit(0)
    carregar_banco(forcar_fixture="--fixture" in sys.argv)
    escolhidos = args or list(EXPERIMENTOS)
    if not args:
        figura_pertinencias()
    for nome in escolhidos:
        EXPERIMENTOS[nome]()
    if not args:
        escrever_resultados()
        print("RESULTADOS.md atualizado.")
