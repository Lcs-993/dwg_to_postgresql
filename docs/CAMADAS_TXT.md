# Especificação: arquivo layers.txt

O arquivo `config/layers.txt` define quais camadas (layers) do AutoCAD devem ser processadas pelo pipeline e quais atributos devem ser capturados para cada uma.

---

## Localização

`config/layers.txt`

---

## Formato do arquivo

Cada linha representa uma camada permitida. O formato é delimitado por ponto e vírgula (`;`):

```
NOME_LAYER;ATTR_1;ATTR_2;ATTR_3;...
```

- **Coluna 1:** Nome exato da layer no AutoCAD (case-sensitive, dependendo da fonte do DWG).
- **Colunas seguintes:** Nomes dos atributos que devem ser capturados para entidades dessa layer (ex: `handle`, `color`, `elevation`, `block_name`).

> Nota: nesta fase de implementação, as tabelas do banco são genéricas e armazenam apenas `source_file`, `layer_name`, `elevation` e `geom`. Os atributos listados no `layers.txt` são usados para controle interno de quais dados extrair durante a leitura do DXF, mas não são gravados como colunas fixas nas tabelas atuais.

---

## Exemplo prático

```text
ESTRUTURA;handle;color;elevation
PILAR;handle;color;block_name
VIGA;handle;color;elevation
LAJE;handle;color
REDE_ELETRICA;handle;color;elevation
REDE_HIDRAULICA;handle;color;elevation
TOPOGRAFIA;handle;color;elevation
```

---

## Regras

1. **Camadas não listadas são ignoradas:** qualquer entidade pertencente a uma layer que não apareça no `layers.txt` será descartada.
2. **Camadas vazias:** se uma layer listada no arquivo não existir em um determinado DWG, simplesmente não haverá nada a extrair para ela naquele arquivo.
3. **Edição a qualquer momento:** o arquivo pode ser editado entre execuções. Na próxima rodada, o pipeline carregará a nova lista.
4. **Um layer por linha:** não misture múltiplas camadas na mesma linha.

---

## Como editar

Use qualquer editor de texto (Bloco de Notas, VS Code, Notepad++, etc.). Salve com codificação UTF-8 e quebra de linha adequada ao sistema (CRLF no Windows, LF no Linux).