# Modelo fuzzy: Khan et al. (2017) com as alterações do grupo

Este modelo replica o sistema de recomendação turística de Khan et al. (2017), *Tourist Spot
Recommendation System Using Fuzzy Inference System*, com poucas alterações decididas pelo grupo.
Cada alteração tem uma chave liga/desliga. O modelo é testado contra o banco de destinos brasileiros
de `banco_vivo/`.

## O que é publicado e o que é inferido

| Publicado no artigo | Inferido por nós |
|---|---|
| As 6 variáveis e as equações de entrada | O consequente de cada regra: **as 1215 regras não são publicadas** |
| As funções de pertinência | Hipótese: consequente = soma dos pesos do antecedente, dividida em 5 faixas iguais |
| Os pesos dos termos (1 a 3; segurança 1 a 5) | |
| A saída "score" de 0 a 20, defuzzificada pelo centróide | |

O artigo tem uma contradição conhecida: Bandarban tem a mesma entrada nos dois experimentos e recebeu
11,54 e 9,47. Não a corrigimos.

## Como rodar

Python 3 com numpy e matplotlib. Rode de dentro de `modelo_fuzzy/`:

```
python testes/rodar_testes.py             # testes (sem pytest; com pytest: python -m pytest testes)
python experimentos.py                    # E1 a E7, CSVs, figuras e RESULTADOS.md
python experimentos.py e2 e7              # só alguns experimentos
python experimentos.py --fixture          # força a fixture fictícia
python experimentos.py resumo_avaliacao   # resume as notas do E6 (resultados/e6/notas_*.csv)
```

Se `banco_vivo/destinos/` tiver arquivos, os experimentos usam o banco vivo; se não, usam os
3 destinos **fictícios** de `testes/fixtures/` e avisam disso no terminal e no RESULTADOS.md.

## Arquivos

| Arquivo | O que faz |
|---|---|
| `fuzzy.py` | Motor Mamdani: funções de pertinência, fuzzificação singleton e não-singleton, regras pela soma dos pesos (enumeração e convolução max-min), agregação e centróide |
| `modelo.py` | Variáveis e pertinências do artigo, as 8 chaves (`CHAVES`, `ARTIGO`, `AJUSTADO`, `config`), equações de entrada, sistema único e hierárquico |
| `banco.py` | Leitura do banco vivo e do banco manual, conversões, dados ausentes, perfis de teste e sorteados |
| `experimentos.py` | E1 a E7; grava `resultados/*.csv`, `resultados/figuras/*.png` e `RESULTADOS.md` |
| `dados/casos_artigo.json` | Os casos publicados em Khan et al. (2017), usados na replicação (E1) |
| `dados/destinos_manual.json` | Os 20 destinos do banco manual anterior, usados na comparação com o banco vivo (E2) |
| `dados/perfis_teste.json` | As 8 personas de teste (**fictícias**), com história, personalidade e preferências |
| `dados/personas/` | Os retratos das personas (`<id>.svg`) |
| `testes/test_modelo.py` | Testes (E1, convolução = enumeração, conversões, c = 1 igual a singleton, contagem de regras, fixture...) |
| `testes/fixtures/` | 3 destinos fictícios (UF "ZZ") no formato do ESQUEMA |
| `RESULTADOS.md` | Resultados em linguagem simples (gerado por `experimentos.py`) |

## As duas variantes

- **artigo** (todas as chaves desligadas): um sistema único, com 6 entradas e 1215 regras. É a replicação.
- **ajustado** (todas as chaves ligadas): o padrão do grupo. Para ligar uma chave de cada vez, use
  `config(ARTIGO, clima=True)`.

| Chave | O que muda | Artigo |
|---|---|---|
| `pelo_menos` | beleza, segurança e infraestrutura usam `max(0, pedido − oferecido)`. Um destino melhor que o pedido não perde pontos. As pertinências não mudam | `\|pedido − oferecido\|` |
| `orcamento_pct` | `(orçamento − custo)/orçamento`, universo de −0,5 a 0,5, com os termos do artigo ÷ 1000 | `(orçamento − custo)` em US$ (R$ 5,50), universo de −500 a 500 |
| `tipo_min` | tipo composto = `10 − min(s1, s2)`, o E fuzzy: corrige a escala sem deixar um tipo ausente ser compensado pelo outro (antes era a média, `tipo_media`) | `20 − (s1 + s2)`, que passa de 10 e é cortado |
| `tipo_veto` | regra de veto: toda regra ganha "E tipo NÃO é BaixaSim", e uma regra nova diz "SE tipo é BaixaSim ENTÃO score é MuitoBaixo". Um destino sem o tipo pedido (déficit de 7 a 10; com `tipo_min`, nota 3 ou menos no tipo mais fraco) vai para score ≈ 4, em vez de ser compensado pela soma dos pesos | (não existe: a soma dos pesos deixa beleza e segurança compensarem o tipo errado) |
| `luxo_veto` | 2ª condição de veto, só para o estilo luxo: "SE o destino não tem oferta de luxo ENTÃO score é MuitoBaixo", combinada com a do tipo pelo OU fuzzy (máximo). A oferta de luxo é 0 quando a diária de luxo ≤ a moderada (regra R1 dos custos) e, nos outros casos, a nota R4 da hospedagem; SemLuxo = trap(0, 0, 6, 8) | (não existe: luxo inexistente vira luxo barato, sobra orçamento e isso compensa a hospedagem fraca) |
| `clima` | nova entrada `clip(10 − chuva_do_mês/30, 0, 10)`, com Ruim, Regular e Bom (pesos 1 a 3) | (não existe) |
| `incerteza` | a confiança `c` vira a largura do número fuzzy de entrada (fuzzificação não-singleton) | entrada singleton |
| `hierarquia` | 3 subsistemas + 1 final (78 regras) | sistema único (1215 regras; 3645 com clima) |

**Equações comuns às duas variantes:**
- infraestrutura = `(acom_pedida + transp_pedido + 10·k) − (acom + transp + Σ notas das k atividades pedidas)`;
- custo = diária por pessoa (estilo, temporada) × dias × pessoas. A temporada é sim/não: é alta se o
  mês da viagem está em `temporada.meses_alta`;
- passeio = nota do destino para o perfil de viagem.

**Incerteza:** a entrada de valor `v` e confiança `c` vira o triângulo `(v − w, v, v + w)`, e o grau
em cada termo é `max_x min(μ_entrada(x), μ_termo(x))`, calculado na grade do universo. A largura é
`w = 30% do universo × (1 − c)`: dá `3·(1 − c)` nas escalas de 0 a 10 e `0,3·(1 − c)` no orçamento
em %. No orçamento em US$, que só aparece se `incerteza` for ligada sem `orcamento_pct`, a mesma regra
dá `300·(1 − c)`. Com `c = 1`, `w = 0` e volta ao caso do artigo (há teste para isso). A confiança de
uma entrada derivada é a média das confianças dos atributos usados.

### A hierarquia

```
 tipo ─────┐
 beleza ───┼─► ATRATIVIDADE (27 regras; 9 sem clima) ── 0 a 10 ──┐
 clima ────┘   "é o que eu quero, no mês que vou?"              │
                                                                 │
 orçamento ──────┬─► VIABILIDADE (9 regras) ─────────── 0 a 10 ──┼─► FINAL (27 regras) ─► score 0 a 20
 infraestrutura ─┘   "dá pra pagar e tem estrutura?"            │
                                                                 │
 segurança ─┬─► BEM-ESTAR (15 regras) ───────────────── 0 a 10 ──┘
 passeio ───┘   "é seguro e combina comigo?"

 Total: 27 + 9 + 15 + 27 = 78 regras (60 sem clima), contra 3645 (1215 sem clima) num sistema único.
 Com `tipo_veto` e `luxo_veto`, mais 2 regras de veto, que agem sobre o score final.
```

- **A lógica é a mesma do artigo:** as pertinências são as do artigo, e o consequente vem da soma
  dos pesos. Muda só a organização: como a lógica inferida é uma soma de pesos, a soma pode ser feita
  por partes.
- **1ª etapa:** o consequente é a soma dos pesos dividida em 3 faixas iguais,
  `arredonda((s − s_min)/(s_max − s_min) · 2)`. A saída vai de 0 a 10, com Baixa trap(0, 0, 2, 5),
  Média tri(2, 5, 8) e Alta trap(5, 8, 10, 10), defuzzificada pelo centróide.
- **Etapa final:** cada grupo entra com esses 3 termos, com peso = nível (1, 2, 3) × (peso máximo que
  o grupo somava no artigo ÷ 3). Os multiplicadores são: Atratividade 9/3 (6/3 sem clima),
  Viabilidade 6/3 e Bem-estar 8/3. Isso preserva o peso maior que o artigo dá à segurança. O
  consequente é a soma dividida em 5 faixas, e a saída de 0 a 20 usa os termos do artigo.
- **A `incerteza` só vale na 1ª etapa:** os valores intermediários são números comuns.
- **O que se perde:**
  - só há interação entre variáveis do mesmo grupo (não dá para escrever "segurança baixa E orçamento
    folgado…");
  - o agrupamento foi escolha do grupo;
  - cada etapa intermediária resume a informação em 3 níveis;
  - o centróide de uma saída intermediária nunca chega a 0 nem a 10.

  O E7 mede quanto isso muda o ranking.

### Convolução max-min (desempenho)

O consequente depende só da soma dos pesos. Por isso, a maior força de disparo para cada soma pode ser
montada variável por variável:

```
forca[soma + peso] = max(forca[soma + peso], min(forca[soma], grau))
```

Assim, não é preciso percorrer as 3645 combinações. O resultado é idêntico ao da enumeração explícita
(`fuzzy.forca_por_soma_enumerando`); os testes comparam os dois em graus aleatórios e no modelo
inteiro. O E7 mede o tempo dos dois jeitos.

**Arredondamento:** usamos 0,5 → 1 (`fuzzy.arredonda`). O `round()` do Python arredonda 0,5 para o
número par, o que deixaria as faixas assimétricas. Isso só faz diferença quando há somas exatamente no
meio de duas faixas (por exemplo, 5 somas em 3 faixas); a replicação (E1) não é afetada.

## Do banco aos números do modelo

Os dois bancos viram a mesma representação: `valores[atributo] = (valor, confiança)`.

**Banco manual** (`dados/destinos_manual.json`, 20 destinos do protótipo anterior, usados na comparação do E2):
- confiança 1 em tudo, sem clima;
- a diária alta é `diaria × fator_alta`;
- o id é `<UF>-<slug do nome>`, como no banco vivo, para casar os destinos no E2. Se o id não bater,
  o E2 tenta UF + nome.

**Banco vivo** (formato de `banco_vivo/ESQUEMA.md`):

| Entrada (0 a 10) | Conversão |
|---|---|
| Acomodação | média ponderada pela confiança de `infra.acomodacao_qualidade` e `10·log10(1 + hospedagens_osm)/log10(1001)`, limitada a 10 (1000 hospedagens ou mais = 10) |
| Transporte | média ponderada de `transporte.acesso` e `10·(1 − aeroporto_km/300)`, limitada a [0, 10] (300 km ou mais = 0) |
| Segurança do destino | média ponderada de `seguranca.percepcao_turista` e `10 − taxa_homicidios/10`, limitada a [0, 10] (100 por 100 mil ou mais = 0) |
| Tipos, beleza, atividades, passeio | o valor do atributo, como está |
| Custo | `custo.diaria.<estilo>.<baixa\|alta>` × dias × pessoas |
| Clima | a chuva do mês da viagem em `clima.chuva_mm_mensal` |

**Decisões nossas** (os ajustes ao que foi pedido, com a justificativa):
- **Uma das duas fontes de uma entrada derivada falta:** o valor vem só da outra, e a confiança é a
  média com a fonte ausente contando como 0 (por exemplo, a Vila da fixture fica com transporte de
  confiança 0,2). Assim, a falta de uma fonte aparece na incerteza sem descartar o dado que existe.
- **Registro sem `confianca`** (o ESQUEMA exige o campo): usamos 0,3, o mínimo aceito.
- **Lista de chuva sem 12 valores:** é tratada como ausente.

**Dado ausente:**
- imputamos a mediana do banco para aquele atributo, com **confiança 0**. Com a chave `incerteza`, isso
  vira o número fuzzy mais largo possível;
- para os meses de alta temporada, a "mediana" são os meses que são de alta em pelo menos metade dos
  destinos; para a chuva, a mediana é calculada mês a mês;
- se nenhum destino tiver o atributo, usamos um valor neutro: 5 nas notas, a mediana das outras
  diárias nos custos, 100 mm em cada mês na chuva e nenhum mês de alta;
- o destino é marcado como **incompleto**. Se tiver **mais de 2** atributos imputados, sai dos
  rankings e vai para `resultados/excluidos.csv`, com o motivo.

**Desempate no ranking:** scores iguais até a 3ª casa são resolvidos pela maior confiança média das
entradas e, depois, pela ordem alfabética. O E3 informa quantos empates houve.

## Perfis

- **8 personas de teste:** `dados/perfis_teste.json`, **fictícias**.
  - Cada uma tem nome, idade, profissão, cidade, história, personalidade, o que evita e um retrato
    (`dados/personas/<id>.svg`). O modelo lê só as preferências; o resto é para o avaliador do E6 e para a
    apresentação.
  - Juntas, cobrem os 4 tipos, os 3 estilos, os 4 tipos de passeio e as 5 atividades. Os orçamentos
    partem das diárias medianas do banco (cerca de R$ 220, R$ 330 e R$ 460 por pessoa por dia).
  - Os retratos são do estilo Avataaars, de Pablo Stanley (livre para uso pessoal e comercial), gerados
    localmente com a biblioteca DiceBear 9.2.2.
- **100 perfis sorteados** (`banco.perfis_sorteados`, semente 2017, sempre os mesmos):
  - 1 ou 2 tipos;
  - notas pedidas inteiras de 3 a 10;
  - 0 a 2 atividades;
  - 2 a 10 dias e 1 a 5 pessoas;
  - mês, estilo e tipo de passeio uniformes;
  - orçamento = (R$ 100 a R$ 1.200 por pessoa por dia) × dias × pessoas.

## Experimentos

| | O que faz | Saída |
|---|---|---|
| E1 | Variante artigo nos casos publicados; deve dar o M1 anterior (15,87; 14,00; 14,00; 12,00; 16,00; 16,00; 16,00; 14,00) ± 0,05. Também é teste automático | `e1_replicacao.csv`, `f2` |
| E2 | Banco manual × banco vivo: ajustado sem clima, só destinos presentes nos dois, 8 personas. Compara os rankings e as diferenças por atributo | `e2_*.csv`, `f3` |
| E3 | Artigo × cada chave sozinha × ajustado, com 8 personas + 100 perfis | `e3_*.csv`, `f4` |
| E4 | Ajustado com e sem `incerteza`: quem sobe, quem desce e com que confiança | `e4_incerteza.csv`, `f5` |
| E5 | Compara os 2 snapshots mais recentes de `banco_vivo/snapshots/`; com menos de 2, avisa e sai | `e5_*.csv` |
| E6 | Avaliação cega (ver abaixo): para cada persona, o top-5 do ajustado, o top-5 do artigo e 5 sorteados, embaralhados | `e6/*`, `f7` |
| E6-V | O mesmo do E6, com as 8 personas de **validação** (`dados/personas_validacao.json`), que nunca foram usadas para ajustar nada | `e6_validacao/*`, `f8` |
| E7 | Ajustado com `hierarquia` desligada (3645 regras) × ligada (78), nos mesmos destinos e perfis do E3 | `e7_hierarquia.csv`, `f6` |

- O τ de Kendall é calculado sobre as posições finais, depois do desempate.
- O "top-3 em comum" é a fração dos 3 primeiros que coincide.
- `f1_pertinencias.png` mostra as funções de pertinência.

### E6: avaliação cega

O E3 mede quanto cada alteração muda o ranking, mas não diz se ela o melhora. O E6 tenta responder isso.

1. `python experimentos.py e6` gera, em `resultados/e6/`, três arquivos:
   - `fichas.md`: o que o avaliador lê, isto é, as instruções, a escala, cada persona e a sua lista;
   - `planilha.csv`: em branco;
   - `chave.csv`: o grupo de cada item, a posição e o score nas duas variantes.

   Cada lista junta o top-5 do ajustado, o top-5 do artigo e 5 destinos sorteados fora dos dois. Um
   destino que está nos dois tops aparece uma vez. A ordem é embaralhada, com semente = nome da persona.
2. Cada avaliador lê só as fichas, sem a chave, e grava `resultados/e6/notas_<avaliador>.csv` (cópia da
   planilha) com:
   - `nota_1a5`;
   - `conhece` (`bem`, `pouco` ou `nao`);
   - um comentário.
3. `python experimentos.py resumo_avaliacao` (ou a rodada completa) liga as notas à chave e calcula:
   - a nota média de cada grupo;
   - as diferenças ajustado − sorteado, artigo − sorteado e ajustado − artigo, por persona, com um teste
     de permutação exato;
   - o τ de Kendall entre a posição no ranking e a nota;
   - a concordância entre avaliadores (κ quadrático).
4. Enquanto existir algum `notas_*.csv`, a chave **não** é refeita, para as notas não perderem o par.
   Para refazer com um banco novo, apague as notas.

**E6-V (validação):** os ajustes do modelo saíram de erros vistos nas 8 personas do E6.
Reavaliar com elas superestima o ganho. Por isso, há um segundo conjunto, `dados/personas_validacao.json`, com 8
personas novas registradas **antes** de o modelo rodar com elas. Nada do modelo ou do banco
é ajustado com base nelas. `python experimentos.py e6v` gera as listas em `resultados/e6_validacao/`, com o mesmo
desenho do E6. O número do E6-V é o que vale para dizer se o ajustado supera o artigo.

Os avaliadores atuais são **LLMs** (Sonnet e Haiku), cada um num subagente que lê só `fichas.md`. Não é
uma avaliação humana. Como parte das notas do banco também foi estimada por LLM, a concordância entre o
juiz e o modelo pode sair inflada. A planilha serve igualmente para avaliadores humanos.

**Quando o banco crescer:** rode `python experimentos.py` de novo. O E2 só faz sentido quando a coleta
cobrir os 20 destinos do protótipo, e o E5, quando houver dois snapshots datados.
