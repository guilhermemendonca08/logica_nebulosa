"""Motor de inferência fuzzy Mamdani, escrito só com numpy.

Adaptado de parte2_versao_completa/prototipo/fuzzy.py. Cada passo fica visível:
  1. fuzzificação (singleton ou não-singleton);
  2. regras (E = mínimo);
  3. agregação (máximo);
  4. defuzzificação (centróide).

Todas as regras deste trabalho seguem a mesma forma (inferida, não publicada no
artigo): cada termo tem um peso, e o consequente de uma regra depende só da SOMA
dos pesos do antecedente. Por isso há duas maneiras de calcular a força de cada
termo de saída, e elas dão o mesmo resultado (há um teste para isso):
  - enumerar todas as regras (o jeito "de livro");
  - a "convolução max-min": combinar as variáveis uma de cada vez, guardando só a
    maior força de disparo para cada soma de pesos possível.
"""
import itertools

import numpy as np


# ---------------------------------------------------------------------------
# Funções de pertinência (cada uma devolve uma função x -> grau em [0, 1])
# ---------------------------------------------------------------------------
def trap(a, b, c, d):
    """Trapézio a-b-c-d. Se a == b (ou c == d), vira "ombro" (fica em 1 até a borda)."""
    def f(x):
        x = np.asarray(x, dtype=float)
        sobe = np.ones_like(x) if b == a else np.clip((x - a) / (b - a), 0, 1)
        desce = np.ones_like(x) if d == c else np.clip((d - x) / (d - c), 0, 1)
        return np.minimum(sobe, desce)
    return f


def tri(a, b, c):
    """Triângulo a-b-c (um trapézio com b == c)."""
    return trap(a, b, b, c)


def gauss(centro, sigma):
    def f(x):
        x = np.asarray(x, dtype=float)
        return np.exp(-((x - centro) ** 2) / (2 * sigma ** 2))
    return f


def gauss_ombro_direito(centro, sigma):
    """Gaussiana que sobe até `centro` e depois fica em 1 (ex.: 'Extremamente Inseguro')."""
    g = gauss(centro, sigma)

    def f(x):
        x = np.asarray(x, dtype=float)
        return np.where(x >= centro, 1.0, g(x))
    return f


def arredonda(x):
    """Arredonda com 0,5 para cima. O round() do Python arredonda 0,5 para o par
    (round(2.5) == 2), o que deixaria as faixas de regras assimétricas sem motivo."""
    return int(np.floor(x + 0.5 + 1e-9))


# ---------------------------------------------------------------------------
# Variável linguística
# ---------------------------------------------------------------------------
class Variavel:
    """Termos em ordem do PIOR para o MELHOR. O peso padrão é a posição (1, 2, 3...)."""

    def __init__(self, nome, minimo, maximo, termos, pesos=None, pontos=1001):
        self.nome = nome
        self.minimo, self.maximo = minimo, maximo
        self.termos = termos                                  # {"Rotulo": funcao, ...}
        self.rotulos = list(termos)
        self.pesos = pesos if pesos is not None else list(range(1, len(termos) + 1))
        self.universo = np.linspace(minimo, maximo, pontos)

    def graus(self, valor, largura=0.0):
        """Grau de pertinência da entrada em cada termo (vetor, na ordem dos termos).

        largura == 0: fuzzificação singleton (a de sempre): grau = μ_termo(valor).
        largura  > 0: fuzzificação NÃO-singleton. A entrada vira o triângulo
            (valor - largura, valor, valor + largura) e o grau em cada termo é
            sup_x min(μ_entrada(x), μ_termo(x)), calculado na grade do universo.
        """
        v = float(np.clip(valor, self.minimo, self.maximo))
        if largura <= 0:
            return np.array([float(f(v)) for f in self.termos.values()])
        x = np.append(self.universo, v)            # inclui o próprio v na grade
        entrada = tri(v - largura, v, v + largura)(x)
        return np.array([float(np.max(np.minimum(entrada, f(x)))) for f in self.termos.values()])


# ---------------------------------------------------------------------------
# Regras "pela soma dos pesos" e as duas formas de calcular sua força
# ---------------------------------------------------------------------------
def forca_por_soma_enumerando(graus, pesos):
    """Enumera TODAS as regras (combinações de termos): para cada soma de pesos,
    guarda a maior força de disparo (E = mínimo dos graus do antecedente)."""
    forca = {}
    for comb in itertools.product(*[range(len(g)) for g in graus]):
        f = min(g[i] for g, i in zip(graus, comb))
        s = round(sum(p[i] for p, i in zip(pesos, comb)), 6)
        forca[s] = max(forca.get(s, 0.0), f)
    return forca


def forca_por_soma(graus, pesos):
    """Mesmo resultado, sem enumerar as regras ("convolução max-min").

    Vale porque min e max se distribuem: a maior força entre as regras com soma s
    pode ser montada variável por variável. Custo: (nº de somas) x (nº de termos)
    por variável, em vez do produto de todos os termos.
    """
    forca = {0.0: 1.0}                     # antes de qualquer variável: soma 0, força 1
    for g, p in zip(graus, pesos):
        nova = {}
        for s, f in forca.items():
            for grau, peso in zip(g, p):
                chave = round(s + peso, 6)
                nova[chave] = max(nova.get(chave, 0.0), min(f, grau))
        forca = nova
    return forca


class SistemaPorSoma:
    """Sistema Mamdani cujas regras são TODAS as combinações de termos das entradas.

    Consequente de cada regra: a soma dos pesos do antecedente, dividida em faixas
    iguais entre a menor e a maior soma possível (um termo de saída por faixa):
        índice = arredonda((soma - soma_min) / (soma_max - soma_min) * (n_saida - 1))
    """

    def __init__(self, nome, entradas, saida):
        self.nome, self.entradas, self.saida = nome, entradas, saida
        self.soma_min = sum(min(v.pesos) for v in entradas)
        self.soma_max = sum(max(v.pesos) for v in entradas)
        self._curvas = np.array([f(saida.universo) for f in saida.termos.values()])

    @property
    def n_regras(self):
        return int(np.prod([len(v.rotulos) for v in self.entradas]))

    def consequente(self, soma):
        n = len(self.saida.rotulos)
        return arredonda((soma - self.soma_min) / (self.soma_max - self.soma_min) * (n - 1))

    def regras(self):
        """Lista explícita das regras: ({variavel: termo}, termo_de_saida)."""
        lista = []
        for comb in itertools.product(*[range(len(v.rotulos)) for v in self.entradas]):
            soma = sum(v.pesos[i] for v, i in zip(self.entradas, comb))
            antecedente = {v.nome: v.rotulos[i] for v, i in zip(self.entradas, comb)}
            lista.append((antecedente, self.saida.rotulos[self.consequente(soma)]))
        return lista

    def forca_saida(self, graus, enumerar=False):
        """Força de cada termo de saída = máximo entre as regras que levam a ele."""
        calcular = forca_por_soma_enumerando if enumerar else forca_por_soma
        por_soma = calcular(graus, [v.pesos for v in self.entradas])
        forca = np.zeros(len(self.saida.rotulos))
        for s, f in por_soma.items():
            k = self.consequente(s)
            forca[k] = max(forca[k], f)
        return forca

    def defuzzificar(self, forca):
        """Agregação (máximo das saídas cortadas) e centróide."""
        agregado = np.max(np.minimum(forca[:, None], self._curvas), axis=0)
        if agregado.sum() == 0:            # nenhuma regra disparou
            return float(self.saida.minimo)
        return float((self.saida.universo * agregado).sum() / agregado.sum())

    def avaliar(self, valores, larguras=None, enumerar=False, veto=0.0):
        """valores: {nome_da_entrada: número}; larguras: {nome: largura} (0 = singleton);
        veto: grau (0 a 1) da condição de veto (ver aplicar_veto)."""
        larguras = larguras or {}
        graus = [v.graus(valores[v.nome], larguras.get(v.nome, 0.0)) for v in self.entradas]
        forca = aplicar_veto(self.forca_saida(graus, enumerar), veto)
        return self.defuzzificar(forca), forca


def aplicar_veto(forca, g):
    """Regra de veto num sistema Mamdani, com g = grau da condição de veto (0 a 1).

    Equivale a (1) acrescentar "E NÃO <condição>" ao antecedente de TODAS as regras (complemento
    1 - g; o E é o mínimo, então a força de cada termo de saída fica min(f, 1 - g)) e (2) acrescentar
    a regra "SE <condição> ENTÃO <pior termo de saída>", com força g. Com g = 0, nada muda; com
    g = 1, só a regra de veto dispara."""
    if g <= 0:
        return forca
    forca = np.minimum(forca, 1.0 - g)
    forca[0] = max(forca[0], g)
    return forca
