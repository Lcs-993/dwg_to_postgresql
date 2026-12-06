# Especificação: Log de Checkpoint (processamento.csv)

O arquivo de log funciona como o estado persistente do pipeline. Ele registra quais arquivos `.DWG` já foram processados, com que resultado e sob quais condições, permitindo pular arquivos inalterados e reprocessar apenas os modificados.

---

## Localização

`logs/processamento.csv` (ou `.xlsx`, conforme definido na execução)

---

## Formato

CSV delimitado por vírgula (`,`) com cabeçalho na primeira linha.

---

## Colunas

| Coluna | Tipo | Descrição |
|--------|------|-----------|
| `nome_arquivo` | Texto | Nome do arquivo `.DWG` processado (ex: `projeto_01.dwg`) |
| `data_processamento` | Data/Hora | Data e hora da última execução sobre este arquivo |
| `status` | Texto | `SUCESSO`, `ERRO` ou `PULADO` |
| `qtd_pontos` | Inteiro | Quantidade de registros inseridos em `autocad.dwg_points` |
| `qtd_linhas` | Inteiro | Quantidade de registros inseridos em `autocad.dwg_lines` |
| `qtd_poligonos` | Inteiro | Quantidade de registros inseridos em `autocad.dwg_polygons` |
| `ultima_modificacao_dwg` | Data/Hora | Data/hora de modificação do arquivo no sistema de arquivos (assinatura) |
| `tamanho_dwg_bytes` | Inteiro | Tamanho do arquivo em bytes (parte da assinatura) |
| `hash_dwg` | Texto | (Opcional) Hash MD5 ou SHA do conteúdo do arquivo para detecção mais precisa de alterações |
| `mensagem_erro` | Texto | Detalhe do erro, preenchido apenas se `status = ERRO` |

---

## Exemplo de conteúdo

```csv
nome_arquivo,data_processamento,status,qtd_pontos,qtd_linhas,qtd_poligonos,ultima_modificacao_dwg,tamanho_dwg_bytes,hash_dwg,mensagem_erro
projeto_01.dwg,2026-12-05 08:10:00,SUCESSO,12,45,8,2026-12-04 14:30:00,2048000,,
projeto_02.dwg,2026-12-05 08:12:00,ERRO,0,0,0,2026-12-04 15:00:00,1536000,,Arquivo corrompido ou protegido
projeto_03.dwg,2026-12-05 08:15:00,SUCESSO,5,20,3,2026-12-04 16:00:00,3100000,,
```

---

## Regras de uso pelo pipeline

1. **Arquivo não está no log:** considerado novo → será processado.
2. **Arquivo no log com `SUCESSO` e assinatura igual:** considerado já processado → será pulado.
3. **Arquivo no log com assinatura diferente:** considerado modificado → será reprocessado.
4. **Arquivo no log com `ERRO:** será tentado novamente na próxima execução.

---

## Detecção de alterações (assinatura)

A assinatura padrão combina:
- `ultima_modificacao_dwg`: timestamp de modificação do arquivo no SO
- `tamanho_dwg_bytes`: tamanho em bytes

Para maior precisão, pode-se adicionar `hash_dwg` (hash do conteúdo binário), útil quando a data de modificação não reflete alterações reais no conteúdo.

---

## Persistência

O log é reescrito ou atualizado ao final de cada execução do pipeline. Não excluir esse arquivo manualmente, pois ele é o checkpoint que evita reprocessamento desnecessário.

Se precisar reprocessar todos os arquivos do zero, exclua o `processamento.csv` e execute o pipeline novamente.