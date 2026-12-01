#!/usr/bin/env bash
# Cria o quadro de acompanhamento no GitHub Projects com os itens do backlog
# da Etapa 3. Requer o GitHub CLI (gh) com sessão aberta.
#
#   gh auth login
#   gh auth refresh -s project
#   bash docs/quadro/criar_quadro_github.sh
#
# O script cria o projeto na sua conta e um cartão por item. Depois, no
# site, renomeie as colunas para Backlog, Pronto para fazer, Fazendo,
# Em revisão e Concluído, e defina o limite de 2 itens em Fazendo e em
# Em revisão. No Windows, use criar_quadro_github.ps1.
set -euo pipefail

TITULO="Solar da Liberdade: reservas e ocorrências"
NUMERO=$(gh project create --owner "@me" --title "$TITULO" --format json --jq .number)
echo "Projeto criado com o número $NUMERO"
gh project link "$NUMERO" --owner "@me" \
  --repo "EliasEnns/Engenharia-de-Software---Trabalho-Final" > /dev/null \
  || echo "Aviso: não liguei o quadro ao repositório. Dá para ligar pelo site."

cartao() {
  gh project item-create "$NUMERO" --owner "@me" --title "$1" --body "$2" > /dev/null
  echo "  cartão: $1"
}

cartao "01. Estrutura do projeto em camadas, banco e esquema de dados" "História: Base. Prioridade: Must. Iteração: 1. Estimativa: 3 h."
cartao "02. Entrada, sessão e perfis de síndico e morador" "História: HU01. Prioridade: Must. Iteração: 1. Estimativa: 4 h. Critérios de aceitação: CA01.1 a CA01.5."
cartao "03. Cadastro de unidades e moradores" "História: HU02. Prioridade: Must. Iteração: 1. Estimativa: 4 h. Critérios de aceitação: CA02.1 a CA02.3."
cartao "04. Cadastro de áreas comuns com taxa de uso" "História: HU03. Prioridade: Must. Iteração: 1. Estimativa: 2 h. Critérios de aceitação: CA03.1 a CA03.3."
cartao "05. Marcação da unidade em atraso ou em dia" "História: HU04. Prioridade: Must. Iteração: 1. Estimativa: 2 h. Critérios de aceitação: CA04.1 a CA04.2."
cartao "06. Testes do cadastro e do controle de acesso" "História: HU01 a HU04. Prioridade: Must. Iteração: 1. Estimativa: 2 h. Critérios de aceitação: CA01.1 a CA04.2."
cartao "07. Regras de reserva RN01, RN03, RN04 e RN06 como funções testadas" "História: HU06, HU07. Prioridade: Must. Iteração: 2. Estimativa: 4 h. Critérios de aceitação: CA06.1 a CA06.7, CA07.1 a CA07.4."
cartao "08. Pedido de reserva com resposta na hora" "História: HU06. Prioridade: Must. Iteração: 2. Estimativa: 4 h. Critérios de aceitação: CA06.1 a CA06.7."
cartao "09. Agenda mensal de cada área" "História: HU05. Prioridade: Must. Iteração: 2. Estimativa: 3 h. Critérios de aceitação: CA05.1 a CA05.3."
cartao "10. Cancelamento de reserva com a RN06" "História: HU07. Prioridade: Must. Iteração: 2. Estimativa: 2 h. Critérios de aceitação: CA07.1 a CA07.4."
cartao "11. Pedido que aguarda regularização e confirmação ao ficar em dia" "História: HU08. Prioridade: Must. Iteração: 2. Estimativa: 3 h. Critérios de aceitação: CA08.1 a CA08.5."
cartao "12. Testes de integração das reservas" "História: HU05 a HU08. Prioridade: Must. Iteração: 2. Estimativa: 2 h. Critérios de aceitação: CA05.1 a CA08.5."
cartao "13. Regras de ocorrência da RN05 como funções testadas" "História: HU13. Prioridade: Must. Iteração: 3. Estimativa: 3 h. Critérios de aceitação: CA13.1 a CA13.6."
cartao "14. Registro e acompanhamento de ocorrências com a RN08" "História: HU11, HU12. Prioridade: Must. Iteração: 3. Estimativa: 4 h. Critérios de aceitação: CA11.1 a CA11.3, CA12.1 a CA12.2."
cartao "15. Tratamento pelo síndico e sinalização das atrasadas" "História: HU13. Prioridade: Must. Iteração: 3. Estimativa: 4 h. Critérios de aceitação: CA13.1 a CA13.6."
cartao "16. Mural de comunicados" "História: HU14, HU15. Prioridade: Must. Iteração: 3. Estimativa: 3 h. Critérios de aceitação: CA14.1 a CA14.3, CA15.1 a CA15.2."
cartao "17. Página inicial por perfil" "História: HU08, HU12, HU15. Prioridade: Must. Iteração: 3. Estimativa: 3 h. Critérios de aceitação: CA08.1 a CA08.5, CA12.1 a CA12.2, CA15.1 a CA15.2."
cartao "18. Reserva e ocorrência em nome de uma unidade" "História: HU09. Prioridade: Should. Iteração: 4. Estimativa: 2 h. Critérios de aceitação: CA09.1 a CA09.2."
cartao "19. Conferência de taxa, termo e checklist" "História: HU10. Prioridade: Should. Iteração: 4. Estimativa: 2 h. Critérios de aceitação: CA10.1 a CA10.3."
cartao "20. Histórico de ações e exportação" "História: HU16. Prioridade: Should. Iteração: 4. Estimativa: 4 h. Critérios de aceitação: CA16.1 a CA16.4."
cartao "21. Leitura dos comunicados e indicador de não lidos" "História: HU14, HU17. Prioridade: Should. Iteração: 4. Estimativa: 3 h. Critérios de aceitação: CA14.1 a CA14.3, CA17.1 a CA17.2."
cartao "22. Testes de sistema e de desempenho" "História: Todas. Prioridade: Should. Iteração: 4. Estimativa: 4 h."
cartao "23. Ajustes da segunda entrevista nas regras e nas telas" "História: Todas. Prioridade: Should. Iteração: 4. Estimativa: 3 h."

echo "Quadro pronto: $(gh project view "$NUMERO" --owner "@me" --format json --jq .url)"
