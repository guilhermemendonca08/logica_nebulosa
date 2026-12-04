# Frontend: Simulador Fuzzy, Experimentos E1–E7 e Explorador do Banco Vivo

Interface web leve (usando apenas a biblioteca padrão do Python + `numpy` via `modelo_fuzzy/`) organizada com **revelação progressiva** para explorar o sistema de recomendação turística nebuloso e auditar o banco vivo sem sobrecarga visual.

## Como executar

A partir da raiz do repositório:

```bash
python3 frontend/servidor.py
```

Depois, abra no navegador: **http://127.0.0.1:8000**

Para usar outra porta:

```bash
python3 frontend/servidor.py --porta 8080
```

## O que o frontend oferece

1. **Simulador Fuzzy em Tempo Real (2 colunas + Gaveta de Raio-X):**
   - Barra lateral enxuta com seleção rápida dos 4 perfis do grupo (`Frederico`, `Guilherme`, `Luiz Henrique`, `Maurício`), resumo compacto do perfil ativo e controles detalhados expansíveis sob demanda (*"Editar preferências"*).
   - Chaveamento em tempo real das **8 alterações do modelo** (`pelo_menos`, `orcamento_pct`, `tipo_min`, `tipo_veto`, `luxo_veto`, `clima`, `incerteza`, `hierarquia`) com switches compactos e explicação matemática sob demanda (`?`).
   - Barra resumida de indicadores, destaque visual para o **Top-3 destinos** e tabela limpa (Top-15 inicial com expansão para todos os destinos válidos).
   - **Gaveta Lateral (Drawer) com Raio-X Mamdani:** ao clicar em qualquer destino, exibe o resumo executivo (score, custo × orçamento, clima), barras horizontais dos 3 subsistemas hierárquicos (0–10) e acordeão com os detalhes matemáticos de fuzzificação e defuzzificação centróide.
2. **Painel dos Experimentos (E1 a E7 por Sub-abas):**
   - Navegação por pills (`Visão Geral`, `E1: Replicação`, `E2: Manual vs Vivo`, `E3: Ablação das Chaves`, `E4: Incerteza` e `E7: Hierarquia & Desempenho`), apresentando lado a lado a tabela e a figura ampliável correspondente (`f1` a `f6`) junto à conclusão principal de cada experimento.
3. **Explorador do Banco Vivo (Mapa + Busca + Ficha em Gaveta):**
   - Visão principal dedicada ao Mapa do Brasil e à tabela filtrável de destinos coletados, com o acompanhamento da fila nacional de 3.726 municípios e lotes em seção colapsável.
   - **Ficha Auditável Categorizada:** gaveta lateral dividida em 4 abas (*Visão Geral & Alertas*, *Notas Turísticas*, *Custos & Temporada* e *Clima & Infra Medida*), exibindo valor e barra visual de confiança à primeira vista e revelando evidências textuais e links de fontes ao expandir cada atributo.
