# Spec de exemplo — valida o pipeline sem depender de chat web

Implemente o arquivo `calc.py` com uma funcao
`parse_number(texto: str) -> float` que retorna o valor numerico
(estrutura de retorno: `{'valor': float}` conceitual, retorno direto float):

- aceita virgula ou ponto como separador decimal;
- remove espacos das bordas e internos;
- aceita sinal negativo;
- levanta `ValueError` para entrada vazia ou nao numerica.

Use apenas biblioteca padrão, sem dependencias externas.
CLI: nenhuma; o modulo e importado pelos testes (`from calc import parse_number`).
Escreva apenas o arquivo `calc.py`, sem texto explicativo fora do bloco de codigo.
