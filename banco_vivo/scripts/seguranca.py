"""Taxa de homicídios por 100 mil habitantes do município base (Atlas da Violência via Ipeadata).

Uso:  python scripts/seguranca.py [--ids ...] [--sessao coleta-01] [--forcar]

Fonte: séries do Atlas da Violência publicadas no Ipeadata (API OData v4):
  AVIOL12_THOMIC  taxa de homicídios por 100 mil hab. (Ipea, a partir do SIM/DATASUS)
  AVIOL12_HOMIC   número de homicídios (SIM/DATASUS)
São homicídios REGISTRADOS (agressões + intervenção legal). O Atlas impresso de 2026 também traz
"homicídios estimados" (que redistribuem mortes de causa indeterminada), mas essa tabela não tem
acesso por script; por isso a confiança é 0,85.

A série de TAXAS do Ipeadata tem erros pontuais (ex.: Florianópolis 2020 = 0,19 com 58 homicídios),
então a taxa é CALCULADA: número de homicídios (AVIOL12_HOMIC) / população do IBGE do mesmo ano
(Censo 2022, tabela 4709; demais anos, estimativas da tabela 6579) x 100 mil. A taxa publicada é
usada só para conferência (divergência anotada em 'evidencia').

Grava:
  seguranca.taxa_homicidios        taxa do ano mais recente com dado municipal
  extra.taxa_homicidios_media_3a   homicídios dos 3 anos mais recentes / soma das populações x 100 mil,
                                   mais estável em municípios pequenos
Cache: o download completo (~135 MB) é reduzido a brutos/seguranca/ipeadata_municipios.csv
(municípios, desde 2010) e descartado.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import (PASTA_BRUTOS, PASTA_DESTINOS, ausente, fonte, gravar_destino, http_get, ler_destino,
                   nome_cache, registro)  # noqa: E402

API = "http://www.ipeadata.gov.br/api/odata4/ValoresSerie(SERCODIGO='{}')"
SERIES = ["AVIOL12_THOMIC", "AVIOL12_HOMIC"]
COMPACTO = PASTA_BRUTOS / "seguranca" / "ipeadata_municipios.csv"


def tabela(forcar=False):
    """{(código, ano): {'taxa': x, 'homic': n}}"""
    if forcar or not COMPACTO.exists():
        linhas = {}
        for s in SERIES:
            tmp = f"seguranca/ipeadata_{s}.json"
            dados = json.loads(http_get(API.format(s), tmp, pausa=2, timeout=600, forcar=forcar))["value"]
            for v in dados:
                if v["NIVNOME"] != "Municípios" or v["VALVALOR"] is None or int(v["VALDATA"][:4]) < 2010:
                    continue
                linhas.setdefault((v["TERCODIGO"], int(v["VALDATA"][:4])), {})[s] = v["VALVALOR"]
            (PASTA_BRUTOS / tmp).unlink(missing_ok=True)
        with open(COMPACTO, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["codigo_ibge", "ano", "taxa_homicidios", "homicidios"])
            for (cod, ano), x in sorted(linhas.items()):
                w.writerow([cod, ano, x.get("AVIOL12_THOMIC", ""), x.get("AVIOL12_HOMIC", "")])
    out = {}
    with open(COMPACTO, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            out[(r["codigo_ibge"], int(r["ano"]))] = {
                "taxa": float(r["taxa_homicidios"]) if r["taxa_homicidios"] else None,
                "homic": float(r["homicidios"]) if r["homicidios"] else None}
    return out


POP_TAB = {2022: (4709, 93)}          # Censo 2022; demais anos: estimativas (6579, 9324)


def populacao_ano(codigos, ano, forcar=False):
    """{código: habitantes} do IBGE para o ano (Censo 2022 ou estimativa anual)."""
    tab, var = POP_TAB.get(ano, (6579, 9324))
    out = {}
    cods = sorted(codigos)
    for k in range(0, len(cods), 100):
        lote = cods[k:k + 100]
        url = (f"https://servicodados.ibge.gov.br/api/v3/agregados/{tab}/periodos/{ano}/variaveis/{var}"
               f"?localidades=N6%5B{','.join(lote)}%5D")
        bruto = http_get(url, f"ibge/pop_{tab}_{ano}_{nome_cache(','.join(lote))}", forcar=forcar)
        try:
            for s_ in json.loads(bruto)[0]["resultados"][0]["series"]:
                v = s_["serie"].get(str(ano))
                if v and v.isdigit():
                    out[s_["localidade"]["id"]] = int(v)
        except (IndexError, KeyError, json.JSONDecodeError):
            pass
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--sessao", default="coleta-01")
    ap.add_argument("--forcar", action="store_true")
    a = ap.parse_args()
    t = tabela(a.forcar)
    f = [fonte(API.format("AVIOL12_HOMIC"), "Ipeadata — Atlas da Violência: número de homicídios (AVIOL12_HOMIC, SIM/DATASUS)"),
         fonte("https://servicodados.ibge.gov.br/api/v3/agregados/4709", "IBGE — população (Censo 2022, tabela 4709; estimativas, tabela 6579)"),
         fonte(API.format("AVIOL12_THOMIC"), "Ipeadata — Atlas da Violência: taxa de homicídios (AVIOL12_THOMIC), para conferência")]
    ids = a.ids or [p.stem for p in sorted(PASTA_DESTINOS.glob("*.json"))]
    destinos = [d for d in (ler_destino(i) for i in ids) if d]
    bases = {d["municipio_base_ibge"] for d in destinos}
    anos_dados = sorted({ano for (c, ano), x in t.items() if c in bases and x["homic"] is not None}, reverse=True)[:3]
    pops = {ano: populacao_ano(bases, ano, a.forcar) for ano in anos_dados}
    for d in destinos:
        i, cod = d["id"], d["municipio_base_ibge"]
        sufixo = (" Destino é parte do município (ou região com vários): taxa do município base inteiro."
                  if d["tipo_destino"] == "regiao" else "")
        calc = {}
        for ano in anos_dados:
            x = t.get((cod, ano))
            if x and x["homic"] is not None and pops[ano].get(cod):
                calc[ano] = (x["homic"], pops[ano][cod], x["homic"] / pops[ano][cod] * 1e5, x["taxa"])
        if not calc:
            d["atributos"]["seguranca.taxa_homicidios"] = ausente(
                f"Município {cod} sem número de homicídios no Ipeadata ou sem população no IBGE para {anos_dados}.", a.sessao)
            gravar_destino(d)
            print(f"{i}: sem dado")
            continue
        ult = max(calc)
        hom, pop, taxa, publicada = calc[ult]
        ev = (f"Ano {ult}: {hom:.0f} homicídios registrados (SIM) / {pop} hab. (IBGE) = {taxa:.2f} por 100 mil.")
        if publicada is not None and abs(publicada - taxa) > max(0.5, 0.05 * taxa):
            ev += f" A taxa publicada no Ipeadata ({publicada:.2f}) diverge; usado o cálculo."
        d["atributos"]["seguranca.taxa_homicidios"] = registro(round(taxa, 2), "por_100mil_hab", "oficial", 0.85,
                                                               f, ev + sufixo, a.sessao)
        media = None
        if len(calc) == 3:
            media = sum(c[0] for c in calc.values()) / sum(c[1] for c in calc.values()) * 1e5
            d["atributos"]["extra.taxa_homicidios_media_3a"] = registro(
                round(media, 2), "por_100mil_hab", "oficial", 0.85, f,
                f"Anos {min(calc)}–{max(calc)}: {sum(c[0] for c in calc.values()):.0f} homicídios registrados / "
                f"soma das populações IBGE dos 3 anos x 100 mil." + sufixo, a.sessao)
        gravar_destino(d)
        print(f"{i}: {taxa:.2f} ({ult}; publicada {publicada})" + (f"; média 3 anos {media:.2f}" if media is not None else ""))


if __name__ == "__main__":
    main()
