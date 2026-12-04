<div align="center">

# Recomendação turística com lógica fuzzy e um banco vivo de destinos brasileiros

Frederico José Poli Antunes · Guilherme Pacheco Mendonça · Luiz Henrique Gomes de Oliveira · Maurício Pollis Davis

Lógica Nebulosa — Parte 2 · Dezembro de 2026

📄 [**Relatório (PDF)**](Relatorio_Resumido.pdf) · 🎞️ [**Apresentação Final (PDF)**](apresentacao/Apresentacao_Final.pdf)

</div>

---

## Sobre o projeto

Este trabalho parte do sistema de recomendação turística de **Khan et al. (2017)**, baseado em inferência fuzzy de Mamdani, para investigar se o método funciona com destinos reais. O projeto é organizado em três frentes:

1. **Banco vivo de destinos brasileiros (`banco_vivo/`):** 534 destinos em 27 unidades da federação, totalizando 16.870 valores — cada um com fonte, método de obtenção, evidência e grau de confiança.
2. **Motor e modelo fuzzy (`modelo_fuzzy/`):** reimplementação do zero em Python e NumPy, acrescida de **8 alterações chaveáveis** (entre elas fuzzificação não singleton guiada pela confiança, regras de veto e arquitetura hierárquica com 80 regras).
3. **Avaliação às cegas e interface web (`frontend/`):** bateria de 7 experimentos (E1 a E7), incluindo avaliação cega com personas de validação, além de um simulador interativo com explorador do banco e mapa.

---

## Principais resultados

- **Replicação (E1):** 8 de 8 casos idênticos à replicação M1 (±0,05).
- **Hierarquia (E7):** reduz a base de 3.647 regras (sistema único com clima e vetos) para **80 regras**, mantendo ordenação equivalente.
- **Avaliação às cegas nas personas de validação (E6-V, escala de 1 a 5):** tanto o modelo ajustado (3,38) quanto o modelo do artigo (3,31) superaram em cerca de **1,5 ponto** os destinos sorteados (1,86; p = 0,016 e p = 0,008), mas empataram entre si (+0,06; p = 0,883).

A formulação matemática completa, o protocolo de coleta e todas as tabelas e figuras estão no [**Relatório (PDF)**](Relatorio_Resumido.pdf).

---

## Como executar

**Requisitos:** Python 3.12 ou superior, `numpy` e `matplotlib`.

### Interface web (frontend)

A partir da raiz do repositório:

```bash
python3 frontend/servidor.py
```

Depois, abra **http://127.0.0.1:8000** no navegador para acessar o simulador fuzzy com as 8 chaves, o painel dos experimentos e o explorador do banco vivo com mapa. Para usar outra porta, execute `python3 frontend/servidor.py --porta 8080` (mais detalhes em [`frontend/README.md`](frontend/README.md)).

### Validação, testes e experimentos

```bash
# Valida os 534 destinos contra o contrato do banco (banco_vivo/ESQUEMA.md)
python3 banco_vivo/scripts/validar.py

# Executa os testes unitários do modelo fuzzy
cd modelo_fuzzy
python3 testes/rodar_testes.py

# Executa os experimentos E1 a E7 (gera CSVs, figuras e RESULTADOS.md)
python3 experimentos.py
```

---

## Estrutura do repositório

| Pasta / Arquivo | Conteúdo |
|---|---|
| [`Relatorio_Resumido.pdf`](Relatorio_Resumido.pdf) | Relatório técnico completo da entrega |
| [`apresentacao/`](apresentacao/) | Slides finais ([`Apresentacao_Final.pdf`](apresentacao/Apresentacao_Final.pdf)) |
| [`banco_vivo/`](banco_vivo/) | Destinos em JSON, fila, scripts de coleta/validação, qualidade, snapshots e cache de fontes; contrato em [`ESQUEMA.md`](banco_vivo/ESQUEMA.md) |
| [`modelo_fuzzy/`](modelo_fuzzy/) | Motor Mamdani (`fuzzy.py`), modelo e chaves (`modelo.py`), leitura do banco (`banco.py`), testes, experimentos e resultados ([documentação](modelo_fuzzy/README.md)) |
| [`frontend/`](frontend/) | Interface web interativa: simulador, painel de experimentos e explorador do banco ([documentação](frontend/README.md)) |
| [`prompts/`](prompts/) | Prompt fixo utilizado na coleta assistida do banco |
