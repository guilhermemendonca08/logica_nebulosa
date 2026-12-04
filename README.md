<div align="center">

# Recomendação turística com lógica fuzzy e um banco vivo de destinos brasileiros

**Relatório resumido**

Frederico José Poli Antunes · Guilherme Pacheco Mendonça · Luiz Henrique Gomes de Oliveira · Maurício Pollis Davis

Lógica Nebulosa — Parte 2 · Dezembro de 2026

📄 [**Versão em PDF**](Relatorio_Resumido.pdf) · [Slides da apresentação](apresentacao/Apresentacao_Final.pdf)

</div>

---

### Resumo

Este trabalho parte do sistema de recomendação turística de Khan et al. (2017), que usa inferência fuzzy de Mamdani
para comparar o que o viajante pede com o que cada destino oferece em seis critérios. O sistema foi reimplementado do
zero, e os 20 destinos com notas compiladas à mão foram substituídos por um *banco vivo* de 534 destinos
brasileiros, em 27 unidades da federação, em que cada um dos 16.870 valores registra fonte, método, evidência e
grau de confiança. Ao modelo do artigo foram acrescentadas oito alterações, cada uma com uma chave liga/desliga, entre
elas a fuzzificação não singleton guiada pela confiança do dado, regras de veto e uma versão hierárquica com
80 regras. Numa avaliação às cegas com personas registradas antes do teste, o modelo do artigo e o modelo
ajustado recomendaram cerca de 1,5 ponto acima de destinos sorteados (escala de 1 a 5), mas empataram entre si
(+0,06; p = 0,883).

**Palavras-chave:** lógica fuzzy; inferência de Mamdani; sistemas de recomendação; turismo; qualidade de dados.

---

## 1. Introdução

Recomendar um destino turístico é um problema de decisão com critérios vagos: o viajante quer um lugar “bonito”,
“seguro” e “que caiba no orçamento”, e cada destino atende a esses critérios em algum grau. A lógica fuzzy [7] é
adequada a esse tipo de problema porque representa termos como “seguro” ou “barato” por funções de pertinência e
combina os critérios por regras linguísticas.

Khan et al. (2017) [3] propuseram um sistema desse tipo: seis entradas, inferência de Mamdani [4] e uma saída de 0 a
20, testado com 20 destinos de Bangladesh cujas notas foram compiladas à mão a partir de fóruns e contatos. A Parte 1
deste trabalho apresentou o artigo; a primeira etapa da Parte 2 o reimplementou e propôs versões alteradas (M1 a M4).
O limite dessa etapa estava nos dados: com 20 destinos de notas inventadas, os testes mostravam quanto os modelos
diferiam, mas não se recomendavam bem.

Esta segunda etapa responde a uma pergunta mais simples: *o método do artigo funciona com destinos de verdade?* Para
isso, o trabalho tem três frentes:

1. um **banco vivo** de destinos brasileiros, em que nenhum valor é inventado ([Seção 3](#3-coleta-de-dados-o-banco-vivo));
2. o **modelo do artigo** reimplementado, com oito alterações que podem ser ligadas e desligadas uma a uma ([Seção 2](#2-o-modelo-fuzzy));
3. uma **avaliação às cegas**, que mede se as recomendações são boas, e não apenas diferentes ([Seção 4](#4-avaliação)).

## 2. O modelo fuzzy

### 2.1 Variáveis de entrada e saída

Cada entrada mede a *distância* entre o que o viajante pede ($`p`$) e o que o destino oferece ($`o`$), em escalas de
0 a 10. Quanto menor a distância, melhor o destino para aquela pessoa:

```math
x_{\text{tipo}} = 10 - o_{\text{tipo}}, \qquad
x_{\text{bel}} = \lvert p_{\text{bel}} - o_{\text{bel}} \rvert, \qquad
x_{\text{seg}} = \lvert p_{\text{seg}} - o_{\text{seg}} \rvert,
```

```math
x_{\text{inf}} = \Bigl\lvert \bigl(p_{\text{ac}} + p_{\text{tr}} + 10k\bigr) - \Bigl(o_{\text{ac}} + o_{\text{tr}} + \sum_{j=1}^{k} o_{\text{at},j}\Bigr) \Bigr\rvert, \qquad
x_{\text{orç}} = \frac{B - C}{\text{câmbio}}, \qquad
x_{\text{pas}} = o_{\text{pas},m},
```

em que $`o_{\text{tipo}}`$ é a nota do destino no tipo pedido (praia, serra, natureza ou cidade), “ac” e “tr” são
acomodação e transporte, $`k`$ é o número de atividades pedidas (trilha, mergulho, barco, esporte radical, vida
noturna), $`B`$ é o orçamento, $`C = (d + q)\cdot D \cdot P`$ é o custo da viagem (diária $`d`$ mais passeio $`q`$,
por $`D`$ dias e $`P`$ pessoas) e $`o_{\text{pas},m}`$ é a nota do destino para a modalidade de viagem $`m`$
(sozinho, casal, família ou amigos). A Tabela 1 resume as variáveis, e a Figura 1 mostra as funções de pertinência
publicadas no artigo.

**Tabela 1.** Variáveis do modelo. Os termos vão do pior para o melhor, e o peso de cada termo é a sua posição.

| Variável | Universo | Termos linguísticos | Pesos |
|---|---|---|:---:|
| Tipo | [0, 10] | BaixaSim, Moderada, AltaSim | 1–3 |
| Beleza | [0, 10] | Baixa, Moderada, Alta | 1–3 |
| Segurança | [0, 10] | ExtInseguro, AltInseguro, ModSeguro, AltSeguro, ExtSeguro | 1–5 |
| Orçamento | [−500, 500] US$ | Inacessível, Moderado, Altamente | 1–3 |
| Infraestrutura | [0, 10] | Baixa, Média, Alta | 1–3 |
| Passeio | [0, 10] | Pouco, Compatível, Perfeito | 1–3 |
| **Score (saída)** | [0, 20] | MuitoBaixo, Baixo, Médio, Alto, MuitoAlto | — |

<p align="center"><img src="modelo_fuzzy/resultados/figuras/f1_pertinencias.png" width="100%"></p>

<p align="center"><b>Figura 1.</b> Funções de pertinência das seis entradas e da saída (do artigo) e da entrada de clima (acrescentada pelo grupo).</p>

### 2.2 Base de regras e inferência

Com cinco entradas de três termos e a segurança com cinco, a base completa tem $`3^5 \times 5 = 1.215`$
regras. O artigo publica as variáveis, as funções de pertinência e os pesos, mas **não publica as regras**. O
consequente de cada regra $`r`$ foi inferido pela soma dos pesos $`w_i`$ dos termos do antecedente, dividida em cinco
faixas iguais:

```math
S_r = \sum_{i} w_i(r), \qquad
k_r = \mathrm{arred}\!\left(4 \cdot \frac{S_r - S_{\min}}{S_{\max} - S_{\min}}\right),
```

e a regra $`r`$ conclui o $`k_r`$-ésimo termo da saída (de MuitoBaixo a MuitoAlto). A inferência segue Mamdani: a
força de cada regra é o mínimo das pertinências do antecedente, a implicação corta o termo de saída nessa altura, a
agregação toma o máximo e a saída é defuzzificada pelo centróide:

```math
\alpha_r = \min_i \mu_{A_i^r}(x_i), \qquad
\mu(y) = \max_r \min\bigl(\alpha_r, \mu_{B_{k_r}}(y)\bigr), \qquad
y^{*} = \frac{\int y\, \mu(y)\, dy}{\int \mu(y)\, dy}.
```

O motor foi escrito do zero em Python e NumPy, sem biblioteca de lógica fuzzy, para que cada passo possa ser
conferido (Figura 2). A hipótese do consequente reproduz a replicação da primeira etapa em 8 de 8
casos; contra os scores publicados no artigo, o erro quadrático médio é de 2,15 pontos na escala de 0 a 20.

```mermaid
flowchart LR
    E["Preferências<br/>e destino"] --> F["Fuzzificação<br/><small>graus nos termos</small>"]
    F --> R["1.215 regras<br/><small>mínimo, máximo</small>"]
    R --> D["Centróide<br/><small>score de 0 a 20</small>"]
```

<p align="center"><b>Figura 2.</b> Fluxo de uma recomendação: cada destino recebe um score, e o ranking ordena os destinos por ele.</p>

### 2.3 As oito alterações

O modelo final é o do artigo mais oito alterações, cada uma com uma chave liga/desliga (Tabela 2). Com todas
desligadas tem-se a variante **artigo**, que é a replicação; com todas ligadas, a variante **ajustado**. Assim, o efeito
de cada alteração pode ser medido isoladamente.

**Tabela 2.** Alterações propostas pelo grupo e a sua motivação.

| Chave | O que muda | Motivação |
|---|---|---|
| `pelo_menos` | Beleza, segurança e infraestrutura usam $`\max(0, p - o)`$: superar o pedido não tira pontos | falha do artigo |
| `orcamento_pct` | Folga do orçamento em proporção, $`(B - C)/B`$, e não em dólares | falha do artigo |
| `tipo_min` | Com dois tipos pedidos, vale o mais fraco: $`10 - \min(o_1, o_2)`$ (E fuzzy) | erro observado |
| `tipo_veto` | Regra de veto: SE tipo é BaixaSim ENTÃO score é MuitoBaixo | erro observado |
| `luxo_veto` | Para quem pede luxo, destino sem oferta de luxo é vetado | erro observado |
| `clima` | Nova entrada: $`\mathrm{clip}(10 - \text{chuva}_m/30,\ 0,\ 10)`$, chuva do mês da viagem | dado novo do banco |
| `incerteza` | A confiança do dado vira a largura do número fuzzy de entrada | dado novo do banco |
| `hierarquia` | Três subsistemas e um final (80 regras) no lugar do sistema único | legibilidade |

**Incerteza.** Cada valor do banco tem uma confiança $`c \in [0, 1]`$. Com a chave `incerteza`, uma entrada de valor
$`v`$ deixa de ser um número exato (singleton) e vira o número fuzzy triangular $`\tilde{x} = (v - w,\ v,\ v + w)`$,
cujo grau em cada termo $`A`$ é calculado pela fuzzificação não singleton [5]:

```math
w = 0{,}3\,(u_{\max} - u_{\min})(1 - c), \qquad
\mu_A(\tilde{x}) = \sup_{x} \min\bigl(\mu_{\tilde{x}}(x), \mu_A(x)\bigr).
```

Um dado oficial ($`c \approx 1`$) entra como no artigo; uma nota estimada com confiança 0,4 entra como uma faixa de
±1,8 ponto na escala de 0 a 10.

**Vetos.** Na soma dos pesos, critérios fortes compensam um critério ausente: um destino sem praia, mas bonito e
seguro, aparecia no topo para quem pedia praia. Com `tipo_veto`, toda regra ganha a condição “E tipo NÃO é BaixaSim”, e
uma regra nova leva o score a MuitoBaixo quando o tipo pedido falta. O `luxo_veto` faz o mesmo para quem pede luxo num
destino sem hospedagem de luxo; as duas condições se combinam pelo OU fuzzy (máximo).

**Hierarquia.** Como a lógica inferida é uma soma de pesos, ela pode ser feita por partes [6]. As entradas se agrupam
em três perguntas, cada subsistema devolve uma nota de 0 a 10 em três níveis, e a etapa final dá a cada grupo um peso
proporcional ao que ele somava no artigo, o que preserva o peso maior da segurança (Figura 3). São 27 + 9 + 15 + 27 =
78 regras, mais as duas de veto, contra 3.647 num sistema único com clima. O custo é que só há interação entre
variáveis do mesmo grupo.

```mermaid
flowchart LR
    tipo --> A["<b>Atratividade</b> (27 regras)<br/><small>é o que eu quero, no mês que vou?</small>"]
    beleza --> A
    clima --> A
    orcamento["orçamento"] --> V["<b>Viabilidade</b> (9 regras)<br/><small>dá para pagar e tem estrutura?</small>"]
    infraestrutura --> V
    seguranca["segurança"] --> W["<b>Bem-estar</b> (15 regras)<br/><small>é seguro e combina comigo?</small>"]
    passeio --> W
    A --> FIN["<b>Final</b><br/>(27 regras)"]
    V --> FIN
    W --> FIN
    FIN --> S["score<br/>0 a 20"]
```

<p align="center"><b>Figura 3.</b> Modelo hierárquico: três subsistemas de primeira etapa e um final.</p>

## 3. Coleta de dados: o banco vivo

O banco tem 534 destinos em 27 unidades da federação, tirados de uma fila de 3.726 municípios do Mapa
do Turismo Brasileiro, em ordem de prioridade. Ele segue três princípios:

- **nada é inventado**: todo valor tem fonte, ou o campo fica vazio, com o motivo registrado;
- **o que pode ser medido é medido**, por scripts que podem ser rodados de novo, com as respostas das APIs guardadas em cache;
- **tudo é datado**, para que o banco possa ser revisto e comparado ao longo do tempo (por isso “vivo”).

### 3.1 Formato

Cada destino é um arquivo JSON (`banco_vivo/destinos/<UF>-<nome>.json`) com cerca de 30 atributos. Cada atributo
guarda o valor, a unidade, o método de obtenção, a confiança, as fontes e uma evidência curta. Um exemplo real, a
beleza de Bonito (MS):

```json
{
  "beleza": {
    "valor": 8,
    "unidade": "nota_0_10",
    "metodo": "estimado_llm",
    "confianca": 0.5,
    "fontes": [
      {
        "url": "https://pt.wikipedia.org/wiki/Bonito_(Mato_Grosso_do_Sul)",
        "titulo": "Bonito (Mato Grosso do Sul) – Wikipédia",
        "acesso": "2026-11-13"
      }
    ],
    "evidencia": "Destaque nacional: MTur a listou entre os 10 destinos mais procurados em 2024; sem título UNESCO nem lista internacional verificada.",
    "coletado_em": "2026-11-13"
  }
}
```

A confiança segue uma escala fixa: de 0,9 a 1,0 para dado oficial ou medido sem ambiguidade; de 0,6 a 0,8 para duas
ou mais fontes consistentes; de 0,3 a 0,5 para uma única fonte ou julgamento a partir de descrições. Abaixo de 0,3, o
valor não é registrado. As notas de 0 a 10 seguem rubricas escritas no contrato do banco
([`banco_vivo/ESQUEMA.md`](banco_vivo/ESQUEMA.md)); na rubrica de presença, por exemplo, 10 significa “principal
atrativo”, 7 “presente e relevante”, 4 “secundário” e 0 “ausente”.

### 3.2 Fontes

A Tabela 3 mostra de onde vem cada grupo de atributos. Os dados medidos vêm de APIs abertas; as notas são dadas pela
rubrica a partir de páginas da web citadas; os preços são os observados na web.

**Tabela 3.** Atributos do banco e a sua origem.

| Atributos | Origem |
|---|---|
| População, homicídios por 100 mil habitantes, categoria turística | IBGE, Ipea, Ministério do Turismo |
| Chuva e temperatura mensais | Open-Meteo e INMET (médias de 10 anos ou mais) |
| Distância ao aeroporto; número de hospedagens e restaurantes | ANAC; OpenStreetMap |
| Tipo (praia, serra, natureza, cidade), beleza, segurança percebida, qualidade da hospedagem, acesso, atividades, adequação a cada modalidade de viagem | Notas pela rubrica, a partir de páginas da web citadas |
| Diárias (econômico, moderado e luxo; baixa e alta temporada), preço de passeio, meses de alta temporada | Preços observados na web; os ausentes são completados por seis regras fixas |

### 3.3 Processo de coleta

A fila foi dividida em lotes de 20 destinos. Cada lote foi coletado por uma sessão de um assistente de IA (modelo de
linguagem) guiada por um prompt fixo ([`prompts/prompt_coleta.md`](prompts/prompt_coleta.md)), em quatro passos:

1. **dados medidos**: scripts Python consultam as APIs e guardam as respostas cruas em cache (`banco_vivo/brutos/`), para reprocessar sem baixar de novo;
2. **pesquisa web**: leitura de páginas sobre cada destino, com as notas dadas pela rubrica e os preços observados, sempre com fonte e evidência;
3. **custos derivados**: um script completa os preços ausentes com regras iguais para todos os destinos; por exemplo, a diária de alta temporada ausente é a de baixa multiplicada pela razão entre alta e baixa do próprio destino ou, na falta dela, pela mediana do banco;
4. **controle de qualidade** e entrega por *pull request*, com validação automática.

A Tabela 4 mostra a composição do banco por método de obtenção. Os 16.870 valores somam 32.315 citações de
866 sites diferentes.

**Tabela 4.** Valores do banco por método de obtenção.

| Método | Descrição | Valores | % | Confiança média |
|---|---|---:|---:|:---:|
| `estimado_llm` | Nota dada a partir de textos da web, seguindo uma rubrica escrita | 9.069 | 53,8% | 0,42 |
| `medido_api` | Calculado por script a partir de API aberta | 2.668 | 15,8% | 0,80 |
| `pesquisa_web` | Número lido em páginas da web (preços, temporada) | 2.667 | 15,8% | 0,36 |
| `derivado` | Calculado por regra fixa a partir de outros valores | 1.398 | 8,3% | 0,30 |
| `oficial` | Dado de órgão público (IBGE, Ipea, MTur) | 1.068 | 6,3% | 0,90 |

### 3.4 Controle de qualidade

- **Validador** (`validar.py`): confere cada arquivo contra o contrato do banco (atributos, unidades, faixas de confiança, fontes, regras de rubrica) e roda automaticamente antes de qualquer alteração entrar no repositório.
- **Alertas de coerência** (`qualidade.py`): cruzam uma nota estimada com um dado medido, como segurança percebida alta num município com taxa de homicídios alta. Os 110 alertas foram revisados um a um.
- **Reavaliação às cegas** (`reavaliar.py`): atributos sorteados foram avaliados de novo sem acesso à nota original. Em 894 reavaliações, a diferença média foi de 0,59 ponto, e 91% ficaram a até 1 ponto. Isso mede a consistência da rubrica, não o acerto.
- **Fontes proibidas**: o jornal O Povo veda o uso do seu conteúdo por IA; os registros que o citavam foram refeitos, e a validação automática recusa qualquer nova citação a ele.

### 3.5 Do banco às entradas do modelo

Algumas ofertas $`o`$ combinam uma nota com um dado medido, pela média ponderada pela confiança:

```math
o_{\text{seg}} = \mathrm{comb}\Bigl(\text{percepção},\ 10 - \tfrac{h}{10}\Bigr), \quad
o_{\text{ac}} = \mathrm{comb}\Bigl(\text{qualidade},\ \tfrac{10 \log_{10}(1 + n_h)}{\log_{10} 1001}\Bigr), \quad
o_{\text{tr}} = \mathrm{comb}\Bigl(\text{acesso},\ 10 \bigl(1 - \tfrac{\text{km}}{300}\bigr)\Bigr),
```

em que $`h`$ é a taxa de homicídios por 100 mil habitantes, $`n_h`$ o número de hospedagens no OpenStreetMap e km a
distância ao aeroporto, todos limitados a [0, 10], e $`\mathrm{comb}(v_1, v_2) = (c_1 v_1 + c_2 v_2)/(c_1 + c_2)`$.
A confiança da entrada é a média das confianças usadas; um dado ausente vira a mediana do banco com confiança 0, ou
seja, o número fuzzy mais largo possível. Dos 534 destinos, 31 ficam fora do ranking por terem dados
ausentes demais (quase sempre o preço da hospedagem), e entram 503.

## 4. Avaliação

### 4.1 Protocolo

Os testes usam os 503 destinos válidos e três conjuntos de viajantes: 8 personas fictícias de desenvolvimento,
com história e preferências; 8 personas de validação; e 100 perfis sorteados. As personas de validação foram
registradas no repositório *antes* de o modelo rodar com elas, para que os ajustes não fossem feitos sob medida para o
teste.

Medir se dois modelos dão rankings diferentes é fácil; o difícil é saber qual recomenda melhor. Para isso foi feita
uma **avaliação às cegas**: para cada persona, juntam-se o top-5 do modelo ajustado, o top-5 do modelo do artigo e
cinco destinos sorteados, embaralhados. Um avaliador vê apenas a descrição da persona e o nome e a UF de cada destino,
sem saber de onde ele veio, e dá uma nota de 1 a 5. Os avaliadores são dois modelos de linguagem de tamanhos
diferentes [8], que concordam bem entre si (kappa ponderado quadrático [1] de 0,83; 96% das notas a até 1
ponto). As diferenças são testadas por permutação pareada por persona [2].

### 4.2 Resultado principal

A Tabela 5 e a Figura 4 mostram as notas nas personas de validação. Os dois modelos ficam cerca de 1,5 ponto
acima dos destinos sorteados (+1,51, p = 0,016, e +1,45, p = 0,008), mas a diferença
entre eles é pequena e não significativa. Nas personas de desenvolvimento, o modelo ajustado tinha ficado +0,51
ponto à frente (p = 0,047); nas de validação, a vantagem desapareceu. Ela era, portanto, efeito de ter ajustado o
modelo olhando aqueles casos.

**Tabela 5.** Nota média às cegas nas personas de validação (escala de 1 a 5).

| Avaliador | Top-5 ajustado | Top-5 artigo | Sorteados | Ajustado − artigo |
|---|:---:|:---:|:---:|:---:|
| Haiku | 3,35 | 3,40 | 2,05 | −0,05 (p = 0,906) |
| Sonnet | 3,40 | 3,23 | 1,68 | +0,17 (p = 0,703) |
| **Média** | **3,38** | **3,31** | **1,86** | **+0,06 (p = 0,883)** |

<p align="center"><img src="modelo_fuzzy/resultados/figuras/f8_e6v_validacao.png" width="68%"></p>

<p align="center"><b>Figura 4.</b> Notas às cegas nas personas de validação, por avaliador.</p>

### 4.3 Demais experimentos

A Tabela 6 resume os sete experimentos. Os detalhes, com tabelas e figuras, estão em
[`modelo_fuzzy/RESULTADOS.md`](modelo_fuzzy/RESULTADOS.md).

**Tabela 6.** Os sete experimentos.

| | Pergunta | Resultado |
|---|---|---|
| E1 | O código reproduz a replicação anterior? | 8 de 8 casos iguais |
| E2 | Dados reais mudam a resposta? | Com os mesmos 20 destinos, o 1º lugar mudou em 6 de 8 personas |
| E3 | Quanto cada alteração muda o ranking? | As oito juntas mudam o 1º lugar em 82% dos perfis |
| E4 | O que a incerteza faz? | Muda o 1º lugar em 64% dos perfis, mas não pune sozinha o dado incerto (correlação de −0,16) |
| E5 | O banco muda com o tempo? | Após duas correções de rubrica, 49 valores mudaram, e o 1º lugar se manteve em 94% dos perfis |
| E6 | Avaliação às cegas, personas de desenvolvimento | Ajustado − artigo = +0,51 (p = 0,047) |
| E6-V | Avaliação às cegas, personas de validação | Empate: +0,06 (p = 0,883) |
| E7 | Quanto custa a hierarquia? | 80 regras contra 3.647, com ordem quase igual (τ de Kendall médio de 0,97) |

## 5. Conclusões e limitações

O método do artigo funciona com destinos reais: recomenda bem acima do acaso. Também é viável montar um banco de
centenas de destinos com fonte e confiança em cada valor. Não há evidência, porém, de que as alterações do grupo
melhorem a recomendação: elas corrigem erros concretos, mas empataram com o modelo original no teste justo. As
principais limitações são:

- 54% dos valores são notas estimadas a partir de textos, com confiança média de 0,42;
- os modelos de linguagem que estimaram as notas são da mesma família dos que julgaram as recomendações e podem repetir os mesmos erros; ainda não houve avaliação com pessoas;
- as personas são fictícias, oito por teste;
- as regras do artigo foram inferidas, e as conversões (por exemplo, os 300 km até o aeroporto) são escolhas do grupo;
- só 14% da fila foi coletada.

Os próximos passos naturais são testar com pessoas, criar personas novas a cada rodada de ajustes, continuar a coleta
e acrescentar atributos que hoje faltam, como “cidade histórica” e “mar de águas claras”.

## 6. Reprodução

Todo o trabalho está neste repositório, e a Tabela 7 mostra a organização. Com Python 3.12 ou mais novo, NumPy e Matplotlib, os principais comandos (a partir da raiz do repositório) são:

```bash
python3 frontend/servidor.py              # sobe a interface web em http://127.0.0.1:8000
python3 banco_vivo/scripts/validar.py     # valida o banco contra o ESQUEMA
cd modelo_fuzzy
python3 testes/rodar_testes.py            # testes do modelo
python3 experimentos.py                   # E1 a E7: tabelas, figuras e RESULTADOS.md
```

Para subir a **interface web (frontend)** com o simulador fuzzy, painel de experimentos e explorador do banco vivo, execute `python3 frontend/servidor.py` na raiz do repositório e abra **http://127.0.0.1:8000** no navegador (para escolher outra porta, use `python3 frontend/servidor.py --porta 8080`; mais detalhes em [`frontend/README.md`](frontend/README.md)).

**Tabela 7.** Organização do repositório.

| Pasta | Conteúdo |
|---|---|
| [`banco_vivo/`](banco_vivo/) | Os destinos, a fila, os scripts de coleta e validação, o controle de qualidade, as cópias datadas do banco (`snapshots/`) e o cache das fontes (`brutos/`); contrato em [`ESQUEMA.md`](banco_vivo/ESQUEMA.md) |
| [`modelo_fuzzy/`](modelo_fuzzy/) | Motor Mamdani (`fuzzy.py`), modelo e chaves (`modelo.py`), leitura do banco (`banco.py`), experimentos, testes e resultados |
| [`frontend/`](frontend/) | Interface web: simulador com as chaves, painel dos experimentos e explorador do banco com mapa |
| [`apresentacao/`](apresentacao/) | Slides da apresentação final |
| [`prompts/`](prompts/) | O prompt fixo usado na coleta |

## Referências

1. COHEN, J. Weighted kappa: nominal scale agreement provision for scaled disagreement or partial credit. **Psychological Bulletin**, v. 70, n. 4, p. 213–220, 1968.
2. GOOD, P. I. **Permutation, parametric and bootstrap tests of hypotheses**. 3. ed. New York: Springer, 2005.
3. KHAN, H. et al. Tourist spot recommendation system using fuzzy inference system. In: INTERNATIONAL CONFERENCE ON NATURAL COMPUTATION, FUZZY SYSTEMS AND KNOWLEDGE DISCOVERY, 13., 2017, Guilin. **Proceedings** [...]. Piscataway: IEEE, 2017. p. 1532–1539.
4. MAMDANI, E. H.; ASSILIAN, S. An experiment in linguistic synthesis with a fuzzy logic controller. **International Journal of Man-Machine Studies**, v. 7, n. 1, p. 1–13, 1975.
5. MOUZOURIS, G. C.; MENDEL, J. M. Nonsingleton fuzzy logic systems: theory and application. **IEEE Transactions on Fuzzy Systems**, v. 5, n. 1, p. 56–71, 1997.
6. RAJU, G. V. S.; ZHOU, J.; KISNER, R. A. Hierarchical fuzzy control. **International Journal of Control**, v. 54, n. 5, p. 1201–1216, 1991.
7. ZADEH, L. A. Fuzzy sets. **Information and Control**, v. 8, n. 3, p. 338–353, 1965.
8. ZHENG, L. et al. Judging LLM-as-a-judge with MT-Bench and Chatbot Arena. In: CONFERENCE ON NEURAL INFORMATION PROCESSING SYSTEMS, 37., 2023, New Orleans. **Advances in Neural Information Processing Systems** 36. [S. l.]: Curran Associates, 2023.
