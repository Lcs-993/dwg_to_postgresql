# Pipeline DWG → PostgreSQL (PostGIS)

Extração automatizada de dados geométricos de arquivos `.DWG` (AutoCAD Civil 3D) e carregamento em banco PostgreSQL com PostGIS, com detecção de arquivos novos e modificados para evitar reprocessamento desnecessário.

---

## Objetivo

Ler um ou mais arquivos `.DWG` de uma pasta, filtrar apenas as layers definidas em uma lista padrão (`layers.txt`), converter para `.DXF` temporário, extrair pontos, linhas e polígonos, e gravar no esquema `autocad` do PostgreSQL com o SRID SIRGAS2000-23S (EPSG:31983).

---

## Stack tecnológica

| Componente | Tecnologia |
|------------|------------|
| Linguagem | Python 3.10+ |
| Leitura de DXF | Biblioteca nativa de DXF (ex: `ezdxf`) |
| Conversão DWG → DXF | ODA File Converter (Open Design Alliance) ou equivalente de linha de comando |
| Banco de dados | PostgreSQL + PostGIS (já provisionado) |
| SRID | SIRGAS2000-23S (EPSG: 31983) |
| Sistema operacional | Windows ou Linux (sem dependência do AutoCAD instalado) |
| Log / Checkpoint | CSV ou XLSX na pasta do projeto |

---

## Estrutura do projeto

```text
pipeline_dwg_postgis/
├── README.md
├── docs/
│   ├── PLANO_PIPELINE.md
│   ├── ESTRUTURA_PROJETO.md
│   ├── CAMADAS_TXT.md
│   └── LOG_FORMATO.md
├── src/
│   ├── main.py              # Orquestração do pipeline
│   ├── conversor_dxf.py     # Chamada ao ODA File Converter
│   ├── leitor_dxf.py        # Leitura de DXF com ezdxf
│   ├── filtro_layers.py     # Filtro por layers.txt
│   ├── banco_postgis.py     # Inserção/exclusão no PostgreSQL
│   └── checkpoint.py        # Gerenciamento do log CSV/XLSX
├── config/
│   └── layers.txt           # Lista padrão de layers e atributos
├── entrada/
│   └── *.dwg                # Arquivos de entrada (colocar aqui)
├── ODA/                     # Instalação portátil do ODA File Converter
├── instalador_oda/          # Instalador original do ODA (referência)
├── dxf_temp/                # Pasta temporária (criada e limpa automaticamente)
├── logs/
│   └── processamento.csv    # Log de checkpoint (criado automaticamente)
└── requirements.txt
```

---

## Pré-requisitos

1. **PostgreSQL com PostGIS** já provisionado e acessível.
2. **ODA File Converter** mantido dentro da pasta da aplicação (instalação portátil em `ODA/`), sem depender de instalação em `C:\Program Files`.
3. **Python 3.10+** com dependências listadas em `requirements.txt`.
4. Pasta `entrada/` com os arquivos `.DWG` a serem processados.
5. Arquivo `config/layers.txt` com as camadas permitidas.

---

## Como executar

```bash
# 1. Instalar dependências
pip install -r requirements.txt

# 2. Configurar conexão com o banco (variáveis de ambiente ou arquivo .env)
# Exemplo: PG_HOST, PG_PORT, PG_USER, PG_PASSWORD, PG_DATABASE

# 3. Executar o pipeline
python src/main.py
```

### Modos de execução

O `executar.bat` exibe um menu com dois modos:

| Opção | Modo | Comportamento |
|-------|------|---------------|
| `1` | Apenas novos/alterados (padrão) | Usa o checkpoint: pula arquivos já processados e sem alterações. |
| `2` | Reprocessar todos | Ignora o checkpoint e converte novamente todos os DWGs da pasta `entrada/`. |
| `0` | Sair | Encerra o script. |

O mesmo controle existe na linha de comando:

```bash
python -m src.main                    # apenas novos/alterados
python -m src.main --reprocessar      # todos (alias: --todos)
python -m src.main --apenas-mudancas  # força o modo padrão
```

O modo usado aparece no cabeçalho do resumo final, junto com os totais da execução.

> O ODA File Converter é procurado primeiro em `ODA_CONVERTER_PATH` (`.env`) e,
> se o caminho não existir, automaticamente em `ODA/ODAFileConverter*/`.
> Mantenha a instalação portátil dentro da pasta do projeto.

O pipeline irá:
1. Carregar `config/layers.txt`.
2. Verificar o log de checkpoint (`logs/processamento.csv`).
3. Listar DWGs na pasta `entrada/`.
4. Detectar arquivos novos ou modificados.
5. Converter apenas os selecionados para `.DXF` em `dxf_temp/`.
6. Ler os DXF, filtrar por layer e inserir no PostgreSQL.
7. Excluir os `.DXF` temporários.
8. Atualizar o log de checkpoint.

---

## Atributos do shapefile

Cada shapefile em `saida_shp/` (`pontos.shp`, `linhas.shp`, `poligonos.shp`) possui as colunas:

| Campo | Conteúdo | Exemplo |
|-------|----------|---------|
| `source_fi` | Nome completo do arquivo DWG | `1021 - CHAPADÃO - RETIRO - PARTE I (...).dwg` |
| `layer_nam` | Nome da camada | `REDE_ELETRICA` |
| `elev` | Elevação da entidade | `0.0` |
| `arq_layer` | Código do arquivo + layer | `1021_TALHOES` |

> O limite de 10 caracteres do Shapefile vale para os **nomes dos campos**
> (`source_fi`, `layer_nam`, `elev`, `arq_layer`). Os valores não são truncados.

`arq_layer` corresponde à expressão QGIS
`trim(string_to_array("source_fi", '-')[0]) || '_' || "layer_nam"`:
pega o código antes do primeiro `-` e junta com a camada.

> Shapefiles gerados por versões anteriores tinham `source_fi` e `layer_nam`
> truncados em 10 caracteres. Rode o modo **Reprocessar todos** uma vez para
> migrar os registros antigos.

---

## Regras de negócio resumidas

- Apenas layers listadas em `layers.txt` são processadas.
- Apenas pontos, polilinhas abertas (linhas) e polilinhas fechadas (polígonos) são importadas.
- Círculos, arcos, blocos e HATCH são ignorados.
- Unidades: metros, escala 1:1.
- SRID: SIRGAS2000-23S (EPSG: 31983).
- Se um `source_file` já existir no banco, seus dados antigos são excluídos antes de inserir os novos (evita sobreposição).
- Arquivos já processados e inalterados são pulados (exceto no modo *Reprocessar todos*).
- `DXF_TEMP` é excluído após a leitura.

---

## Documentação detalhada

- `docs/PLANO_PIPELINE.md` — Plano completo do pipeline, etapas, fluxo e decisões.
- `docs/ESTRUTURA_PROJETO.md` — Estrutura detalhada de pastas e arquivos.
- `docs/CAMADAS_TXT.md` — Especificação do arquivo `layers.txt`.
- `docs/LOG_FORMATO.md` — Especificação do log/checkpoint.