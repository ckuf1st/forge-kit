Escreva APENAS o arquivo `csvsume.py`. Use `# csvsume.py` como primeira linha do código.

Implemente uma função:

    def summary(caminho) -> dict

Regras:

1. O arquivo é um CSV UTF-8 com cabeçalho obrigatório: `nome,valor,status`.
2. Some o campo `valor` das linhas cujo `status`, normalizado com `.strip()` e `.lower()`, seja exatamente `ok`.
3. O valor pode vir como `10`, `1,5` (vírgula decimal) ou `1.5` (ponto decimal). Aceite os dois formatos.
4. Linhas com valor inválido, colunas faltando ou dados ausentes NÃO interrompem o processamento: conte em `linhas_invalidas` e acrescente uma mensagem legível à lista `erros`.
5. Retorne exatamente este dicionário:
   `{"total": float, "linhas_validas": int, "linhas_invalidas": int, "erros": list[str]}`
6. Arquivo inexistente deve levantar `FileNotFoundError`.
7. Arquivo vazio (sem cabeçalho) retorna `total` 0.0, `linhas_validas` 0, `linhas_invalidas` 0 e `erros` `[]`.
8. Use apenas a biblioteca padrão (`csv`, `json`, `os`, etc.). Nenhuma dependência externa.
9. Inclua um bloco `if __name__ == "__main__":` que aceite o caminho do CSV como argumento e imprima o resultado com `json.dumps(..., ensure_ascii=False)`.

Não escreva explicações longas. Apenas o código.
