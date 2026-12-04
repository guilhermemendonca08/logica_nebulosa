# Esquema do banco vivo de destinos (contrato entre as sessões)

Este arquivo é **normativo**. A sessão de coleta escreve neste formato e a sessão do modelo lê
neste formato. Mudanças no esquema só por decisão do grupo, e quem mudar deve registrar a data e o
motivo em "Histórico" no fim deste arquivo.

## Estrutura de pastas

```
banco_vivo/
  ESQUEMA.md              <- este arquivo
  exemplo_destino.json    <- exemplo do formato (valores ILUSTRATIVOS, não usar como dado)
  fila.csv                <- lista de destinos e status de coleta
  destinos/<id>.json      <- UM arquivo por destino (o banco em si)
  brutos/                 <- respostas cruas de APIs e downloads (cache, para reprocessar)
  scripts/                <- scripts reexecutáveis de coleta e validação
  snapshots/AAAA-MM-DD/   <- cópias datadas de destinos/ (para comparar o banco ao longo do tempo)
```

## Identificador

`id` = `<UF>-<slug>`, com o slug em minúsculas, sem acentos e com hífens.
Exemplos: `SC-florianopolis`, `BA-chapada-diamantina`, `PE-fernando-de-noronha`.
O nome do arquivo é `destinos/<id>.json`.

## Arquivo de um destino

```json
{
  "id": "SC-florianopolis",
  "nome": "Florianópolis",
  "uf": "SC",
  "tipo_destino": "municipio",
  "municipio_base_ibge": "4205407",
  "municipios_ibge": ["4205407"],
  "coordenadas": {"lat": -27.5954, "lon": -48.5480},
  "mtur_categoria": "A",
  "criado_em": "2026-11-13",
  "atualizado_em": "2026-11-13",
  "atributos": { "<nome do atributo>": <registro>, "...": "..." },
  "observacoes": "texto livre opcional"
}
```

- `tipo_destino`: `"municipio"` ou `"regiao"` (ex.: Chapada Diamantina, Lençóis Maranhenses).
  Para regiões, `municipio_base_ibge` é o município usado para dados oficiais (ex.: Lençóis-BA,
  Barreirinhas-MA) e `municipios_ibge` lista os municípios cobertos.
- `mtur_categoria`: categoria no Mapa do Turismo Brasileiro (`A` a `E`) ou `null` se não encontrada.

### Registro de um atributo

```json
{
  "valor": 8,
  "unidade": "nota_0_10",
  "metodo": "estimado_llm",
  "confianca": 0.6,
  "fontes": [{"url": "https://...", "titulo": "...", "acesso": "2026-11-13"}],
  "evidencia": "trecho curto (até ~25 palavras) ou descrição do cálculo",
  "coletado_em": "2026-11-13",
  "sessao": "coleta-01"
}
```

- `metodo` é um destes:
  - `oficial`: dado de órgão público (IBGE, Ipea/FBSP, Ministério do Turismo);
  - `medido_api`: calculado por script a partir de API aberta (Open-Meteo, OpenStreetMap);
  - `pesquisa_web`: número encontrado em páginas da web (ex.: preço de diária);
  - `estimado_llm`: julgamento da LLM a partir de textos, seguindo a rubrica abaixo;
  - `derivado`: calculado por `scripts/derivar_custos.py` a partir de outros valores do próprio
    destino ou do banco, com uma regra única (só custos e temporada; ver "Custos derivados" abaixo).
- `confianca` vai de 0 a 1:

  | Faixa | Quando usar |
  |---|---|
  | 0,9–1,0 | Oficial ou medido por API, sem ambiguidade |
  | 0,6–0,8 | Duas ou mais fontes consistentes, ou cálculo com alguma aproximação |
  | 0,3–0,5 | Uma única fonte, ou julgamento a partir de descrições |
  | < 0,3 | Não registrar; preferir `valor: null` |

- **Dado ausente:** `{"valor": null, "motivo": "por que não foi possível obter", "coletado_em": "..."}`.
  Nunca inventar um valor para preencher.

## Catálogo de atributos (nomes fixos)

| Atributo | Unidade | Método esperado | Observação |
|---|---|---|---|
| `tipo.praia`, `tipo.serra`, `tipo.natureza`, `tipo.cidade` | nota_0_10 | estimado_llm | Rubrica R1 |
| `beleza` | nota_0_10 | estimado_llm | Rubrica R2 |
| `seguranca.taxa_homicidios` | por_100mil_hab | oficial | Do município base; registrar o ano em `evidencia` |
| `seguranca.percepcao_turista` | nota_0_10 | estimado_llm | Rubrica R3 |
| `populacao` | habitantes | oficial | IBGE, município base (ou soma, se for região) |
| `infra.hospedagens_osm` | contagem | medido_api | tourism=hotel/hostel/guest_house/motel/apartment/camp_site |
| `infra.restaurantes_osm` | contagem | medido_api | amenity=restaurant/cafe/bar/pub |
| `infra.acomodacao_qualidade` | nota_0_10 | estimado_llm | Rubrica R4 |
| `transporte.aeroporto_km` | km | medido_api | Distância em linha reta ao aeroporto com voos comerciais regulares mais próximo; nome do aeroporto em `evidencia` |
| `transporte.acesso` | nota_0_10 | estimado_llm | Rubrica R5 |
| `atividade.trilha`, `atividade.mergulho`, `atividade.barco`, `atividade.radical`, `atividade.noturna` | nota_0_10 | estimado_llm | Rubrica R1 (aplicada à atividade). `radical` = rapel, tirolesa, parapente, kitesurf, rafting etc. |
| `passeio.sozinho`, `passeio.casal`, `passeio.familia`, `passeio.amigos` | nota_0_10 | estimado_llm | Rubrica R6 |
| `clima.chuva_mm_mensal` | lista de 12 números, mm/mês (jan→dez) | medido_api | Open-Meteo, média de 10 anos ou mais; período em `evidencia` |
| `clima.temp_media_mensal` | lista de 12 números, °C | medido_api | idem |
| `temporada.meses_alta` | lista de meses (1–12) | pesquisa_web | |
| `custo.diaria.economico.baixa`, `custo.diaria.economico.alta`, `custo.diaria.moderado.baixa`, `custo.diaria.moderado.alta`, `custo.diaria.luxo.baixa`, `custo.diaria.luxo.alta` | R$/pessoa/dia | pesquisa_web | Hospedagem (dividida por 2 pessoas) + alimentação, **sem o passeio** (desde a issue #67); detalhar a composição em `evidencia` |
| `custo.passeio` | R$/pessoa/dia | pesquisa_web | Preço de 1 passeio médio pago (passeio, ingresso, day use), igual para todas as faixas e temporadas; 0 se os atrativos principais são gratuitos (dito na `evidencia`); null com motivo se não há preço lido. Nunca estimado. O modelo soma o passeio à diária |

Contagens do OSM: dentro do limite municipal (área com a tag `IBGE:GEOCODIGO`, quando existir) ou,
para regiões, num raio informado em `evidencia` (ex.: "raio 15 km de Lençóis").

Atributos extras são permitidos com o prefixo `extra.` (ex.: `extra.patrimonio_unesco`). O modelo ignora
o que não conhece.

## Rubricas para notas estimadas (0 a 10)

- **R1 — presença (tipos e atividades):** 10 = é o principal atrativo e abundante; 7 = presente e
  relevante; 4 = existe, mas é secundário ou distante; 1 = quase inexistente; 0 = ausente.
  - `tipo.praia` mede **praia de mar**. Se o destino só tem praia de rio, lago ou represa, `tipo.praia` vale no
    máximo 4, e a nota que a praia fluvial teria vai em `extra.praia_fluvial` (nota_0_10, R1, com as mesmas
    fontes). Numa UF sem litoral (AC, AM, RO, RR, TO, MT, MS, GO, DF, MG), o `validar.py` recusa `tipo.praia` > 4.
  - `tipo.serra` mede **destino de serra**: relevo de montanha **e** clima de montanha. Se a temperatura média do mês
    mais frio (`clima.temp_media_mensal`) é de 20 °C ou mais, o destino tem relevo, mas não clima de serra:
    `tipo.serra` vale no máximo 4, e a nota do relevo vai em `extra.serra_relevo` (nota_0_10, R1, com as mesmas
    fontes). O relevo continua contando em `tipo.natureza`. O `validar.py` recusa `tipo.serra` > 4 nesse caso.
- **R2 — beleza:** 10 = reconhecimento internacional (Patrimônio Natural da UNESCO, presença
  recorrente em listas internacionais); 8 = destaque nacional; 6 = destaque regional; 4 = interesse
  local; 2 = pouco atrativo. Não confundir beleza com fama de vida noturna ou com infraestrutura.
- **R3 — segurança percebida pelo turista:** 10 = sem relatos relevantes de problemas para turistas;
  7 = cuidados comuns de cidade turística; 4 = alertas frequentes em guias e reportagens; 1 = alertas
  graves e recorrentes. Considerar também riscos naturais (afogamento, trilhas perigosas).
- **R4 — qualidade e variedade da hospedagem:** 10 = ampla oferta de todos os padrões, incluindo luxo;
  7 = boa oferta, poucas opções de luxo; 4 = oferta limitada e simples; 1 = muito restrita.
- **R5 — facilidade de acesso:** 10 = aeroporto próximo com muitos voos e boa malha viária; 7 = acesso
  fácil por estrada a partir de um aeroporto; 4 = estrada ruim, travessia ou transfer obrigatório;
  1 = acesso difícil (4x4, barco, poucas opções).
- **R6 — adequação ao perfil de viagem:** 10 = destino muito procurado e estruturado para esse
  perfil; 7 = funciona bem; 4 = possível, com restrições; 1 = inadequado.

Cada nota estimada deve citar em `evidencia` o fato que a justifica e listar a fonte em `fontes`.

## fila.csv

Separador vírgula, UTF-8, com cabeçalho:

`id,nome,uf,municipio_base_ibge,mtur_categoria,prioridade,status,sessao,atualizado_em,observacao`

- `status` ∈ `pendente`, `em_andamento`, `parcial`, `completo`, `descartado`.
- `prioridade`: número inteiro; quanto menor, antes é coletado.

## Custos derivados (desde 2026-11-27, issue #22)

A pesquisa web registra só preços **observados** (nunca um acréscimo percentual estimado). Os custos
que faltam são completados por `scripts/derivar_custos.py`, que o `mesclar_web.py` chama sozinho.
A regra é a mesma para todos os destinos, para que a comparação entre eles seja justa:

1. **Luxo inexistente:** se `custo.diaria.luxo.baixa` é null porque não há luxo distinto do moderado
   (dito no `motivo`), luxo.baixa = moderado.baixa. Se há luxo, mas faltou o preço, continua null.
2. **Fator de alta** `f` do destino: 1 se não há temporada de lazer (`temporada.meses_alta` null ou
   vazia); senão, a mediana de alta/baixa nos pares observados do próprio destino; sem par observado,
   a mediana desses fatores no banco (`F_BANCO`, **fixada** em 1,358 em 2026-11-28, de 238 destinos; só o
   coordenador a recalcula, num PR de infra, para que um lote não reescreva destinos de outros lotes).
   `f` fica entre 1 e 3. Num lote, rode o script só com `--ids` do lote (o `mesclar_web.py` já faz isso).
3. **Alta ausente** = baixa × `f`.
4. **Sem temporada de lazer**, a alta é igual à baixa, mesmo que uma alta tenha sido observada (o
   modelo aplicaria esse preço nos meses de temporada imputados). O valor anterior fica na `evidencia`.

5. **Sem temporada de lazer**, `temporada.meses_alta` = `[]` (nenhum mês de alta), com o motivo original
   na `evidencia`. É a mesma premissa da regra 4, escrita no atributo, para que o modelo não conte a
   temporada como dado imputado.

6. **Passeio sem preço observado** (desde 2026-11-28, issue #67): `custo.passeio` null vira `P_BANCO`, a
   mediana dos passeios observados no banco (os gratuitos contam como 0; **fixada** em R$ 60 em 2026-11-28, de
   248 destinos), com o motivo
   original na `evidencia`. Um destino sem o atributo `custo.passeio` está no formato antigo (diária com o passeio
   dentro); o `validar.py` recusa esse formato no banco atual, mas o modelo ainda o lê nos snapshots antigos.

Valores derivados: `metodo` "derivado", `confianca` 0,3, as fontes dos registros de origem e a conta em
`evidencia`. Um destino com custos derivados pode ficar `completo` na fila.

## Preços em moeda estrangeira (desde 2026-11-27)

Preço lido em US$ é convertido com uma **cotação de referência única** para todo o banco: o dólar PTAX
de venda do Banco Central em 2026-11-27 (R$ 5,5430; `scripts/cambio.py`, cache em `brutos/cambio/`).
A `evidencia` traz o valor original e a conta; a confiança é 0,3. Só o coordenador muda a data de referência.

## Histórico

- 2026-11-13 — versão inicial.
- 2026-11-27 — método `derivado` e seção "Custos derivados" (issue #22). Motivo: sem tarifa de alta
  observada, 45 dos 231 destinos saíam dos rankings do modelo, e os que ficavam recebiam a mediana do
  banco como preço. Aprovado pelo coordenador.
- 2026-11-27 — regra 5 (temporada vazia sem temporada de lazer): cidades de negócios com mais 2 faltas saíam
  dos rankings por uma temporada imputada que não afetava o custo (alta = baixa).
- 2026-11-27 — cotação de referência do dólar (PTAX de venda BCB, 2026-11-27) para preços em US$. Aprovado pelo coordenador.
- 2026-11-28 — passeio fora da diária: `custo.diaria.*` passa a ser hospedagem ÷ 2 + alimentação, e o passeio vai
  em `custo.passeio`, com a regra 6 dos custos derivados (issue #67, opção A, aprovada pelo coordenador). Motivo: sem
  preço lido, o passeio entrava como R$ 0 (cerca de 23% da diária moderada mediana) ou era estimado, contra a regra de só
  preço observado. Os 434 destinos foram migrados (`scripts/migrar_passeio.py`, com a separação de cada registro em
  `brutos/migracao_passeio.json`).
- 2026-11-28 — praia fluvial (issue #80): `tipo.praia` mede praia de mar; só praia de rio, lago ou represa vale no
  máximo 4, com a nota anterior em `extra.praia_fluvial`. Motivo: o E6 (issue #77) mostrou Barra do Garças (praias do
  Araguaia, nota 7) no top-5 de quem pede praia. 23 destinos migrados (`scripts/migrar_praia_fluvial.py`).
- 2026-11-28 — serra pede clima de montanha (issue #86): com o mês mais frio de 20 °C ou mais, `tipo.serra` vale no
  máximo 4, com a nota do relevo em `extra.serra_relevo`. Motivo: o E6 mostrou Barra do Garças (paredões da Serra Azul,
  nota 9, mês mais frio a 24,3 °C) em 1º para quem pede serra no inverno. O limite de Köppen para clima tropical é
  18 °C; usamos 20 °C porque a temperatura do banco é a da sede, e serras clássicas aparecem com 18,3–19,8 °C
  (Domingos Martins, Itatiaia, Serra do Cipó). Migração automática (`scripts/migrar_serra_clima.py`).
