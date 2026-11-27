# Modulo de recomendacao ArtPop

Demo de recomendacoes para um marketplace de artesanato pernambucano. O servico usa um catalogo mockado versionado, sem dados pessoais reais, e registra cada consulta ao catalogo em um log JSONL que so recebe novas linhas.

## 1. Como instalar e rodar

Requisitos: Python 3.10 ou superior. Na raiz do projeto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
bentoml serve service.py:ModuloArtPopService --port 3000
```

Em Linux ou macOS, ative o ambiente com `source .venv/bin/activate`. Com o servidor ativo, abra outro terminal para fazer as chamadas de demonstracao.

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

Com o servidor ativo, rode estes comandos em outro terminal do PowerShell. Eles enviam JSON valido sem depender das regras de aspas de `curl.exe`.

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

Cada funcao de acesso chamada acrescenta sua propria linha ao log. Confira as ultimas linhas em `logs/data_access.jsonl`; as chamadas seguintes sao acrescentadas, sem apagar as anteriores. Para exercitar os outros casos dificeis, use `prod_exu_couro_12` com `typology: "arte_em_couro"` e `creative_pole: "Exu"` (nao ha semelhantes, entao o servico usa o catalogo como alternativa), ou um `current_product_id` inexistente (a rota retorna erro claro e o acesso e registrado).

**Experiencia de alteracao:** faca uma chamada com `current_product_id` igual a `prod_caruaru_barro_01` e `context` igual a `{"creative_pole":"Tracunhaem"}`; anote o `score` de `prod_tracunhaem_barro_04` (`0.94`). Mude somente o `score_base` desse produto no JSON para `0.50` e repita exatamente a mesma chamada: o `score` da resposta tambem sera `0.50`, pois o catalogo e carregado a cada consulta. Restaure o valor original ao final.

## 5. Como ver o resumo

Depois das chamadas, rode na raiz:

```powershell
python summarize_log.py
```

O script [summarize_log.py](./summarize_log.py) conta chamadas por funcao e erros, mostra os IDs mais consultados e lista os produtos nunca retornados. O resumo considera todas as chamadas no arquivo, inclusive execucoes anteriores; o log nao e limpo automaticamente.

## 6. Respostas sobre o uso dos dados

- **(a) Qual dado o modulo mais usa?** O catalogo de produtos e central: a recomendacao cruza tipologia e polo criativo, e o cold start ordena pela avaliacao. Os itens mais consultados nesta execucao aparecem no topo do resumo.
- **(b) Algum dado nunca foi usado — o que isso sugere?** Se algum ID aparecer em `Registros nunca consultados`, ele nao foi retornado nos exemplos, nao significa que seja invalido; pode precisar de mais categorias ou demonstracoes. Uma consulta de fallback percorre o catalogo todo, entao pode deixar essa lista vazia.
- **(c) Houve erro — por que?** A terceira chamada pede um mestre que nao existe de proposito. A funcao devolve lista vazia, registra `error` e a rota informa `not_found`, sem interromper o servico. Uma busca sem semelhantes tambem registra zero resultados antes do fallback; um identificador de produto inexistente produz um erro claro registrado.

## 7. Declaracao de uso de IA generativa

Esta entrega foi implementada com apoio de IA generativa. Os registros do catalogo sao dados mockados para demonstracao, nao dados pessoais reais.
