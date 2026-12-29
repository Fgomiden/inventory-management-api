<<<<<<< HEAD
# Inventory Management API

![CI](https://github.com/Fgomiden/inventory-management-api/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.14-blue)
![PostgreSQL](https://img.shields.io/badge/postgresql-16-blue)
![Docker](https://img.shields.io/badge/docker-compose-2496ED)

API REST de controle de estoque com um **job diário** que gera o relatório de produtos abaixo do estoque mínimo. O projeto roda inteiro em containers, tem testes automatizados contra um banco isolado e pipeline de CI.

> **Todos os dados do projeto são fictícios.** O seed em `sql/04_seed.sql` existe só para demonstração.

## O que o projeto demonstra

- **Modelagem em PostgreSQL 16** com regras de integridade no próprio banco: `UNIQUE`, `CHECK`, chave estrangeira com `ON DELETE RESTRICT`, trigger e view.
- **API em FastAPI** que traduz erros do banco em respostas HTTP corretas (`409`, `404`, `422`), sem consultas "verifica antes, grava depois" sujeitas a condição de corrida.
- **Automação operacional:** job idempotente, somente leitura, com logs no stdout, código de saída coerente e agendamento por `systemd timer`.
- **Qualidade:** testes de banco, API e job com `pytest`, lint com `ruff` e CI no GitHub Actions.
- **Containerização:** Dockerfile multi-stage com usuário não-root e Compose com healthchecks.

## Arquitetura

```mermaid
flowchart LR
    client([Cliente HTTP]) -->|REST| api[API FastAPI]
    api -->|pool psycopg| db[(PostgreSQL 16)]
    timer[systemd timer 07:00] --> job[Job de relatório]
    job -->|"SELECT somente leitura na view low_inventory"| db
    job --> csv["reports/low_inventory_AAAA-MM-DD.csv"]
```

### Como o estoque é mantido

`products.quantity` é um **dado derivado**: ele é sempre a soma das entradas (`IN`) menos as saídas (`OUT`) de `inventory_movements`. Por isso a API não aceita `quantity` ao criar um produto, e o saldo só muda por movimentação.

1. A API faz `INSERT` em `inventory_movements`.
2. O trigger `apply_inventory_movement` atualiza `products.quantity` na mesma transação.
3. Se uma saída deixar o saldo negativo, o `CHECK (quantity >= 0)` de `products` falha, e a transação inteira é revertida. A movimentação não deixa rastro.
4. A API traduz o erro: `CheckViolation` vira `409`, e `ForeignKeyViolation` (produto inexistente) vira `404`.

O histórico é imutável: não existem `PUT` nem `DELETE` para movimentações, e correções são novas movimentações. A FK usa `ON DELETE RESTRICT`, então um produto com histórico não pode ser apagado.

## Stack

| Camada                 | Tecnologia                                      |
| ---------------------- | ----------------------------------------------- |
| API                    | FastAPI, Pydantic v2                            |
| Banco                  | PostgreSQL 16, psycopg 3 (com pool de conexões) |
| Gerenciador de pacotes | uv                                              |
| Testes e qualidade     | pytest, httpx, ruff                             |
| Containers             | Docker, Docker Compose                          |
| CI                     | GitHub Actions                                  |

## Estrutura do repositório

```
inventory-management-api/
├── app/
│   ├── main.py                    # app FastAPI, lifespan e rotas de health
│   ├── config.py                  # configuração via variáveis de ambiente
│   ├── db.py                      # pool de conexões e dependência get_conn
│   ├── schemas.py                 # modelos Pydantic
│   └── routers/
│       ├── products.py
│       └── inventory_movements.py
├── jobs/
│   └── low_inventory_report.py    # relatório diário (CSV)
├── sql/                           # executados em ordem na primeira inicialização
│   ├── 01_schema.sql
│   ├── 02_triggers.sql
│   ├── 03_views.sql
│   └── 04_seed.sql                # dados FICTÍCIOS
├── tests/
│   ├── conftest.py                # banco de testes isolado (inventory_test)
│   ├── test_db_rules.py
│   ├── test_api.py
│   └── test_job.py
├── .github/workflows/ci.yml
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── uv.lock
└── .env.example
```

## Como executar

Pré-requisitos: Docker com o plugin Compose e o plugin buildx. Para desenvolvimento local, também o [uv](https://docs.astral.sh/uv/).

### Tudo em containers

```bash
git clone https://github.com/Fgomiden/inventory-management-api.git
cd inventory-management-api

cp .env.example .env          # ajuste a senha do banco
docker compose up -d --build

docker compose ps             # db e api devem estar "healthy"
curl -s localhost:8000/health/db
```

A documentação interativa (Swagger) fica em <http://localhost:8000/docs>.

Os scripts de `sql/` só rodam quando o volume do banco está vazio. Para recriar o banco do zero (**apaga todos os dados**):

```bash
docker compose down -v && docker compose up -d --build
```

### Desenvolvimento local

Sobe só o banco no Compose e roda a API no host, com autoreload:

```bash
docker compose up -d db
uv sync
uv run fastapi dev
```

Pare o container `api` antes, porque os dois usam a porta 8000. O `DATABASE_URL` do `.env` deve apontar para `localhost`.

### Variáveis de ambiente

| Variável                                            | Usada por         | Descrição                                             |
| --------------------------------------------------- | ----------------- | ----------------------------------------------------- |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Compose           | Credenciais do banco                                  |
| `DATABASE_URL`                                      | API e job no host | URL de conexão (`localhost` fora do Compose)          |
| `REPORT_DIR`                                        | Job               | Diretório de saída dos relatórios (padrão: `reports`) |

Dentro do Compose, o serviço `api` monta a própria `DATABASE_URL` apontando para o host `db`, e o `.env` nunca entra na imagem.

## Endpoints

| Método  | Rota                        | Descrição                                                  |
| ------- | --------------------------- | ---------------------------------------------------------- |
| `GET`   | `/health`                   | Verifica se a API está de pé                               |
| `GET`   | `/health/db`                | Verifica a conexão com o banco                             |
| `POST`  | `/products`                 | Cria produto (o saldo nasce em 0)                          |
| `GET`   | `/products`                 | Lista com `search`, `limit` (máx. 100) e `offset`          |
| `GET`   | `/products/{id}`            | Detalha um produto                                         |
| `PATCH` | `/products/{id}`            | Atualiza `name`, `price` ou `min_quantity`                 |
| `POST`  | `/inventory-movements`      | Registra uma entrada (`IN`) ou saída (`OUT`)               |
| `GET`   | `/inventory-movements`      | Lista com filtros `product_id`, `type`, `limit` e `offset` |
| `GET`   | `/inventory-movements/{id}` | Detalha uma movimentação                                   |

### Códigos de resposta

| Situação                                                                                  | Status                                   |
| ----------------------------------------------------------------------------------------- | ---------------------------------------- |
| Recurso criado                                                                            | `201`                                    |
| SKU duplicado                                                                             | `409`                                    |
| Saída maior que o saldo                                                                   | `409` (saldo e histórico ficam intactos) |
| Produto inexistente (na rota de produtos ou ao movimentar)                                | `404`                                    |
| Corpo inválido: preço negativo, campo extra como `quantity`, tipo diferente de `IN`/`OUT` | `422`                                    |
| `PATCH` sem nenhum campo                                                                  | `400`                                    |

Valores monetários (`price`) são serializados como **string** no JSON (`"249.90"`) para preservar a precisão decimal.

### Exemplo de uso

```bash
# 1. Criar um produto (nasce com quantity = 0)
curl -s -X POST localhost:8000/products \
  -H 'Content-Type: application/json' \
  -d '{"sku":"DEMO-001","name":"Headset","price":"199.90","min_quantity":10}'

# 2. Registrar uma entrada de 50 unidades (use o id retornado acima)
ID=7
curl -s -X POST localhost:8000/inventory-movements \
  -H 'Content-Type: application/json' \
  -d "{\"product_id\":$ID,\"type\":\"IN\",\"quantity\":50}"

# 3. Tentar uma saída maior que o saldo: 409, e o saldo continua 50
curl -s -X POST localhost:8000/inventory-movements \
  -H 'Content-Type: application/json' \
  -d "{\"product_id\":$ID,\"type\":\"OUT\",\"quantity\":999}"

curl -s localhost:8000/products/$ID
```

## Job: relatório diário de estoque baixo

Lista os produtos com saldo **igual ou abaixo** do mínimo (view `low_inventory`) e grava um CSV datado.

```bash
# No host
uv run python -m jobs.low_inventory_report

# No container
docker compose run --rm api python -m jobs.low_inventory_report
```

Opções:

| Opção               | Descrição                                                          |
| ------------------- | ------------------------------------------------------------------ |
| `--output-dir`      | Diretório de saída (padrão: `REPORT_DIR` ou `reports`)             |
| `--date AAAA-MM-DD` | Data do relatório (padrão: hoje). Útil para regerar um dia passado |

Comportamento:

- **Somente leitura:** a conexão é aberta em modo `read_only`, então um bug no job não consegue alterar o estoque.
- **Idempotente:** rodar duas vezes no mesmo dia sobrescreve o mesmo arquivo. A escrita é atômica (arquivo temporário e renomeação).
- **O arquivo é gerado mesmo sem alertas** (só com o cabeçalho). Ausência de arquivo significa que o job não rodou.
- **Logs no stdout**, capturados pelo `journald` ou pelo `docker logs`.
- **Códigos de saída:** `0` para sucesso (com ou sem produtos em alerta) e `1` para erro.

Exemplo ilustrativo de saída (`reports/low_inventory_2026-12-30.csv`):

```csv
sku,name,quantity,min_quantity,shortfall
SKU-004,Cabo HDMI 2m,1,10,9
SKU-009,Mouse Óptico,3,5,2
```

E dos logs:

```
2026-12-30 07:00:01,123 INFO low_inventory_report job started report_date=2026-12-30
2026-12-30 07:00:01,150 WARNING low_inventory_report 2 product(s) at or below minimum inventory
2026-12-30 07:00:01,150 INFO low_inventory_report sku=SKU-004 quantity=1 min=10 shortfall=9
2026-12-30 07:00:01,151 INFO low_inventory_report sku=SKU-009 quantity=3 min=5 shortfall=2
2026-12-30 07:00:01,152 INFO low_inventory_report report written path=reports/low_inventory_2026-12-30.csv rows=2
```

Para copiar os relatórios do volume do Compose para o host:

```bash
docker compose cp api:/app/reports/. ./reports/
```

### Agendamento com systemd

<details>
<summary>Unidades de exemplo (service e timer de usuário)</summary>

`~/.config/systemd/user/inventory-low-report.service`:

```ini
[Unit]
Description=Daily low inventory report

[Service]
Type=oneshot
WorkingDirectory=%h/caminho/para/inventory-management-api
ExecStart=/usr/bin/docker compose run --rm -T api python -m jobs.low_inventory_report
```

`~/.config/systemd/user/inventory-low-report.timer`:

```ini
[Unit]
Description=Run low inventory report daily at 07:00

[Timer]
OnCalendar=*-*-* 07:00:00
Persistent=true

[Install]
WantedBy=timers.target
```

```bash
systemctl --user daemon-reload
systemctl --user enable --now inventory-low-report.timer
systemctl --user list-timers
journalctl --user -u inventory-low-report.service -n 50
```

O `Persistent=true` executa a rodada perdida se a máquina estava desligada às 7h. Para o timer rodar sem sessão ativa, use `loginctl enable-linger $USER`.

</details>

## Testes

```bash
docker compose up -d db
uv run pytest -v
```

Os testes **nunca tocam o banco de desenvolvimento**. O `conftest.py` troca o nome do banco para `inventory_test`, recria esse banco do zero a cada execução, aplica os scripts de `sql/` (exceto o seed) e trunca as tabelas entre os testes. Uma asserção aborta a suíte se, por algum motivo, a configuração apontar para outro banco.

| Arquivo            | O que cobre                                                                                                                              |
| ------------------ | ---------------------------------------------------------------------------------------------------------------------------------------- |
| `test_db_rules.py` | `UNIQUE`, `CHECK`, FK com `RESTRICT`, trigger de saldo, saída sem saldo sem deixar rastro e reconciliação (saldo = soma de IN menos OUT) |
| `test_api.py`      | Rotas, códigos de status e as regras de negócio de ponta a ponta                                                                         |
| `test_job.py`      | Geração do CSV, filtro e ordenação do relatório, e códigos de saída do job                                                               |

Lint e formatação:

```bash
uv run ruff check .
uv run ruff format --check .
```

## CI

O workflow `.github/workflows/ci.yml` roda a cada push na `main` e a cada pull request, com três jobs em paralelo:

1. **Lint:** `ruff check` e `ruff format --check`.
2. **Tests:** `pytest` contra um serviço `postgres:16`.
3. **Docker build and smoke test:** constrói a imagem, sobe o Compose completo (com os scripts SQL e o seed), chama `/health/db` e executa o job.

O `uv` roda sempre com o `uv.lock` congelado, então o CI testa exatamente as versões travadas no repositório.

## Decisões de projeto

- **Regras no banco, tradução na API.** A integridade vive em constraints, trigger e FK, que valem para qualquer cliente. A API apenas converte o erro em status HTTP. Isso elimina a janela de corrida entre "verificar" e "gravar".
- **Saldo derivado.** Quem escreve o saldo é o trigger, nunca o cliente. O saldo sempre se explica pelo histórico.
- **Dependências travadas e imagem enxuta.** O build usa `uv sync --frozen --no-dev` em dois estágios, e a imagem final roda com usuário sem privilégios e sem os testes.
- **Banco de testes separado.** Testes destrutivos nunca compartilham dados com o ambiente de desenvolvimento.

## Limitações conhecidas

- A API **não tem autenticação**. Não a exponha publicamente como está.
- Não há migrations versionadas. O schema vem dos scripts de inicialização.
- A listagem pagina por `limit` e `offset` e não informa o total de registros.
- Não existe `DELETE /products/{id}`.

## Próximos passos

- [ ] Infraestrutura na AWS com Terraform (VPC, EC2, Security Group e state remoto em S3)
- [ ] Nginx como proxy reverso com HTTPS (Let's Encrypt)
- [ ] Deploy automático pelo GitHub Actions
- [ ] Migrations versionadas (Alembic)
- [ ] Autenticação e autorização
- [ ] Endpoint `GET /reports/low-inventory`
- [ ] Métricas e dashboard (Prometheus e Grafana)
=======
![CI](https://github.com/Fgomiden/inventory-management-api/actions/workflows/ci.yml/badge.svg)
>>>>>>> bbd01271a2504e3012ecd21d006daf8e2ce72d69
