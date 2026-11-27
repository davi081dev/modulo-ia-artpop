# Modulo de recomendacao ArtPop

Demo de recomendacoes para um marketplace de artesanato pernambucano. O servico usa um catalogo mockado versionado, sem dados pessoais reais, e registra cada consulta ao catalogo em um log JSONL que so recebe novas linhas.

## 1. Como instalar e rodar

Requisitos: Python 3.10 ou superior. Na raiz do projeto, crie e ative o ambiente virtual, instale o projeto e inicie o servico:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
bentoml serve service.py:ModuloArtPopService --port 3000
```

Em Linux ou macOS, use:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
bentoml serve service.py:ModuloArtPopService --port 3000
```

Com o servidor ativo, abra outro terminal para fazer as chamadas de demonstracao.

Endpoints disponiveis:

| Endpoint | O que faz |
| --- | --- |
| `POST /recomendar_tipologia_regiao` | Recomenda por tipologia ou polo criativo; sem semelhantes, usa o catalogo como alternativa. |
| `POST /recomendar_mestre_artesao` | Recomenda obras de um mestre. Mestre inexistente retorna `not_found`. |
| `POST /cold_start_populares` | Mostra itens bem avaliados para quem ainda nao tem historico. |
| `POST /fallback_cache` | Retorna um item por polo criativo. |

## 2. Mini dicionario de dados

O arquivo [catalogo.json](./catalogo.json) contem 12 itens ficticios de artesanato; inclui um item sem semelhantes (`prod_exu_couro_12`) para demonstrar a alternativa. Os nomes de atelies/cooperativas e os IDs de mestres tambem sao ficticios, sem dados pessoais reais.

| Campo | Significado no negocio |
| --- | --- |
| `product_id` | Identificador unico do produto no marketplace. |
| `nome` | Nome descritivo da peca artesanal. |
| `typology` | Categoria ou tecnica artesanal, usada para encontrar itens semelhantes. |
| `creative_pole` | Cidade ou polo de producao, usada para aproximar itens por origem. |
| `mestre_id` | Identificador do mestre ou cooperativa responsavel pela obra. |
| `artisan_name` | Nome publico do artesao ou grupo que produziu a peca. |
| `score_base` | Pontuacao mockada usada como relevancia na recomendacao por tipologia/regiao. |
| `avaliacao` | Nota de 0 a 5 usada para ordenar recomendacoes de cold start. |

## 3. Funcoes de acesso aos dados

As rotas nao abrem o JSON. Elas usam as funcoes de [data_access.py](./data_access.py), que carregam o catalogo e registram cada chamada em `logs/data_access.jsonl`.

| Funcao | Uso |
| --- | --- |
| `buscar_produto_por_id(product_id, caller=...)` | Confere se o produto existe; identificador ausente gera erro claro. |
| `buscar_produtos(typology=..., creative_pole=..., caller=...)` | Busca produtos da mesma tipologia ou polo, excluindo o item atual. Sem resultado, devolve lista vazia. |
| `buscar_produtos_do_mestre(mestre_id, caller=...)` | Busca obras do mestre; mestre sem obras devolve lista vazia. |
| `listar_produtos_populares(limit, caller=...)` | Ordena por avaliacao e retorna os mais bem avaliados. |
| `listar_produtos(exclude_product_id=..., caller=...)` | Lista o catalogo para fallback. |

Cada linha do log inclui data/hora, funcao, rota chamadora, parametros identificadores, quantidade e IDs retornados, estado e erro. Nenhum `user_id`, nome de cliente ou dado pessoal e gravado no log. Os erros de arquivo tambem sao registrados e propagados.

## 4. Gerar o log com tres chamadas

Com o servidor ativo, rode os tres comandos da secao correspondente ao seu sistema em outro terminal.

**PowerShell:**

1. Recomendacao por tipologia e polo:

```powershell
$body = @{ user_id = "demo-01"; current_product_id = "prod_caruaru_barro_01"; context = @{ creative_pole = "Caruaru" }; limit = 4 } | ConvertTo-Json -Compress
Invoke-RestMethod -Uri "http://localhost:3000/recomendar_tipologia_regiao" -Method Post -ContentType "application/json" -Body $body
```

2. Visitante sem historico (cold start):

```powershell
$body = @{ user_id = "demo-sem-historico"; limit = 3 } | ConvertTo-Json -Compress
Invoke-RestMethod -Uri "http://localhost:3000/cold_start_populares" -Method Post -ContentType "application/json" -Body $body
```

3. Mestre inexistente (caso de erro esperado e registrado):

```powershell
$body = @{ mestre_id = "mestre_inexistente"; limit = 4 } | ConvertTo-Json -Compress
Invoke-RestMethod -Uri "http://localhost:3000/recomendar_mestre_artesao" -Method Post -ContentType "application/json" -Body $body
```

**Linux ou macOS (curl):**

1. Recomendacao por tipologia e polo:

```bash
curl -sS -X POST http://localhost:3000/recomendar_tipologia_regiao \
  -H 'Content-Type: application/json' \
  -d '{"user_id":"demo-01","current_product_id":"prod_caruaru_barro_01","context":{"creative_pole":"Caruaru"},"limit":4}' \
  -w '\n'
```

2. Visitante sem historico (cold start):

```bash
curl -sS -X POST http://localhost:3000/cold_start_populares \
  -H 'Content-Type: application/json' \
  -d '{"user_id":"demo-sem-historico","limit":3}' \
  -w '\n'
```

3. Mestre inexistente (caso de erro esperado e registrado):

```bash
curl -sS -X POST http://localhost:3000/recomendar_mestre_artesao \
  -H 'Content-Type: application/json' \
  -d '{"mestre_id":"mestre_inexistente","limit":4}' \
  -w '\n'
```

Cada funcao de acesso chamada acrescenta sua propria linha ao log. Confira as ultimas linhas em `logs/data_access.jsonl`; as chamadas seguintes sao acrescentadas, sem apagar as anteriores. Para exercitar os outros casos dificeis, use `prod_exu_couro_12` com `typology: "arte_em_couro"` e `creative_pole: "Exu"` (nao ha semelhantes, entao o servico usa o catalogo como alternativa), ou um `current_product_id` inexistente (a rota retorna erro claro e o acesso e registrado).

**Experiencia de alteracao:** faca uma chamada com `current_product_id` igual a `prod_caruaru_barro_01` e `context` igual a `{"creative_pole":"Tracunhaem"}`; anote o `score` de `prod_tracunhaem_barro_04` (`0.94`). Mude somente o `score_base` desse produto no JSON para `0.50` e repita exatamente a mesma chamada: o `score` da resposta tambem sera `0.50`, pois o catalogo e carregado a cada consulta. Restaure o valor original ao final.

## 5. Como ver o resumo

Depois das chamadas, rode na raiz:

```powershell
python summarize_log.py
```

O script [summarize_log.py](./summarize_log.py) conta chamadas por funcao e erros, mostra os IDs mais consultados e lista os produtos nunca retornados. O resumo considera todas as chamadas no arquivo, inclusive execucoes anteriores; o log nao e limpo automaticamente.

## 6. Respostas sobre o uso dos dados

**(a)** O modulo usa principalmente o catalogo de produtos e, nesta execucao, `prod_caruaru_barro_01` foi o mais consultado, com duas ocorrencias. **(b)** Oito registros nao foram retornados (`prod_bezerros_papangu_03`, `prod_bezerros_xilogravura_10`, `prod_exu_couro_12`, `prod_gloria_mamulengo_08`, `prod_ibimirim_madeira_07`, `prod_passira_renda_06`, `prod_pesqueira_renda_05`, `prod_tracunhaem_barro_11`); isso sugere apenas que nao apareceram nos resultados destas chamadas, nao que sejam invalidos. **(c)** Sim: a busca pelo mestre inexistente retornou `not_found`, deixando a lista vazia e gerando um erro esperado no log.

## 7. Declaracao de uso de IA generativa

Esta entrega foi implementada com apoio de IA generativa. Os registros do catalogo sao dados mockados para demonstracao, nao dados pessoais reais.
