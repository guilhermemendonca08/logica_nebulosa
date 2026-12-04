"""Funções comuns aos scripts de coleta do banco vivo.

- Fila (fila.csv) e arquivos de destino (destinos/<id>.json): leitura e gravação que
  preservam os atributos que o script não toca.
- HTTP com cache em brutos/ (nunca baixa a mesma coisa duas vezes) e pausa entre requisições.
"""
import csv
import gzip
import hashlib
import json
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PASTA_DESTINOS = RAIZ / "destinos"
PASTA_BRUTOS = RAIZ / "brutos"
ARQ_FILA = RAIZ / "fila.csv"
USER_AGENT = "LogicaNebulosa-TrabalhoAcademico/1.0"
CAMPOS_FILA = ["id", "nome", "uf", "municipio_base_ibge", "mtur_categoria", "prioridade",
               "status", "sessao", "atualizado_em", "observacao"]
HOJE = date.today().isoformat()

_ultima = {}


def http_get(url, cache, pausa=1.0, dados=None, timeout=180, forcar=False):
    """GET (ou POST se `dados`) com cache em brutos/<cache>. Devolve bytes.
    `cache` é um caminho relativo a brutos/. `pausa` = intervalo mínimo por host (s)."""
    arq = PASTA_BRUTOS / cache
    if arq.exists() and not forcar:
        return arq.read_bytes()
    host = urllib.parse.urlparse(url).netloc
    espera = pausa - (time.time() - _ultima.get(host, 0))
    if espera > 0:
        time.sleep(espera)
    corpo = urllib.parse.urlencode(dados).encode() if isinstance(dados, dict) else dados
    req = urllib.request.Request(url, data=corpo, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            conteudo = resp.read()
        if conteudo[:2] == b"\x1f\x8b":  # alguns servidores (IBGE) mandam gzip sem pedir
            conteudo = gzip.decompress(conteudo)
    finally:
        _ultima[host] = time.time()
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_bytes(conteudo)
    return conteudo


def nome_cache(texto, ext="json"):
    return hashlib.sha1(texto.encode()).hexdigest()[:16] + "." + ext


# ---------------------------------------------------------------------------
def ler_fila():
    with open(ARQ_FILA, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def gravar_fila(linhas):
    linhas = sorted(linhas, key=lambda l: (int(l["prioridade"]), l["uf"], l["nome"]))
    with open(ARQ_FILA, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS_FILA)
        w.writeheader()
        for l in linhas:
            w.writerow({c: l.get(c, "") for c in CAMPOS_FILA})


def ler_destino(id_):
    arq = PASTA_DESTINOS / f"{id_}.json"
    return json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else None


def gravar_destino(d):
    d["atualizado_em"] = HOJE
    PASTA_DESTINOS.mkdir(exist_ok=True)
    (PASTA_DESTINOS / f"{d['id']}.json").write_text(
        json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def registro(valor, unidade, metodo, confianca, fontes, evidencia, sessao):
    return {"valor": valor, "unidade": unidade, "metodo": metodo, "confianca": confianca,
            "fontes": fontes, "evidencia": evidencia, "coletado_em": HOJE, "sessao": sessao}


def ausente(motivo, sessao):
    return {"valor": None, "motivo": motivo, "coletado_em": HOJE, "sessao": sessao}


def fonte(url, titulo):
    return {"url": url, "titulo": titulo, "acesso": HOJE}


def destinos_da_fila(ids=None, prioridade_max=None):
    """Linhas da fila que já têm arquivo de destino (ou todas, se pedidas por id)."""
    fila = ler_fila()
    if ids:
        return [l for l in fila if l["id"] in ids]
    out = [l for l in fila if l["status"] != "descartado"]
    if prioridade_max is not None:
        out = [l for l in out if int(l["prioridade"]) <= prioridade_max]
    return out
