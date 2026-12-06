# Estrutura do Projeto

Este documento descreve a organização de pastas e arquivos do pipeline de extração de DWG para PostgreSQL.

---

## Árvore de diretórios

```text
pipeline_dwg_postgis/
├── README.md
├── requirements.txt
├── .env.example
├── docs/
│   ├── PLANO_PIPELINE.md
│   ├── ESTRUTURA_PROJETO.md
│   ├── CAMADAS_TXT.md
│   └── LOG_FORMATO.md
├── src/
│   ├── __init__.py
│   ├── main.py              # Orquestração principal do pipeline
│   ├── conversor_dxf.py     # Execução do ODA File Converter (DWG → DXF)
│   ├── leitor_dxf.py        # Leitura de DXF com biblioteca nativa (ezdxf)
│   ├── filtro_layers.py     # Carregamento e aplicação do filtro layers.txt
│   ├── banco_postgis.py     # Conexão, inserção e exclusão no PostgreSQL
│   └── checkpoint.py        # Leitura e gravação do log CSV/XLSX
├── config/
│   └── layers.txt           # Lista padrão de layers e atributos por camada
├── entrada/
│   └── *.dwg                # Arquivos DWG de entrada (colocar aqui para processar)
├── dxf_temp/                # Pasta temporária para DXFs (criada e limpa automaticamente)
└── logs/
    └── processamento.csv    # Log de checkpoint (criado automaticamente na primeira execução)
```

---

## Descrição de cada componente

### Pasta raiz

| Arquivo/Pasta | Função |
|---------------|--------|
| `README.md` | Visão geral do projeto, pré-requisitos e como executar |
| `requirements.txt` | Dependências Python do projeto |
| `.env.example` | Exemplo de variáveis de ambiente para conexão com o banco |

### Pasta `docs/`

Documentação técnica do projeto (plano, estrutura, especificações de camadas e log).

### Pasta `src/`

| Arquivo | Função |
|---------|--------|
| `main.py` | Orquestra todo o pipeline: carrega configurações, verifica checkpoint, dispara conversão, leitura, inserção e atualiza o log |
| `conversor_dxf.py` | Chama o ODA File Converter via linha de comando para converter DWG → DXF |
| `leitor_dxf.py` | Abre o DXF temporário, percorre entidades, extrai coordenadas e classificação geográfica |
| `filtro_layers.py` | Carrega `layers.txt` e filtra entidades por camada permitida |
| `banco_postgis.py` | Gerencia conexão com PostgreSQL, cria tabelas se não existirem, executa exclusão e inserção de feições |
| `checkpoint.py` | Lê e grava o arquivo de log CSV/XLSX que controla quais arquivos já foram processados |

### Pasta `config/`

| Arquivo | Função |
|---------|--------|
| `layers.txt` | Define quais layers do AutoCAD devem ser extraídos e quais atributos capturar por layer |

### Pasta `entrada/`

Local onde o usuário coloca os arquivos `.DWG` a serem processados. O pipeline lê tudo que estiver aqui com extensão `.dwg`.

### Pasta `dxf_temp/`

Pasta de trabalho temporária. Cada DWG é convertido para DXF aqui antes da leitura. Após a leitura, o arquivo DXF é excluído automaticamente. Não deve ser usada para armazenar arquivos permanentes.

### Pasta `logs/`

| Arquivo | Função |
|---------|--------|
| `processamento.csv` | Registro persistente de checkpoint. Contém o histórico de processamento por arquivo (nome, data, status, quantidades, assinatura). Criado automaticamente na primeira execução. |

---

## Convenções de nomenclatura

- Pastas em minúsculo, sem espaços (`dxf_temp`, `logs`, `src`, `entrada`).
- Arquivos Python em `snake_case` (`main.py`, `leitor_dxf.py`).
- Arquivo de configuração em `lowercase` (`layers.txt`).
- Log de checkpoint em `lowercase` (`processamento.csv`).

---

## Variáveis de ambiente (`.env`)

Criar a partir de `.env.example` com as credenciais do banco:

```env
PG_HOST=localhost
PG_PORT=5432
PG_USER=postgres
PG_PASSWORD=senha
PG_DATABASE=meu_banco
PG_SCHEMA=autocad
```

---

## Fluxo de trabalho esperado

1. Usuário coloca arquivos `.DWG` na pasta `entrada/`.
2. Usuário ajusta `config/layers.txt` se necessário.
3. Executa `python src/main.py`.
4. O pipeline processa apenas arquivos novos ou modificados.
5. Resultados são gravados no esquema `autocad` do PostgreSQL.
6. Log é atualizado em `logs/processamento.csv`.
7. Arquivos `.DXF` temporários são removidos de `dxf_temp/`.