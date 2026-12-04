"""Chuva normal do INMET (Normais Climatológicas 1991–2020) como conferência do Open-Meteo.

Uso:  python scripts/inmet.py [--ids ...] [--raio-km 20] [--sessao coleta-02] [--forcar]

Motivo: na coleta-02, a chuva do Open-Meteo (reanálise ERA5, 2015–2024) ficou 33% abaixo da normal
do INMET em Salvador e 12% abaixo em Florianópolis. O atributo do catálogo continua sendo o do
Open-Meteo (`clima.chuva_mm_mensal`, igual para todos os destinos); este script grava, quando há
estação convencional do INMET perto, um atributo EXTRA para o grupo comparar e decidir:

  extra.chuva_normal_inmet_mm_mensal   12 valores (mm/mês, jan→dez), metodo 'oficial'

Fontes (portal do INMET, sem login):
  Normal-Climatologica-PREC.xlsx      precipitação acumulada mensal, 1991–2020, por estação
  Normal-Climatologica-ESTAÇÕES.xlsx  código, nome, UF, latitude, longitude, altitude
Escolha da estação: a mais próxima das coordenadas do destino (haversine) que tenha os 12 meses
preenchidos, até --raio-km. A estação mede um ponto; em relevo acidentado ela pode não
representar a cidade (ver EXCLUIR). A evidência traz estação, distância, altitude, total anual e a
diferença para o Open-Meteo.
Destinos sem estação no raio não recebem o atributo (o script só informa no terminal).
"""
import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import PASTA_BRUTOS, PASTA_DESTINOS, fonte, gravar_destino, http_get, ler_destino, registro  # noqa: E402

BASE = "https://portal.inmet.gov.br/uploads/normais/"
URL_PREC = BASE + "Normal-Climatologica-PREC.xlsx"
URL_EST = BASE + "Normal-Climatologica-ESTA%C3%87%C3%95ES.xlsx"
CACHE_PREC = "inmet/Normal-Climatologica-PREC_1991-2020.xlsx"
CACHE_EST = "inmet/Normal-Climatologica-ESTACOES_1991-2020.xlsx"
ATRIB = "extra.chuva_normal_inmet_mm_mensal"

# Estações próximas que não representam o destino (decisão de método do grupo).
EXCLUIR = {
    "RJ-rio-de-janeiro": {"83007": "Alto da Boa Vista, 366 m, dentro da Floresta da Tijuca: chove ~2x a cidade"},
}


def _planilha(url, cache, forcar):
    import io
    import openpyxl
    bruto = http_get(url, cache, pausa=2, forcar=forcar)
    return list(openpyxl.load_workbook(io.BytesIO(bruto), read_only=True).active.iter_rows(values_only=True))


def carregar(forcar=False):
    est = {}
    for row in _planilha(URL_EST, CACHE_EST, forcar):
        if row and isinstance(row[1], int) and isinstance(row[4], (int, float)):
            est[str(row[1])] = {"nome": row[2], "uf": row[3], "lat": float(row[4]), "lon": float(row[5]),
                                "alt": row[6]}
    prec = {}
    for row in _planilha(URL_PREC, CACHE_PREC, forcar):
        if row and isinstance(row[0], int):
            meses = row[3:15]
            if all(isinstance(v, (int, float)) for v in meses):
                prec[str(row[0])] = [round(float(v), 1) for v in meses]
    return est, prec


def haversine(a, b, c, d):
    p1, p2, dl = math.radians(a), math.radians(c), math.radians(d - b)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--raio-km", type=float, default=20)
    ap.add_argument("--sessao", default="coleta-02")
    ap.add_argument("--forcar", action="store_true")
    a = ap.parse_args()
    est, prec = carregar(a.forcar)
    ids = a.ids or [p.stem for p in sorted(PASTA_DESTINOS.glob("*.json"))]
    for i in ids:
        d = ler_destino(i)
        if not d or not d.get("coordenadas"):
            print(f"{i}: sem coordenadas, pulado")
            continue
        lat, lon = d["coordenadas"]["lat"], d["coordenadas"]["lon"]
        excl = EXCLUIR.get(i, {})
        cand = sorted((haversine(lat, lon, e["lat"], e["lon"]), c) for c, e in est.items()
                      if c in prec and c not in excl)
        if not cand or cand[0][0] > a.raio_km:
            print(f"{i}: nenhuma estação com normal completa em {a.raio_km:.0f} km"
                  + (f" (mais próxima a {cand[0][0]:.0f} km)" if cand else ""))
            continue
        km, cod = cand[0]
        e, mm = est[cod], prec[cod]
        anual = round(sum(mm))
        om = (d["atributos"].get("clima.chuva_mm_mensal") or {}).get("valor")
        comp = f"; Open-Meteo 2015–2024 = {round(sum(om))} mm ({(sum(om) / anual - 1) * 100:+.0f}%)" if om else ""
        nota_excl = f" Excluída: {'; '.join(f'{k} ({v})' for k, v in excl.items())}." if excl else ""
        ev = (f"Normal INMET 1991–2020, estação {cod} {e['nome']}-{e['uf']} (alt. {e['alt']} m), "
              f"a {km:.1f} km das coordenadas do destino. Anual {anual} mm{comp}.{nota_excl}")
        d["atributos"][ATRIB] = registro(
            mm, "mm_mes_jan_dez", "oficial", 0.85 if km <= 10 else 0.75,
            [fonte(URL_PREC, "INMET — Normais Climatológicas do Brasil 1991–2020, precipitação"),
             fonte(URL_EST, "INMET — Normais 1991–2020, lista de estações")], ev, a.sessao)
        gravar_destino(d)
        print(f"{i}: {cod} {e['nome']} a {km:.1f} km, anual {anual} mm{comp}")


if __name__ == "__main__":
    main()
