"""Modelo de Khan et al. (2017) e as alterações decididas pelo grupo.

PUBLICADO no artigo: as 6 variáveis, as equações de entrada, as funções de
pertinência, o peso de cada termo (1 a 3; segurança 1 a 5) e a saída de 0 a 20.
INFERIDO por nós: o consequente das 1215 regras, que o artigo NÃO publica.
Hipótese: o consequente é a soma dos pesos do antecedente, dividida em 5 faixas
iguais (ver fuzzy.SistemaPorSoma).

Alterações do grupo (uma chave liga/desliga para cada uma; ver CHAVES):
  pelo_menos    beleza, segurança e infraestrutura usam max(0, pedido - oferecido)
  orcamento_pct orçamento vira (orçamento - custo) / orçamento, universo -0,5 a 0,5
  tipo_min      tipo composto vira 10 - min(s1, s2) (E fuzzy), em vez de 20 - (s1 + s2)
  tipo_veto     regra de veto: "SE tipo é BaixaSim ENTÃO score é MuitoBaixo", e toda regra
                ganha "E tipo NÃO é BaixaSim" (sem isso, a soma dos pesos compensa o tipo errado)
  luxo_veto     2ª condição de veto, só para o estilo luxo: "SE o destino não tem oferta de luxo ENTÃO
                score é MuitoBaixo" (sem isso, luxo inexistente parece luxo barato e sobra orçamento)
  clima         nova entrada: chuva do mês da viagem
  incerteza     a confiança do dado vira a largura do número fuzzy de entrada
  hierarquia    3 subsistemas pequenos + 1 final, em vez de um sistema único
"""
import numpy as np

from fuzzy import SistemaPorSoma, Variavel, gauss, gauss_ombro_direito, trap, tri

CAMBIO = 5.5        # R$ por US$ (fixo). O artigo trabalha em US$, universo -500 a 500.

CHAVES = ["pelo_menos", "orcamento_pct", "tipo_min", "tipo_veto", "luxo_veto", "clima", "incerteza", "hierarquia"]
ARTIGO = {k: False for k in CHAVES}           # replicação: tudo desligado
AJUSTADO = {k: True for k in CHAVES}          # padrão do grupo: tudo ligado


def config(base=AJUSTADO, **mudancas):
    """Ex.: config(ARTIGO, clima=True) = artigo com só a chave clima ligada."""
    cfg = dict(base)
    for k, v in mudancas.items():
        assert k in CHAVES, f"chave desconhecida: {k}"
        cfg[k] = v
    return cfg


# ---------------------------------------------------------------------------
# Termos de cada entrada (do PIOR para o MELHOR; peso = posição). Publicados.
# ---------------------------------------------------------------------------
TERMOS = {
    "tipo": {"BaixaSim": trap(6, 7, 10, 10), "Moderada": trap(3, 4, 6, 7),
             "AltaSim": trap(0, 0, 3, 4)},
    "beleza": {"Baixa": trap(2, 3, 10, 10), "Moderada": tri(1, 2, 3), "Alta": trap(0, 0, 1, 2)},
    "seguranca": {"ExtInseguro": gauss_ombro_direito(8, 0.7), "AltInseguro": gauss(6, 0.7),
                  "ModSeguro": gauss(4, 0.7), "AltSeguro": gauss(2, 0.7),
                  "ExtSeguro": gauss(0, 0.7)},
    "orcamento": {"Inacessivel": trap(-500, -500, -500, -100), "Moderado": tri(-200, 0, 200),
                  "Altamente": trap(100, 500, 500, 500)},
    "infraestrutura": {"Baixa": trap(6, 7, 10, 10), "Media": trap(3, 4, 6, 7),
                       "Alta": trap(0, 0, 3, 4)},
    "passeio": {"Pouco": trap(0, 0, 3, 4), "Compativel": trap(3, 4, 6, 7),
                "Perfeito": trap(6, 7, 10, 10)},
}
# Alteração orcamento_pct: os mesmos termos do artigo divididos por 1000.
TERMOS_ORCAMENTO_PCT = {"Inacessivel": trap(-0.5, -0.5, -0.5, -0.1), "Moderado": tri(-0.2, 0, 0.2),
                        "Altamente": trap(0.1, 0.5, 0.5, 0.5)}
# Alteração clima (nossa): nota do clima de 0 a 10.
TERMOS_CLIMA = {"Ruim": trap(0, 0, 3, 4), "Regular": trap(3, 4, 6, 7), "Bom": trap(6, 7, 10, 10)}

# Saída do artigo (publicada): score de 0 a 20.
SAIDA = Variavel("score", 0, 20, {
    "MuitoBaixo": tri(0, 4, 8), "Baixo": tri(4, 8, 12), "Medio": tri(8, 12, 16),
    "Alto": tri(12, 16, 20), "MuitoAlto": tri(16, 20, 24)})

# Alteração luxo_veto (nossa): oferta de luxo do destino, de 0 a 10 (ver banco.converter_vivo). As âncoras
# vêm da rubrica R4 da hospedagem: até 6, sem luxo (grau 1); 7 = "poucas opções de luxo" (0,5); 8 ou mais, 0.
OFERTA_LUXO = Variavel("oferta_luxo", 0, 10, {"SemLuxo": trap(0, 0, 6, 8)})

# Hierarquia (nossa): saída de cada subsistema da 1ª etapa, de 0 a 10.
TERMOS_INTERMEDIARIOS = {"Baixa": trap(0, 0, 2, 5), "Media": tri(2, 5, 8), "Alta": trap(5, 8, 10, 10)}
GRUPOS = {
    "atratividade": ["tipo", "beleza", "clima"],   # "é o que eu quero, no mês que vou?"
    "viabilidade": ["orcamento", "infraestrutura"],  # "dá pra pagar e tem estrutura?"
    "bem_estar": ["seguranca", "passeio"],          # "é seguro e combina comigo?"
}


def variaveis_entrada(cfg):
    """As entradas do modelo para uma configuração (dicionário nome -> Variavel)."""
    v = {"tipo": Variavel("tipo", 0, 10, TERMOS["tipo"]),
         "beleza": Variavel("beleza", 0, 10, TERMOS["beleza"]),
         "seguranca": Variavel("seguranca", 0, 10, TERMOS["seguranca"])}
    if cfg["orcamento_pct"]:
        v["orcamento"] = Variavel("orcamento", -0.5, 0.5, TERMOS_ORCAMENTO_PCT)
    else:
        v["orcamento"] = Variavel("orcamento", -500, 500, TERMOS["orcamento"])
    v["infraestrutura"] = Variavel("infraestrutura", 0, 10, TERMOS["infraestrutura"])
    v["passeio"] = Variavel("passeio", 0, 10, TERMOS["passeio"])
    if cfg["clima"]:
        v["clima"] = Variavel("clima", 0, 10, TERMOS_CLIMA)
    return v


# ---------------------------------------------------------------------------
# Do destino e do perfil às entradas do modelo
# ---------------------------------------------------------------------------
def media(xs):
    return sum(xs) / len(xs)


def custo_viagem(dest, perfil):
    """Diária por pessoa (estilo, temporada) x dias x pessoas. Temporada sim/não:
    é alta se o mês da viagem está em temporada.meses_alta. Devolve (custo, conf)."""
    val = dest["valores"]
    meses_alta, c_meses = val["temporada.meses_alta"]
    temporada = "alta" if perfil["mes"] in meses_alta else "baixa"
    diaria, c_diaria = val[f"custo.{perfil['estilo']}.{temporada}"]
    return diaria * perfil["dias"] * perfil["pessoas"], media([c_diaria, c_meses])


def calcular_entradas(dest, perfil, cfg):
    """Devolve {entrada: (valor, confiança)}. A confiança de uma entrada derivada é
    a média das confianças dos atributos usados."""
    val = dest["valores"]

    def dif(pedido, oferecido):
        # artigo: |pedido - oferecido| (pune também o destino MELHOR que o pedido)
        # pelo_menos: só conta a falta
        return max(0.0, pedido - oferecido) if cfg["pelo_menos"] else abs(pedido - oferecido)

    e = {}
    # Tipo: 10 - s (simples); 20 - (s1 + s2) (composto, artigo, cortado em 10); 10 - min (tipo_min).
    # O min é o E fuzzy: quem pede praia E natureza quer os dois, e um tipo ausente não é compensado
    # pelo outro (com a média, praia 0 e natureza 10 davam 5, "Moderada"; issue #81).
    tipos = [val[f"tipo.{t}"] for t in perfil["tipos"]]
    notas = [v for v, _ in tipos]
    if len(notas) == 1:
        tipo = 10 - notas[0]
    elif cfg["tipo_min"]:
        tipo = 10 - min(notas)
    else:
        tipo = 10 * len(notas) - sum(notas)
    e["tipo"] = (tipo, media([c for _, c in tipos]))

    e["beleza"] = (dif(perfil["beleza"], val["beleza"][0]), val["beleza"][1])
    e["seguranca"] = (dif(perfil["seguranca"], val["seguranca"][0]), val["seguranca"][1])

    # Infraestrutura: (acomodação + transporte + 10 por atividade pedida) - oferecido
    usados = [val["acomodacao"], val["transporte"]] + [val[f"atividade.{a}"] for a in perfil["atividades"]]
    pedido = perfil["acomodacao"] + perfil["transporte"] + 10 * len(perfil["atividades"])
    oferecido = sum(v for v, _ in usados)
    e["infraestrutura"] = (dif(pedido, oferecido), media([c for _, c in usados]))

    custo, c_custo = custo_viagem(dest, perfil)
    if cfg["orcamento_pct"]:
        e["orcamento"] = ((perfil["orcamento"] - custo) / perfil["orcamento"], c_custo)
    else:
        e["orcamento"] = ((perfil["orcamento"] - custo) / CAMBIO, c_custo)      # em US$

    e["passeio"] = val[f"passeio.{perfil['tipo_passeio']}"]

    if cfg["clima"]:
        if "clima.chuva_mm_mensal" not in val:
            raise ValueError(f"{dest['id']}: este banco não tem clima; desligue a chave 'clima'.")
        chuva, c_chuva = val["clima.chuva_mm_mensal"]
        e["clima"] = (float(np.clip(10 - chuva[perfil["mes"] - 1] / 30, 0, 10)), c_chuva)
    return e


def largura_incerteza(var, confianca):
    """Chave incerteza: largura do triângulo de entrada = 30% do universo x (1 - c).
    Dá 3·(1 - c) nas escalas 0-10 e 0,3·(1 - c) no orçamento em %.
    (No orçamento em US$ da variante artigo, dá 300·(1 - c): mesma proporção.)"""
    return 0.3 * (var.maximo - var.minimo) * (1 - confianca)


# ---------------------------------------------------------------------------
# O modelo: sistema único ou hierárquico
# ---------------------------------------------------------------------------
class Modelo:
    def __init__(self, cfg):
        self.cfg = cfg
        self.entradas = variaveis_entrada(cfg)
        if cfg["hierarquia"]:
            # 1ª etapa: cada grupo é um sistema pequeno com saída 0-10 em 3 termos.
            self.subsistemas = {}
            for g, nomes in GRUPOS.items():
                vs = [self.entradas[n] for n in nomes if n in self.entradas]
                self.subsistemas[g] = SistemaPorSoma(g, vs, Variavel(g, 0, 10, TERMOS_INTERMEDIARIOS))
            # Final: peso = nível (1, 2, 3) x (peso máximo que o grupo somava no artigo / 3).
            # Ex.: bem-estar = segurança (máx. 5) + passeio (máx. 3) = 8 -> pesos 8/3, 16/3, 8.
            finais = [Variavel(g, 0, 10, TERMOS_INTERMEDIARIOS,
                               pesos=[k * s.soma_max / 3 for k in (1, 2, 3)])
                      for g, s in self.subsistemas.items()]
            self.final = SistemaPorSoma("final", finais, SAIDA)
        else:
            self.unico = SistemaPorSoma("unico", list(self.entradas.values()), SAIDA)

    @property
    def n_regras(self):
        veto = int(self.cfg["tipo_veto"]) + int(self.cfg["luxo_veto"])   # cada regra de veto conta como uma
        if self.cfg["hierarquia"]:
            return sum(s.n_regras for s in self.subsistemas.values()) + self.final.n_regras + veto
        return self.unico.n_regras + veto

    def grau_veto(self, entradas, larguras):
        """Chave tipo_veto: grau em que o tipo é BaixaSim (déficit de tipo de 7 a 10 = 1; 6 ou menos = 0).
        Com a chave incerteza, usa o mesmo número fuzzy de entrada das regras (issue #84)."""
        if not self.cfg["tipo_veto"]:
            return 0.0
        tipo = self.entradas["tipo"]
        return float(tipo.graus(entradas["tipo"][0], larguras.get("tipo", 0.0))[tipo.rotulos.index("BaixaSim")])

    def grau_veto_luxo(self, dest, perfil):
        """Chave luxo_veto: grau em que o destino NÃO tem oferta de luxo, só para quem pede estilo luxo.
        Com a chave incerteza, a confiança do dado vira a largura do número fuzzy, como nas entradas (issue #88)."""
        if not self.cfg["luxo_veto"] or perfil.get("estilo") != "luxo":
            return 0.0
        reg = dest["valores"].get("oferta_luxo")
        if reg is None:
            return 0.0
        largura = largura_incerteza(OFERTA_LUXO, reg[1]) if self.cfg["incerteza"] else 0.0
        return float(OFERTA_LUXO.graus(reg[0], largura)[0])

    def avaliar_entradas(self, entradas, enumerar=False, veto_extra=0.0):
        """entradas: {nome: (valor, confiança)}; veto_extra: grau de outra condição de veto (luxo_veto),
        combinado com o do tipo pelo OU fuzzy (máximo). Devolve (score, intermediários)."""
        valores = {n: v for n, (v, _) in entradas.items()}
        larguras = {}
        if self.cfg["incerteza"]:       # só na 1ª etapa; intermediários são números normais
            larguras = {n: largura_incerteza(self.entradas[n], c) for n, (_, c) in entradas.items()}
        veto = max(self.grau_veto(entradas, larguras), veto_extra)   # o veto age sobre o score final
        if not self.cfg["hierarquia"]:
            return self.unico.avaliar(valores, larguras, enumerar, veto=veto)[0], {}
        inter = {g: s.avaliar(valores, larguras, enumerar)[0] for g, s in self.subsistemas.items()}
        return self.final.avaliar(inter, enumerar=enumerar, veto=veto)[0], inter

    def avaliar(self, dest, perfil, enumerar=False):
        e = calcular_entradas(dest, perfil, self.cfg)
        score, inter = self.avaliar_entradas(e, enumerar, veto_extra=self.grau_veto_luxo(dest, perfil))
        return score, {"entradas": e, "intermediarios": inter,
                       "confianca": media([c for _, c in e.values()])}
