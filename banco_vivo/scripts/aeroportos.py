"""Distância (linha reta) ao aeroporto com voos comerciais regulares mais próximo.

Uso:  python scripts/aeroportos.py [--ids ...] [--meses 12] [--min-partidas 52] [--sessao coleta-01]

Fontes (ANAC, dados abertos):
- Voo Regular Ativo (VRA), mensal: voos regulares previstos e realizados por aeródromo.
  Para cada um dos últimos N meses publicados, o script baixa o CSV uma vez, conta as partidas
  REALIZADAS de voos de passageiros (Código Tipo Linha N, I, R, H — exclui cargueiros e postais)
  por aeródromo de origem e guarda só o resumo em brutos/aeroportos/vra_resumo_AAAA_MM.json.
- Lista de aeródromos públicos (coordenadas decimais LATGEOPOINT/LONGEOPOINT).
Aeroporto "com voos regulares" = ao menos --min-partidas partidas realizadas no período
(padrão 52 em 12 meses, cerca de uma por semana). Lista gerada em
brutos/aeroportos/aeroportos_regulares.csv. Distância: haversine, raio terrestre 6371 km.
"""
import argparse
import csv
import io
import json
import math
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import (PASTA_BRUTOS, PASTA_DESTINOS, fonte, gravar_destino, http_get,  # noqa: E402
                   ler_destino, registro)

ANAC = "https://sistemas.anac.gov.br/dadosabertos"
VRA = ANAC + "/Voos%20e%20opera%C3%A7%C3%B5es%20a%C3%A9reas/Voo%20Regular%20Ativo%20%28VRA%29"
LISTA = ANAC + "/Aerodromos/Aer%C3%B3dromos%20P%C3%BAblicos/Lista%20de%20aer%C3%B3dromos%20p%C3%BAblicos/AerodromosPublicos.csv"
MESES = ["Janeiro", "Fevereiro", "Mar%C3%A7o", "Abril", "Maio", "Junho", "Julho", "Agosto",
         "Setembro", "Outubro", "Novembro", "Dezembro"]
PASSAGEIROS = {"N", "I", "R", "H"}
PASTA = PASTA_BRUTOS / "aeroportos"


def resumo_mes(ano, mes):
    """{ICAO: partidas realizadas} ou None se o mês não foi publicado."""
    arq = PASTA / f"vra_resumo_{ano}_{mes:02d}.json"
    if arq.exists():
        return json.loads(arq.read_text(encoding="utf-8"))
    url = f"{VRA}/{ano}/{mes:02d}%20-%20{MESES[mes - 1]}/VRA_{ano}{mes}.csv"
    tmp = f"aeroportos/_tmp_vra_{ano}_{mes:02d}.csv"
    try:
        bruto = http_get(url, tmp, pausa=2, timeout=600)
    except Exception:  # noqa: BLE001  (mês não publicado: 404)
        return None
    finally:
        pass
    texto = bruto.decode("utf-8-sig", errors="replace").splitlines()
    linhas = csv.reader(io.StringIO("\n".join(texto[1:])), delimiter=";")
    cab = next(linhas)
    i_tipo, i_orig, i_sit = 3, 4, 10
    assert "Tipo Linha" in cab[i_tipo] and "Origem" in cab[i_orig] and "Situa" in cab[i_sit], cab
    cont = {}
    for r in linhas:
        if len(r) > i_sit and r[i_sit] == "REALIZADO" and r[i_tipo] in PASSAGEIROS:
            cont[r[i_orig]] = cont.get(r[i_orig], 0) + 1
    res = {"_fonte": url, "_atualizado": texto[0].strip(), "partidas": cont}
    arq.write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding="utf-8")
    (PASTA_BRUTOS / tmp).unlink(missing_ok=True)   # guarda só o resumo
    return res


def ultimos_meses(n):
    hoje = date.today()
    ano, mes = hoje.year, hoje.month
    out = []
    for _ in range(n + 6):  # tolera atraso de publicação de até 6 meses
        if len(out) == n:
            break
        r = resumo_mes(ano, mes)
        if r is not None:
            out.append(((ano, mes), r))
        mes -= 1
        if mes == 0:
            ano, mes = ano - 1, 12
    return out


def aeroportos_regulares(n_meses, minimo):
    meses = ultimos_meses(n_meses)
    total = {}
    for _, r in meses:
        for icao, c in r["partidas"].items():
            total[icao] = total.get(icao, 0) + c
    lista = http_get(LISTA, "aeroportos/AerodromosPublicos.csv").decode("latin1").splitlines()
    rd = csv.reader(io.StringIO("\n".join(lista[1:])), delimiter=";")
    cab = next(rd)
    idx = {c: i for i, c in enumerate(cab)}
    coords = {}
    for r in rd:
        try:
            coords[r[0]] = (float(r[idx["LATGEOPOINT"]].replace(",", ".")), float(r[idx["LONGEOPOINT"]].replace(",", ".")),
                            r[idx["Nome"]], r[idx["Município"]], r[idx["UF"]])
        except (ValueError, IndexError):
            continue
    regulares, sem_coord = [], []
    for icao, c in sorted(total.items(), key=lambda x: -x[1]):
        if c < minimo or not icao.startswith("S"):
            continue
        if icao in coords:
            lat, lon, nome, mun, uf = coords[icao]
            regulares.append(dict(icao=icao, nome=nome, municipio=mun, uf=uf, lat=lat, lon=lon, partidas=c))
        else:
            sem_coord.append(icao)
    periodo = f"{min(m for m, _ in meses)[0]}-{min(m for m, _ in meses)[1]:02d} a {max(m for m, _ in meses)[0]}-{max(m for m, _ in meses)[1]:02d}"
    with open(PASTA / "aeroportos_regulares.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["icao", "nome", "municipio", "uf", "lat", "lon", "partidas"])
        w.writeheader()
        w.writerows(regulares)
    print(f"{len(regulares)} aeroportos com >= {minimo} partidas regulares de passageiros ({periodo}, {len(meses)} meses)")
    if sem_coord:
        print(f"  sem coordenadas na lista de aeródromos públicos (ignorados): {sem_coord}")
    return regulares, periodo, lista[0].strip()


def haversine(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(a))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--meses", type=int, default=12)
    ap.add_argument("--min-partidas", type=int, default=52)
    ap.add_argument("--sessao", default="coleta-01")
    a = ap.parse_args()
    regulares, periodo, atualizado = aeroportos_regulares(a.meses, a.min_partidas)
    fontes = [fonte(VRA + "/", f"ANAC — Voo Regular Ativo (VRA), {periodo}"),
              fonte(LISTA, f"ANAC — Lista de aeródromos públicos ({atualizado})")]
    ids = a.ids or [p.stem for p in sorted(PASTA_DESTINOS.glob("*.json"))]
    for i in ids:
        d = ler_destino(i)
        if not d or not d.get("coordenadas"):
            print(f"{i}: sem coordenadas, pulado")
            continue
        lat, lon = d["coordenadas"]["lat"], d["coordenadas"]["lon"]
        dist, ap_ = min(((haversine(lat, lon, x["lat"], x["lon"]), x) for x in regulares), key=lambda t: t[0])
        ev = (f"{ap_['nome']} ({ap_['icao']}, {ap_['municipio'].title()}-{ap_['uf']}), {ap_['partidas']} partidas regulares "
              f"de passageiros realizadas em {periodo}. Linha reta (haversine) a partir de {lat}, {lon}.")
        d["atributos"]["transporte.aeroporto_km"] = registro(round(dist, 1), "km", "medido_api", 0.9, fontes, ev, a.sessao)
        gravar_destino(d)
        print(f"{i}: {dist:.1f} km até {ap_['icao']} {ap_['nome']}")


if __name__ == "__main__":
    main()
