# Plano do Pipeline: DWG em Lote → PostgreSQL (PostGIS)

Este documento detalha o fluxo, a arquitetura, as regras de negócio e as decisões de design para a automação de extração de dados de arquivos `.DWG` para PostgreSQL com PostGIS.

---

## 1. Visão geral

O pipeline processa arquivos `.DWG` de uma pasta de entrada, converte cada um para `.DXF` temporário, lê as entidades geométricas com uma biblioteca nativa de DXF, filtra por uma lista padrão de layers (`layers.txt`), e carrega pontos, linhas e polígonos no esquema `autocad` do banco PostgreSQL com PostGIS (SRID SIRGAS2000-23S).

Não há dependência do AutoCAD Civil 3D durante a execução, permitindo rodar em servidor ou máquina sem interface gráfica.

---

## 2. Arquitetura de alto nível

```mermaid
flowchart TD
    A[Pasta entrada/*.dwg] --> B[Carregar layers.txt]
    B --> C[Carregar log checkpoint]
    C --> D[Listar DWGs na pasta]
    D --> E{Detecção de alterações}
    E -->|Arquivo novo| F[Processar]
    E -->|Arquivo modificado| F
    E -->|Arquivo inalterado| G[Pular arquivo]
    F --> H[Converter DWG → DXF_TEMP]
    H --> I[Ler DXF com biblioteca nativa]
    I --> J[Filtrar por layer]
    J --> K[Classificar: Ponto / Linha / Polígono]
    K --> L{source_file existe no banco?}
    L -->|Sim| M[Excluir registros antigos]
    L -->|Não| N[Inserir diretamente]
    M --> N
    N --> O[Excluir DXF_TEMP]
    O --> P[Atualizar log checkpoint]
    G --> P
    P --> Q[Resumo do lote]
```

---

## 3. Etapas detalhadas

### Etapa 1 — Carregar `layers.txt`
Ler o arquivo `config/layers.txt` e montar um dicionário de camadas permitidas com os atributos a serem capturados por layer.

Formato: `NOME_LAYER;ATTR_1;ATTR_2;...`

### Etapa 2 — Carregar log de checkpoint
Carregar o arquivo `logs/processamento.csv` (ou `.xlsx`) que contém o histórico de processamento por `source_file`, incluindo:
- Nome do arquivo
- Data/Hora do processamento
- Status (`SUCESSO`, `ERRO`, `PULADO`)
- Quantidade de pontos, linhas e polígonos inseridos
- Assinatura do arquivo (data de modificação + tamanho, opcionalmente hash)

### Etapa 3 — Listar DWGs na pasta
Digitalizar a pasta `entrada/` e listar todos os arquivos com extensão `.DWG`.

### Etapa 4 — Detecção de alterações (checkpoint)
Para cada DWG encontrado, comparar com o log:

| Situação | Ação |
|----------|------|
| Arquivo não está no log | **Processar** (arquivo novo) |
| Arquivo está no log, assinatura igual, status `SUCESSO` | **Pular** (não reprocessar) |
| Arquivo está no log, assinatura diferente | **Reprocessar** (arquivo modificado) |
| Arquivo está no log, status `ERRO` | **Processar** (tentar novamente) |

A assinatura pode ser composta por: data de última modificação + tamanho em bytes (ou hash MD5/SHA para maior precisão).

### Etapa 5 — Conversão DWG → DXF
Para cada arquivo selecionado na etapa anterior, chamar o ODA File Converter (ou equivalente) para gerar um `.DXF` temporário na pasta `dxf_temp/`.

O nome do DXF temporário deve manter referência ao DWG de origem.

### Etapa 6 — Leitura do DXF
Abrir o `.DXF` temporário com a biblioteca nativa de DXF e percorrer as entidades do espaço de modelo.

### Etapa 7 — Filtro por layer
Ignorar qualquer entidade cuja camada não esteja listada no `layers.txt`.

### Etapa 8 — Classificação geográfica
Mapear entidades para o tipo geométrico:

| Entidade CAD | Condição | Destino | Geometria PostGIS |
|--------------|----------|---------|-------------------|
| `AcDbPoint` | Layer em `layers.txt` | `autocad.dwg_points` | `Point` |
| `AcDbLine` | Layer em `layers.txt` | `autocad.dwg_lines` | `LineString` |
| `AcDbLwPolyline` aberta | Layer em `layers.txt` | `autocad.dwg_lines` | `LineString` |
| `AcDbLwPolyline` fechada | Layer em `layers.txt` | `autocad.dwg_polygons` | `Polygon` |
| `AcDbCircle` | Qualquer layer | Ignorar | — |
| `AcDbArc` | Qualquer layer | Ignorar | — |
| Outras | Qualquer layer | Ignorar | — |

### Etapa 9 — Inserção no banco (com substituição de dados)
Para cada arquivo processado:

1. Verificar se o `source_file` já existe nas tabelas `autocad.dwg_points`, `autocad.dwg_lines` e `autocad.dwg_polygons`.
2. Se existir, **excluir todos os registros antigos** daquele `source_file` nas três tabelas.
3. Inserir as novas feições extraídas.

A exclusão e a inserção devem ocorrer na **mesma transação** do PostgreSQL para garantir atomicidade.

### Etapa 10 — Limpeza de temporários
Fechar o `.DXF` e excluí-lo da pasta `dxf_temp/`.

### Etapa 11 — Atualização do log
Gravar ou atualizar a linha no `logs/processamento.csv` com:
- Nome do arquivo
- Data/Hora
- Status
- Quantidades inseridas por tipo
- Nova assinatura do arquivo
- Mensagem de erro (se aplicável)

---

## 4. Regras de negócio

1. **Whitelist de layers:** apenas camadas listadas em `layers.txt` são processadas.
2. **Entidades permitidas:** apenas pontos, polilinhas abertas e polilinhas fechadas.
3. **Unidades fixas:** metros, escala 1:1 (sem fator de conversão).
4. **SRID fixo:** SIRGAS2000-23S (EPSG: 31983).
5. **Substituição por source_file:** se o arquivo já existe no banco, dados antigos são excluídos antes de inserir os novos. Isso evita sobreposição de geometrias quando o usuário substitui um DWG por uma versão editada com o mesmo nome.
6. **Não reprocessamento:** arquivos inalterados e com status `SUCESSO` são pulados.
7. **DXF temporário:** excluído imediatamente após a leitura.
8. **Execução leve:** não requer AutoCAD instalado; roda em servidor ou máquina sem interface gráfica.

---

## 5. Modelo de dados no PostgreSQL

**Esquema:** `autocad`

### Tabelas genéricas de implementação

| Tabela | Geometria | Colunas comuns |
|--------|-----------|----------------|
| `autocad.dwg_points` | `Point` | `source_file`, `layer_name`, `elevation`, `geom` |
| `autocad.dwg_lines` | `LineString` | `source_file`, `layer_name`, `elevation`, `geom` |
| `autocad.dwg_polygons` | `Polygon` | `source_file`, `layer_name`, `elevation`, `geom` |

**Colunas:**
- Identificador (chave primária, auto-incremento)
- `source_file` TEXT — nome do arquivo `.DWG` de origem
- `layer_name` TEXT — nome da camada
- `elevation` DOUBLE PRECISION — elevação Z em metros
- `geom` geometry — geometria com SRID 31983

**Índices recomendados:**
- B-tree em `source_file` e `layer_name`
- GIST em `geom`

> Após validação, essas tabelas genéricas serão direcionadas para as tabelas de produção definitivas.

---

## 6. Exemplo de `layers.txt`

```
ESTRUTURA;handle;color;elevation
PILAR;handle;color;block_name
REDE_ELETRICA;handle;color;elevation
REDE_HIDRAULICA;handle;color;elevation
```

---

## 7. Exemplo de log (`processamento.csv`)

| nome_arquivo | data_processamento | status | qtd_pontos | qtd_linhas | qtd_poligonos | ultima_modificacao | tamanho_bytes | mensagem_erro |
|--------------|-------------------|--------|------------|------------|---------------|--------------------|---------------|---------------|
| projeto_01.dwg | 2026-12-05 08:10:00 | SUCESSO | 12 | 45 | 8 | 2026-12-04 14:30:00 | 2048000 | |
| projeto_02.dwg | 2026-12-05 08:12:00 | ERRO | 0 | 0 | 0 | 2026-12-04 15:00:00 | 1536000 | Arquivo corrompido |
| projeto_03.dwg | 2026-12-05 08:15:00 | SUCESSO | 5 | 20 | 3 | 2026-12-04 16:00:00 | 3100000 | |

---

## 8. Pontos de atenção e riscos

- **ODA File Converter:** deve estar instalado e acessível via linha de comando.
- **Versões do DWG:** o conversor deve suportar a versão dos arquivos (R13 até recentes).
- **Polilinhas 3D:** definir se projeta em 2D ou armazena geometria 3D.
- **Espaço em disco:** `dxf_temp/` é esvaziado a cada arquivo, mas arquivos órfãos podem ficar em caso de falha.
- **Concorrência no log:** se múltiplas instâncias rodarem simultaneamente, o CSV/XLSX pode corromper. Recomendado execução única ou bloqueio de arquivo.
- **Arquivos bloqueados:** se um DWG estiver aberto em outro programa, pode impedir leitura ou cálculo de hash. Tratar como erro e tentar novamente na próxima execução.

---

## 9. O que está fechado

- Abordagem sem AutoCAD (DXF_TEMP + leitura nativa)
- Processamento em lote por pasta com detecção de alterações
- `layers.txt` como fonte de layers permitidas
- Tabelas genéricas no esquema `autocad`
- Colunas comuns: `source_file`, `layer_name`, `elevation`, `geom`
- SRID SIRGAS2000-23S; unidades em metros
- Log em CSV ou XLSX servindo como checkpoint
- DXF_TEMP excluído após leitura
- Substituição de dados por `source_file` (exclusão prévia antes de inserir)