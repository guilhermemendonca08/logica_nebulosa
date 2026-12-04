"""Coordenadas (Wikidata), população (IBGE) e categoria do Mapa do Turismo 2026 (MTur).

Uso:  python scripts/ibge.py [--ids ...] [--sessao coleta-01] [--forcar]

Para cada destino com arquivo em destinos/:
- coordenadas: P625 do item Wikidata indicado em scripts/regioes.json ('coord_wikidata') ou,
  se não houver, do município base (P1585 = código IBGE). A origem é anotada em 'observacoes'.
- populacao: estimativa mais recente do IBGE (agregado 6579, variável 9324), somada sobre
  'municipios_ibge' (para distritos, é o município base inteiro).
- extra.mtur_categoria_2026: categoria do município base na categorização vigente do MTur.
Reexecutar atualiza os valores (use --forcar para ignorar o cache).
"""
import argparse
import csv
import json
import re
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import (PASTA_BRUTOS, PASTA_DESTINOS, RAIZ, fonte, gravar_destino, http_get,  # noqa: E402
                   ler_destino, registro)

REGIOES = {k: v for k, v in json.loads((RAIZ / "scripts" / "regioes.json").read_text(encoding="utf-8")).items()
           if not k.startswith("_")}
SPARQL = "https://query.wikidata.org/sparql"
IBGE_POP = "https://servicodados.ibge.gov.br/api/v3/agregados/6579/periodos/{per}/variaveis/9324?localidades=N6[{cods}]"


def coords_wikidata(codigos, qids, forcar):
    """{chave: (lat, lon, qid)} com chave = código IBGE ou QID."""
    out = {}
    if codigos:
        vals = " ".join(f'"{c}"' for c in sorted(codigos))
        q = f"SELECT ?item ?cod ?coord WHERE {{ VALUES ?cod {{{vals}}} ?item wdt:P1585 ?cod; wdt:P625 ?coord. }}"
        bruto = http_get(SPARQL + "?" + urllib.parse.urlencode({"query": q, "format": "json"}),
                         f"wikidata/ibge_{hash_lista(codigos)}.json", pausa=2, forcar=forcar)
        for b in json.loads(bruto)["results"]["bindings"]:
            lon, lat = map(float, re.findall(r"-?\d+\.?\d*", b["coord"]["value"]))
            out.setdefault(b["cod"]["value"], (lat, lon, b["item"]["value"].rsplit("/", 1)[1]))
    if qids:
        vals = " ".join(f"wd:{q}" for q in sorted(qids))
        q = f"SELECT ?item ?coord WHERE {{ VALUES ?item {{{vals}}} ?item wdt:P625 ?coord. }}"
        bruto = http_get(SPARQL + "?" + urllib.parse.urlencode({"query": q, "format": "json"}),
                         f"wikidata/qid_{hash_lista(qids)}.json", pausa=2, forcar=forcar)
        for b in json.loads(bruto)["results"]["bindings"]:
            lon, lat = map(float, re.findall(r"-?\d+\.?\d*", b["coord"]["value"]))
            qid = b["item"]["value"].rsplit("/", 1)[1]
            out.setdefault(qid, (lat, lon, qid))
    return out


def hash_lista(xs):
    import hashlib
    return hashlib.sha1(",".join(sorted(xs)).encode()).hexdigest()[:12]


def populacao(codigos, forcar):
    """{código: (habitantes, ano)} com a estimativa mais recente."""
    per_bruto = http_get("https://servicodados.ibge.gov.br/api/v3/agregados/6579/periodos",
                         "ibge/periodos_6579.json", forcar=forcar)
    per = max(json.loads(per_bruto), key=lambda p: int(p["id"]))["id"]
    out = {}
    cods = sorted(codigos)
    for i in range(0, len(cods), 100):
        lote = cods[i:i + 100]
        url = IBGE_POP.format(per=per, cods=",".join(lote)).replace("[", "%5B").replace("]", "%5D")
        bruto = http_get(url, f"ibge/pop_{per}_{hash_lista(lote)}.json", forcar=forcar)
        for s in json.loads(bruto)[0]["resultados"][0]["series"]:
            v = s["serie"].get(per)
            if v not in (None, "", "-", "..."):
                out[s["localidade"]["id"]] = (int(v), per)
    return out, per


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--sessao", default="coleta-01")
    ap.add_argument("--forcar", action="store_true")
    a = ap.parse_args()
    ids = a.ids or [p.stem for p in sorted(PASTA_DESTINOS.glob("*.json"))]
    destinos = [ler_destino(i) for i in ids]
    destinos = [d for d in destinos if d]

    with open(PASTA_BRUTOS / "mtur" / "categorizacao_2026.csv", encoding="utf-8", newline="") as f:
        cat26 = {r["Código IBGE"]: r for r in csv.DictReader(f)}

    codigos, qids = set(), set()
    for d in destinos:
        qid = REGIOES.get(d["id"], {}).get("coord_wikidata")
        (qids.add(qid) if qid else codigos.add(d["municipio_base_ibge"]))
    coords = coords_wikidata(codigos, qids, a.forcar)
    todos_cods = {c for d in destinos for c in REGIOES.get(d["id"], d)["municipios_ibge"]}
    pops, ano = populacao(todos_cods, a.forcar)

    f_pop = fonte(f"https://servicodados.ibge.gov.br/api/v3/agregados/6579/periodos/{ano}/variaveis/9324",
                  f"IBGE — Estimativas de população residente {ano} (SIDRA, tabela 6579)")
    for d in destinos:
        cfg = REGIOES.get(d["id"], {})
        if cfg:  # regioes.json é a fonte da verdade para base, municípios e observação
            d["tipo_destino"] = cfg["tipo_destino"]
            d["municipio_base_ibge"] = cfg["municipio_base_ibge"]
            d["municipios_ibge"] = cfg["municipios_ibge"]
            d["observacoes"] = cfg.get("observacao", "")
        chave = cfg.get("coord_wikidata") or d["municipio_base_ibge"]
        if chave in coords:
            lat, lon, qid = coords[chave]
            d["coordenadas"] = {"lat": round(lat, 5), "lon": round(lon, 5)}
            nota = f"Coordenadas: Wikidata {qid} (P625)."
            obs = re.sub(r"\s*Coordenadas: Wikidata Q\d+ \(P625\)\.", "", d.get("observacoes", "")).strip()
            d["observacoes"] = (obs + " " + nota).strip()
        cods = d["municipios_ibge"]
        if all(c in pops for c in cods):
            total = sum(pops[c][0] for c in cods)
            if len(cods) == 1:
                ev = f"Estimativa IBGE {ano}, município {cods[0]}."
                if d["tipo_destino"] == "regiao":
                    ev += " Destino é parte do município: valor é do município inteiro."
            else:
                ev = f"Soma das estimativas IBGE {ano} de {len(cods)} municípios: " + ", ".join(cods) + "."
            d["atributos"]["populacao"] = registro(total, "habitantes", "oficial", 0.95, [f_pop], ev, a.sessao)
        base = d["municipio_base_ibge"]
        if base in cat26:
            d["atributos"]["extra.mtur_categoria_2026"] = registro(
                cat26[base]["Categoria"], "categoria", "oficial", 0.95,
                [fonte("https://sistema.mapa.turismo.gov.br/geolocalizacao/api/public/relatorio/relatorio-categorizacao-simplificado-xls",
                       "MTur — Categorização dos municípios do Mapa do Turismo Brasileiro (vigente em 2026)")],
                f"Categoria do município base {base} na categorização vigente (classes nominais adotadas em 2025); "
                f"região turística: {cat26[base]['Região Turística'].strip()}.", a.sessao)
        gravar_destino(d)
        print(f"{d['id']}: coord={d['coordenadas']} pop={d['atributos'].get('populacao', {}).get('valor')}")


if __name__ == "__main__":
    main()
