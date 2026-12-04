"""Clima mensal médio (chuva e temperatura) pela API histórica do Open-Meteo.

Uso:  python scripts/clima.py [--ids ...] [--inicio 2015] [--fim 2024] [--sessao coleta-01]

Para cada destino com coordenadas: baixa a série diária (precipitation_sum, temperature_2m_mean)
do período, soma a chuva por mês de cada ano e tira a média entre os anos; a temperatura é a média
das médias diárias de cada mês. Grava clima.chuva_mm_mensal e clima.temp_media_mensal.
O Open-Meteo Historical usa reanálise (ERA5/ERA5-Land): é uma grade de ~9–25 km, não uma
estação. Em litoral e serra pode haver viés; por isso a confiança é 0,85, não 1.
"""
import argparse
import json
import sys
import urllib.parse
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import PASTA_DESTINOS, fonte, gravar_destino, http_get, ler_destino, registro  # noqa: E402

URL = "https://archive-api.open-meteo.com/v1/archive"


def medias_mensais(lat, lon, ini, fim, forcar=False):
    params = {"latitude": lat, "longitude": lon, "start_date": f"{ini}-01-01", "end_date": f"{fim}-12-31",
              "daily": "precipitation_sum,temperature_2m_mean", "timezone": "America/Sao_Paulo"}
    bruto = http_get(URL + "?" + urllib.parse.urlencode(params),
                     f"clima/{lat:.4f}_{lon:.4f}_{ini}_{fim}.json", pausa=3, forcar=forcar)
    d = json.loads(bruto)["daily"]
    chuva = defaultdict(float)          # (ano, mês) -> mm
    temp = defaultdict(list)            # mês -> temperaturas diárias
    faltas = 0
    for dia, p, t in zip(d["time"], d["precipitation_sum"], d["temperature_2m_mean"]):
        ano, mes = int(dia[:4]), int(dia[5:7])
        if p is None or t is None:
            faltas += 1
            continue
        chuva[(ano, mes)] += p
        temp[mes].append(t)
    anos = fim - ini + 1
    ch = [round(sum(chuva[(a, m)] for a in range(ini, fim + 1)) / anos, 1) for m in range(1, 13)]
    tm = [round(sum(temp[m]) / len(temp[m]), 1) for m in range(1, 13)]
    return ch, tm, faltas, d.get("time", [None])[0], json.loads(bruto).get("elevation")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--inicio", type=int, default=2015)
    ap.add_argument("--fim", type=int, default=2024)
    ap.add_argument("--sessao", default="coleta-01")
    ap.add_argument("--forcar", action="store_true")
    a = ap.parse_args()
    ids = a.ids or [p.stem for p in sorted(PASTA_DESTINOS.glob("*.json"))]
    for i in ids:
        d = ler_destino(i)
        if not d or not d.get("coordenadas"):
            print(f"{i}: sem coordenadas, pulado")
            continue
        lat, lon = d["coordenadas"]["lat"], d["coordenadas"]["lon"]
        try:
            ch, tm, faltas, _, elev = medias_mensais(lat, lon, a.inicio, a.fim, a.forcar)
        except Exception as e:  # noqa: BLE001
            print(f"{i}: falha no Open-Meteo ({e})")
            continue
        url = URL + f"?latitude={lat}&longitude={lon}&start_date={a.inicio}-01-01&end_date={a.fim}-12-31"
        f = [fonte(url, "Open-Meteo Historical Weather API (reanálise ERA5)")]
        base = (f"Média mensal {a.inicio}–{a.fim} ({a.fim - a.inicio + 1} anos) no ponto {lat}, {lon}"
                f" (célula com elevação {elev} m); {faltas} dias sem dado.")
        d["atributos"]["clima.chuva_mm_mensal"] = registro(
            ch, "mm_mes_jan_dez", "medido_api", 0.85, f,
            base + " Soma diária por mês, média entre os anos. Reanálise, não estação.", a.sessao)
        d["atributos"]["clima.temp_media_mensal"] = registro(
            tm, "graus_C_jan_dez", "medido_api", 0.85, f,
            base + " Média de temperature_2m_mean diária. Reanálise, não estação.", a.sessao)
        gravar_destino(d)
        print(f"{i}: chuva anual {sum(ch):.0f} mm, temp {min(tm)}–{max(tm)} °C")


if __name__ == "__main__":
    main()
