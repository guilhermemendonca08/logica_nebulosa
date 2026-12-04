"""Contagens do OpenStreetMap (API Overpass): hospedagens e restaurantes.

Uso:  python scripts/osm.py [--ids ...] [--sessao coleta-01] [--forcar]

- infra.hospedagens_osm:  tourism = hotel|hostel|guest_house|motel|apartment|camp_site
- infra.restaurantes_osm: amenity = restaurant|cafe|bar|pub
Área: limite municipal (área OSM com IBGE:GEOCODIGO do município base) por padrão; para os
destinos de scripts/regioes.json, o modo lá definido (município, raio em km ou relação OSM).
Conta nós, vias e relações (um estabelecimento mapeado duas vezes conta duas vezes, raro).
A cobertura do OSM varia entre cidades: o número é um indicador, não um censo; confiança 0,7.
Tenta o servidor principal e, se falhar, espelhos públicos. Pausa de 5 s entre consultas.
Nos modos por área, a consulta conta também a relação da área: sem relação, nada é gravado (área não
encontrada); com relação e 0 estabelecimentos, o zero é gravado (é real, issue #65).
"""
import argparse
import json
import sys
import time
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import (PASTA_DESTINOS, RAIZ, fonte, gravar_destino, http_get, ler_destino,  # noqa: E402
                   nome_cache, registro)

SERVIDORES = ["https://overpass-api.de/api/interpreter",
              "https://overpass.private.coffee/api/interpreter",
              "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
              "https://overpass.kumi.systems/api/interpreter"]
REGIOES = {k: v for k, v in json.loads((RAIZ / "scripts" / "regioes.json").read_text(encoding="utf-8")).items()
           if not k.startswith("_")}
HOSP = '"tourism"~"^(hotel|hostel|guest_house|motel|apartment|camp_site)$"'
REST = '"amenity"~"^(restaurant|cafe|bar|pub)$"'


def consulta(d):
    """(texto Overpass QL, descrição da área)."""
    modo = REGIOES.get(d["id"], {}).get("osm", {"modo": "municipio"})
    if modo["modo"] == "raio":
        lat, lon = d["coordenadas"]["lat"], d["coordenadas"]["lon"]
        filtro = f"(around:{int(modo['km'] * 1000)},{lat},{lon})"
        cab, desc = "", f"raio de {modo['km']} km em torno de {lat}, {lon}"
    elif modo["modo"] == "relacao":
        cab = f'rel({modo["id"]})->.r;.r out count;.r map_to_area->.a;'
        filtro, desc = "(area.a)", f"área da relação OSM {modo['id']} ({modo.get('descricao', '')})"
    else:
        # rel + map_to_area é bem mais rápido que area[...] com filtro de tag (que expirou em Foz)
        cod = d["municipio_base_ibge"]
        cab = f'rel["IBGE:GEOCODIGO"="{cod}"]["boundary"="administrative"]->.r;.r out count;.r map_to_area->.a;'
        filtro, desc = "(area.a)", f"limite municipal IBGE:GEOCODIGO={cod}"
    q = (f"[out:json][timeout:180];{cab}"
         f"nwr[{HOSP}]{filtro};out count;"
         f"nwr[{REST}]{filtro};out count;")
    return q, desc


def executar(q, forcar):
    erro = None
    for s in SERVIDORES:
        try:
            bruto = http_get(s, f"osm/{nome_cache(q)}", pausa=5, dados={"data": q}, forcar=forcar, timeout=200)
            dados = json.loads(bruto)
            if "remark" in dados and "error" in dados["remark"].lower():
                raise RuntimeError(dados["remark"])
            return dados, s
        except (urllib.error.URLError, RuntimeError, json.JSONDecodeError, TimeoutError) as e:
            erro = e
            (RAIZ / "brutos" / "osm" / nome_cache(q)).unlink(missing_ok=True)
            print(f"   {s} falhou: {e}; tentando outro servidor")
            time.sleep(5)
    raise RuntimeError(f"todos os servidores falharam: {erro}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--sessao", default="coleta-01")
    ap.add_argument("--forcar", action="store_true")
    a = ap.parse_args()
    ids = a.ids or [p.stem for p in sorted(PASTA_DESTINOS.glob("*.json"))]
    for i in ids:
        d = ler_destino(i)
        if not d or not d.get("coordenadas"):
            print(f"{i}: sem coordenadas, pulado")
            continue
        q, desc = consulta(d)
        try:
            dados, servidor = executar(q, a.forcar)
        except RuntimeError as e:
            print(f"{i}: {e}")
            continue
        contagens = [int(e["tags"]["total"]) for e in dados["elements"] if e.get("type") == "count"]
        ts = dados.get("osm3s", {}).get("timestamp_osm_base", "?")
        por_area = "map_to_area" in q
        if len(contagens) != (3 if por_area else 2):
            print(f"{i}: resposta inesperada {dados.get('elements')}")
            continue
        if por_area:
            n_rel, contagens = contagens[0], contagens[1:]
            if n_rel == 0:
                print(f"{i}: área não encontrada no OSM ({desc}); não gravado")
                continue
            if contagens == [0, 0]:
                desc += " (área encontrada; nenhum estabelecimento mapeado)"
        f = [fonte(servidor, "OpenStreetMap via Overpass API")]
        comum = f"Área: {desc}. Dados OSM de {ts[:10]}. A cobertura do OSM varia entre cidades (indicador, não censo)."
        d["atributos"]["infra.hospedagens_osm"] = registro(
            contagens[0], "contagem", "medido_api", 0.7, f,
            "Contagem de tourism=hotel|hostel|guest_house|motel|apartment|camp_site. " + comum, a.sessao)
        d["atributos"]["infra.restaurantes_osm"] = registro(
            contagens[1], "contagem", "medido_api", 0.7, f,
            "Contagem de amenity=restaurant|cafe|bar|pub. " + comum, a.sessao)
        gravar_destino(d)
        print(f"{i}: hospedagens={contagens[0]} restaurantes={contagens[1]} ({desc})")


if __name__ == "__main__":
    main()
