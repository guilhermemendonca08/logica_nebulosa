"""Servidor HTTP leve (biblioteca padrão) para visualizar resultados, simular o
modelo fuzzy em tempo real e explorar o banco vivo de destinos.

Uso (a partir da raiz do repositório ou de dentro de frontend/):
    python3 frontend/servidor.py              # abre na porta 8000
    python3 frontend/servidor.py --porta 8080 # escolhe outra porta
"""
import argparse
import csv
import json
import sys
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

RAIZ = Path(__file__).resolve().parent.parent
PASTA_FRONTEND = Path(__file__).resolve().parent
PASTA_MODELO = RAIZ / "modelo_fuzzy"
PASTA_BANCO = RAIZ / "banco_vivo"

sys.path.insert(0, str(PASTA_MODELO))
import banco  # noqa: E402
import experimentos  # noqa: E402
from modelo import (AJUSTADO, ARTIGO, CHAVES, SAIDA, Modelo,  # noqa: E402
                    calcular_entradas, custo_viagem, largura_incerteza)

DESCRICAO_CHAVES = [
    {
        "id": "pelo_menos",
        "titulo": "Pelo menos (assimetria)",
        "resumo": "max(0, pedido − oferecido) em beleza, segurança e infraestrutura",
        "detalhe": "No artigo, |pedido − oferecido| pune destinos melhores que o pedido. Ligada, excesso de qualidade tem falta 0.",
    },
    {
        "id": "orcamento_pct",
        "titulo": "Orçamento em %",
        "resumo": "(orçamento − custo) / orçamento no universo [−0,5; +0,5]",
        "detalhe": "Substitui a diferença absoluta em US$ (câmbio fixo R$ 5,50) pela folga relativa ao orçamento total da viagem.",
    },
    {
        "id": "tipo_min",
        "titulo": "Mínimo nos tipos (E fuzzy)",
        "resumo": "10 − min(s₁, s₂) quando o viajante escolhe 2 tipos",
        "detalhe": "Corrige a fórmula 20 − (s₁ + s₂) do artigo, que estourava o limite de 10, e exige os dois tipos ao mesmo tempo: um tipo ausente não é compensado pelo outro.",
    },
    {
        "id": "clima",
        "titulo": "Clima (chuva mensal)",
        "resumo": "Nova entrada clip(10 − chuva_mm / 30, 0, 10) no mês da viagem",
        "detalhe": "Usa a série histórica Open-Meteo (2015–2024) para penalizar meses chuvosos com termos Ruim, Regular e Bom.",
    },
    {
        "id": "tipo_veto",
        "titulo": "Veto do tipo",
        "resumo": "SE tipo é BaixaSim ENTÃO score é MuitoBaixo (e as outras regras ganham 'E tipo NÃO é BaixaSim')",
        "detalhe": "Sem o veto, a soma dos pesos deixa beleza e segurança compensarem um destino sem o tipo pedido. Com ele, um destino com nota 3 ou menos no tipo pedido vai para score ≈ 4.",
    },
    {
        "id": "luxo_veto",
        "titulo": "Veto de luxo",
        "resumo": "Estilo luxo: SE o destino não tem oferta de luxo ENTÃO score é MuitoBaixo",
        "detalhe": "Oferta de luxo = 0 quando a diária de luxo é igual à moderada (luxo inexistente) e, nos outros casos, a nota R4 da hospedagem (até 6 veta; 7 veta pela metade; 8 ou mais não veta).",
    },
    {
        "id": "incerteza",
        "titulo": "Incerteza (não-singleton)",
        "resumo": "Largura do triângulo de entrada w = 30% · universo · (1 − c)",
        "detalhe": "Converte o grau de confiança c de cada atributo na abertura do número fuzzy de entrada na 1ª etapa.",
    },
    {
        "id": "hierarquia",
        "titulo": "Hierarquia (78 regras)",
        "resumo": "3 subsistemas (Atratividade, Viabilidade, Bem-estar) + etapa final",
        "detalhe": "Reduz de 3.645 regras (1.215 sem clima) para 78 regras legíveis mantendo os pesos proporcionais do artigo.",
    },
]


def ler_csv_ponto_virgula(caminho):
    if not caminho.is_file():
        return []
    with open(caminho, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=";"))


def ler_csv_virgula(caminho):
    if not caminho.is_file():
        return []
    with open(caminho, encoding="utf-8") as f:
        return list(csv.DictReader(f))


class EstadoFrontend:
    """Cache em memória do banco vivo, fila e modelos já instanciados."""

    def __init__(self):
        self.modelos = {}
        # Uma simulação por vez (o cálculo é Python puro: em paralelo, as simulações só disputam o processador).
        # Cada aba manda um id; se a aba já mandou um pedido mais novo, o antigo é pulado sem calcular.
        self.trava_simulacao = threading.Lock()
        self.trava_pedidos = threading.Lock()
        self.ultimo_pedido = {}
        self.recarregar()

    def registrar_pedido(self, cliente):
        with self.trava_pedidos:
            n = self.ultimo_pedido.get(cliente, 0) + 1
            self.ultimo_pedido[cliente] = n
            return n

    def pedido_superado(self, cliente, n):
        with self.trava_pedidos:
            return self.ultimo_pedido.get(cliente, 0) != n

    def obter_modelo(self, cfg):
        chave = tuple((k, bool(cfg.get(k, False))) for k in CHAVES)
        if chave not in self.modelos:
            self.modelos[chave] = Modelo(dict(chave))
        return self.modelos[chave]

    def recarregar(self):
        self._cache_ref = {}
        self.validos, self.excluidos = banco.carregar_vivo()
        self.perfis_teste = banco.carregar_perfis()
        self.mapa_validos = {d["id"]: d for d in self.validos}
        self.mapa_excluidos = {e["id"]: e["motivo"] for e in self.excluidos}

        # Fila e lotes
        fila_linhas = ler_csv_virgula(PASTA_BANCO / "fila.csv")
        self.mapa_fila = {ln["id"]: ln for ln in fila_linhas}
        status_contagem = {}
        prio_contagem = {}
        for ln in fila_linhas:
            st = ln["status"]
            pr = ln["prioridade"]
            status_contagem[st] = status_contagem.get(st, 0) + 1
            if pr not in prio_contagem:
                prio_contagem[pr] = {"prioridade": int(pr), "total": 0, "completo": 0,
                                     "parcial": 0, "em_andamento": 0, "pendente": 0, "descartado": 0}
            prio_contagem[pr]["total"] += 1
            if st in prio_contagem[pr]:
                prio_contagem[pr][st] += 1

        lotes_linhas = ler_csv_virgula(PASTA_BANCO / "lotes.csv")
        lotes_agrupados = {}
        for ln in lotes_linhas:
            num = int(ln["lote"])
            did = ln["id"]
            st = self.mapa_fila.get(did, {}).get("status", "pendente")
            if num not in lotes_agrupados:
                lotes_agrupados[num] = {"lote": num, "ids": [], "status": {}}
            lotes_agrupados[num]["ids"].append(did)
            lotes_agrupados[num]["status"][st] = lotes_agrupados[num]["status"].get(st, 0) + 1

        self.resumo_fila = {
            "total": len(fila_linhas),
            "por_status": status_contagem,
            "por_prioridade": [prio_contagem[k] for k in sorted(prio_contagem, key=int)],
            "lotes": [
                {
                    "lote": v["lote"],
                    "primeiro": v["ids"][0],
                    "ultimo": v["ids"][-1],
                    "total": len(v["ids"]),
                    "status": v["status"],
                }
                for _, v in sorted(lotes_agrupados.items())
            ],
        }

        # Destinos brutos em banco_vivo/destinos/*.json
        self.destinos_detalhados = []
        for arq in sorted((PASTA_BANCO / "destinos").glob("*.json")):
            bruto = json.loads(arq.read_text(encoding="utf-8"))
            did = bruto["id"]
            fila_info = self.mapa_fila.get(did, {})
            d_valido = self.mapa_validos.get(did)
            motivo_exc = self.mapa_excluidos.get(did)

            atrs = bruto.get("atributos", {})
            n_preenchidos = sum(1 for r in atrs.values() if isinstance(r, dict) and r.get("valor") is not None)
            n_nulos = sum(1 for r in atrs.values() if isinstance(r, dict) and r.get("valor") is None)
            confs = [float(r["confianca"]) for r in atrs.values()
                     if isinstance(r, dict) and r.get("valor") is not None and r.get("confianca") is not None]

            valores_conv = {}
            if d_valido:
                for k, (val, c) in d_valido["valores"].items():
                    valores_conv[k] = {"valor": val, "confianca": round(float(c), 4),
                                       "imputado": k in d_valido.get("imputados", [])}

            self.destinos_detalhados.append({
                "id": did,
                "nome": bruto["nome"],
                "uf": bruto["uf"],
                "tipo_destino": bruto.get("tipo_destino", "municipio"),
                "coordenadas": bruto.get("coordenadas", {}),
                "mtur_categoria": bruto.get("mtur_categoria"),
                "atualizado_em": bruto.get("atualizado_em"),
                "notas": bruto.get("notas", ""),
                "status_fila": fila_info.get("status", "desconhecido"),
                "prioridade": int(fila_info["prioridade"]) if fila_info.get("prioridade", "").isdigit() else None,
                "sessao": fila_info.get("sessao", ""),
                "observacao_fila": fila_info.get("observacao", ""),
                "no_modelo": d_valido is not None,
                "incompleto_no_modelo": bool(d_valido and d_valido.get("incompleto")),
                "imputados_no_modelo": d_valido.get("imputados", []) if d_valido else [],
                "motivo_exclusao": motivo_exc,
                "n_atributos_preenchidos": n_preenchidos,
                "n_atributos_nulos": n_nulos,
                "confianca_media_bruta": round(sum(confs) / len(confs), 3) if confs else 0.0,
                "valores_convertidos": valores_conv,
                "atributos": atrs,
            })

        self.alertas = ler_csv_virgula(PASTA_BANCO / "qualidade" / "alertas.csv")
        self.reavaliacoes = ler_csv_virgula(PASTA_BANCO / "qualidade" / "reavaliacao.csv")

        # Resultados dos experimentos E1 a E7
        arq_resumo = PASTA_MODELO / "resultados" / "resumo.json"
        self.resumo_experimentos = json.loads(arq_resumo.read_text(encoding="utf-8")) if arq_resumo.is_file() else {}
        self.e3_top3_teste = ler_csv_ponto_virgula(PASTA_MODELO / "resultados" / "e3_top3_perfis_teste.csv")
        self.e2_rankings = ler_csv_ponto_virgula(PASTA_MODELO / "resultados" / "e2_rankings.csv")
        self.excluidos_csv = ler_csv_ponto_virgula(PASTA_MODELO / "resultados" / "excluidos.csv")

    def explicar_destino(self, modelo, dest, perfil):
        """Avalia um destino e devolve todas as etapas internas da inferência fuzzy."""
        cfg = modelo.cfg
        entradas_calc = calcular_entradas(dest, perfil, cfg)
        valores = {n: float(v) for n, (v, _) in entradas_calc.items()}
        larguras = {}
        if cfg["incerteza"]:
            larguras = {n: float(largura_incerteza(modelo.entradas[n], c))
                        for n, (_, c) in entradas_calc.items()}

        detalhe_entradas = {}
        for nome, var in modelo.entradas.items():
            v, c = entradas_calc[nome]
            w = larguras.get(nome, 0.0)
            g = var.graus(v, w)
            detalhe_entradas[nome] = {
                "valor": round(float(v), 4),
                "confianca": round(float(c), 4),
                "largura": round(float(w), 4),
                "termos": {rot: round(float(grau), 4) for rot, grau in zip(var.rotulos, g)},
            }

        # Veto (tipo_veto e luxo_veto), como em Modelo.avaliar_entradas: as duas condições se juntam pelo OU
        # fuzzy (máximo) e agem sobre o score final (issue #98: antes, o servidor não aplicava o veto).
        veto_tipo = modelo.grau_veto(entradas_calc, larguras)
        veto_luxo = modelo.grau_veto_luxo(dest, perfil)
        veto = max(veto_tipo, veto_luxo)

        intermediarios = {}
        if cfg["hierarquia"]:
            inter_val = {}
            for g_nome, sub in modelo.subsistemas.items():
                sc_sub, forca_sub = sub.avaliar(valores, larguras)
                inter_val[g_nome] = sc_sub
                intermediarios[g_nome] = {
                    "score": round(float(sc_sub), 4),
                    "termos_saida": {rot: round(float(f), 4) for rot, f in zip(sub.saida.rotulos, forca_sub)},
                }
            score_final, forca_final = modelo.final.avaliar(inter_val, veto=veto)
        else:
            score_final, forca_final = modelo.unico.avaliar(valores, larguras, veto=veto)

        custo_tot, c_custo = custo_viagem(dest, perfil)
        meses_alta = dest["valores"]["temporada.meses_alta"][0]
        em_alta = int(perfil["mes"]) in meses_alta
        temp_chave = "alta" if em_alta else "baixa"
        diaria = dest["valores"][f"custo.{perfil['estilo']}.{temp_chave}"][0]
        chuva_mes = dest["valores"]["clima.chuva_mm_mensal"][0][int(perfil["mes"]) - 1]

        return {
            "score": float(score_final),
            "confianca": float(sum(c for _, c in entradas_calc.values()) / len(entradas_calc)),
            "custo_total": round(float(custo_tot), 2),
            "diaria_pessoa": round(float(diaria), 2),
            "alta_temporada": em_alta,
            "chuva_mes_mm": round(float(chuva_mes), 1),
            "entradas": detalhe_entradas,
            "intermediarios": intermediarios,
            "veto": {"tipo": round(float(veto_tipo), 4), "luxo": round(float(veto_luxo), 4)},
            "saida_termos": {rot: round(float(f), 4) for rot, f in zip(SAIDA.rotulos, forca_final)},
        }

    def simular(self, perfil, cfg):
        t0 = time.perf_counter()
        cfg_limpa = {k: bool(cfg.get(k, True)) for k in CHAVES}
        modelo_atual = self.obter_modelo(cfg_limpa)
        modelo_artigo = self.obter_modelo(ARTIGO)
        modelo_ajustado = self.obter_modelo(AJUSTADO)

        # Ranking de referência (Artigo e Ajustado) com cache por perfil
        chave_perfil = json.dumps(perfil, sort_keys=True)
        if not hasattr(self, "_cache_ref"):
            self._cache_ref = {}
        if chave_perfil not in self._cache_ref:
            rank_art, _ = experimentos.rankear(modelo_artigo, self.validos, perfil)
            rank_aj, _ = experimentos.rankear(modelo_ajustado, self.validos, perfil)
            self._cache_ref[chave_perfil] = (rank_art, rank_aj)
        else:
            rank_art, rank_aj = self._cache_ref[chave_perfil]
        pos_art = {x["id"]: (i + 1, x["score"]) for i, x in enumerate(rank_art)}
        pos_aj = {x["id"]: (i + 1, x["score"]) for i, x in enumerate(rank_aj)}

        linhas = []
        for d in self.validos:
            exp = self.explicar_destino(modelo_atual, d, perfil)
            linhas.append({
                "id": d["id"],
                "nome": d["nome"],
                "uf": d["uf"],
                "incompleto": d.get("incompleto", False),
                "imputados": d.get("imputados", []),
                **exp,
            })

        linhas.sort(key=lambda x: (-round(x["score"], 3), -x["confianca"], x["nome"]))
        empates = sum(round(a["score"], 3) == round(b["score"], 3) for a, b in zip(linhas, linhas[1:]))

        for idx, item in enumerate(linhas):
            pos_atual = idx + 1
            p_art, s_art = pos_art[item["id"]]
            p_aj, s_aj = pos_aj[item["id"]]
            item["posicao"] = pos_atual
            item["score"] = round(item["score"], 4)
            item["confianca"] = round(item["confianca"], 4)
            item["pos_artigo"] = p_art
            item["score_artigo"] = round(float(s_art), 4)
            item["delta_pos_artigo"] = p_art - pos_atual
            item["pos_ajustado"] = p_aj
            item["score_ajustado"] = round(float(s_aj), 4)
            item["delta_pos_ajustado"] = p_aj - pos_atual

        ids_atual = [x["id"] for x in linhas]
        ids_art = [x["id"] for x in rank_art]
        ids_aj = [x["id"] for x in rank_aj]
        comp_art = experimentos.comparar(ids_art, ids_atual)
        comp_aj = experimentos.comparar(ids_aj, ids_atual)

        tempo_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "cfg": cfg_limpa,
            "n_regras": modelo_atual.n_regras,
            "n_destinos": len(linhas),
            "empates": empates,
            "tempo_ms": round(tempo_ms, 1),
            "comparacao_artigo": {
                "mesmo_1o": bool(comp_art["mesmo_1o"]),
                "top3_pct": round(float(comp_art["top3"]) * 100, 1),
                "tau": round(float(comp_art["tau"]), 3) if not (comp_art["tau"] != comp_art["tau"]) else 0.0,
                "primeiro_artigo": rank_art[0]["nome"] if rank_art else "-",
            },
            "comparacao_ajustado": {
                "mesmo_1o": bool(comp_aj["mesmo_1o"]),
                "top3_pct": round(float(comp_aj["top3"]) * 100, 1),
                "tau": round(float(comp_aj["tau"]), 3) if not (comp_aj["tau"] != comp_aj["tau"]) else 0.0,
                "primeiro_ajustado": rank_aj[0]["nome"] if rank_aj else "-",
            },
            "ranking": linhas,
        }


ESTADO = EstadoFrontend()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stderr.write(f"[frontend] {self.address_string()} - {fmt % args}\n")

    def _enviar_json(self, dados, status=HTTPStatus.OK):
        corpo = json.dumps(dados, ensure_ascii=False).encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(corpo)
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            # O navegador desistiu do pedido (a página cancelou ou foi recarregada): não há a quem responder.
            self.close_connection = True

    def _enviar_arquivo(self, caminho, content_type):
        if not caminho.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "Arquivo nao encontrado")
            return
        corpo = caminho.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        parsed = urlparse(self.path)
        rota = parsed.path

        if rota in ("/", "/index.html"):
            return self._enviar_arquivo(PASTA_FRONTEND / "index.html", "text/html; charset=utf-8")

        if rota.startswith("/figuras/"):
            nome_fig = Path(rota).name
            caminho_fig = PASTA_MODELO / "resultados" / "figuras" / nome_fig
            return self._enviar_arquivo(caminho_fig, "image/png")

        if rota.startswith("/personas/") and rota.endswith(".svg"):
            caminho = PASTA_MODELO / "dados" / "personas" / Path(rota).name
            return self._enviar_arquivo(caminho, "image/svg+xml")

        if rota == "/api/inicial":
            qs = parse_qs(parsed.query)
            if qs.get("recarregar") == ["1"]:
                ESTADO.recarregar()
            return self._enviar_json({
                "chaves": DESCRICAO_CHAVES,
                "perfis_teste": ESTADO.perfis_teste,
                "resumo_experimentos": ESTADO.resumo_experimentos,
                "e3_top3_teste": ESTADO.e3_top3_teste,
                "e2_rankings": ESTADO.e2_rankings,
                "excluidos_modelo": ESTADO.excluidos_csv,
                "resumo_fila": ESTADO.resumo_fila,
                "destinos": ESTADO.destinos_detalhados,
                "alertas": ESTADO.alertas,
                "reavaliacoes": ESTADO.reavaliacoes,
            })

        self.send_error(HTTPStatus.NOT_FOUND, "Rota nao encontrada")

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/simular":
            try:
                tam = int(self.headers.get("Content-Length", "0"))
                corpo = json.loads(self.rfile.read(tam).decode("utf-8"))
                perfil = corpo.get("perfil") or ESTADO.perfis_teste[0]
                cfg = corpo.get("cfg") or AJUSTADO
                cliente = str(corpo.get("cliente") or self.client_address[0])
                n = ESTADO.registrar_pedido(cliente)
                with ESTADO.trava_simulacao:
                    if ESTADO.pedido_superado(cliente, n):
                        # A mesma aba já pediu outra simulação: esta resposta seria descartada.
                        return self._enviar_json({"superado": True}, status=HTTPStatus.CONFLICT)
                    resultado = ESTADO.simular(perfil, cfg)
                return self._enviar_json(resultado)
            except Exception as exc:
                return self._enviar_json({"erro": str(exc)}, status=HTTPStatus.BAD_REQUEST)

        self.send_error(HTTPStatus.NOT_FOUND, "Rota POST nao encontrada")


def main():
    parser = argparse.ArgumentParser(description="Servidor web do frontend Lógica Nebulosa")
    parser.add_argument("--porta", type=int, default=8000, help="Porta HTTP (padrão: 8000)")
    parser.add_argument("--host", default="127.0.0.1", help="Host de escuta (padrão: 127.0.0.1)")
    args = parser.parse_args()

    servidor = ThreadingHTTPServer((args.host, args.porta), Handler)
    url = f"http://{args.host}:{args.porta}"
    print(f"Servidor iniciado em {url}")
    print(f"  - Banco vivo: {len(ESTADO.destinos_detalhados)} destinos com arquivo "
          f"({len(ESTADO.validos)} válidos no modelo, {len(ESTADO.excluidos)} excluídos)")
    print("Pressione Ctrl+C para encerrar.")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrando servidor...")
        servidor.server_close()


if __name__ == "__main__":
    main()
