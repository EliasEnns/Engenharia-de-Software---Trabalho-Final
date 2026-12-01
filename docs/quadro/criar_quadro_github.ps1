# Cria o quadro do projeto no GitHub Projects, com um cartão por item do
# backlog da Etapa 3. Versão para Windows (PowerShell).
#
# Na primeira vez, instale o GitHub CLI e feche e abra o terminal:
#   winget install --id GitHub.cli
# Depois, dentro da pasta do repositório:
#   gh auth login
#   gh auth refresh -s project
#   powershell -ExecutionPolicy Bypass -File docs\quadro\criar_quadro_github.ps1

[Console]::OutputEncoding = [Text.Encoding]::UTF8

# Roda o gh e para o script no primeiro erro.
function Invoke-Gh {
    & gh @args
    if ($LASTEXITCODE -ne 0) {
        throw "O comando gh $($args[0]) $($args[1]) falhou. Confira se rodou 'gh auth login' e 'gh auth refresh -s project'."
    }
}

$titulo = 'Solar da Liberdade: reservas e ocorrências'
$numero = (Invoke-Gh project create --owner '@me' --title $titulo --format json --jq .number).Trim()
Write-Host "Projeto criado com o número $numero"

& gh project link $numero --owner '@me' --repo 'EliasEnns/Engenharia-de-Software---Trabalho-Final' | Out-Null
if ($LASTEXITCODE -ne 0) { Write-Host 'Aviso: não liguei o quadro ao repositório. Dá para ligar pelo site, na aba Projects do repositório.' }

$cartoes = @(
    @('01. Estrutura do projeto em camadas, banco e esquema de dados',
      'História: Base. Prioridade: Must. Iteração: 1. Estimativa: 3 h.'),
    @('02. Entrada, sessão e perfis de síndico e morador',
      'História: HU01. Prioridade: Must. Iteração: 1. Estimativa: 4 h. Critérios de aceitação: CA01.1 a CA01.5.'),
    @('03. Cadastro de unidades e moradores',
      'História: HU02. Prioridade: Must. Iteração: 1. Estimativa: 4 h. Critérios de aceitação: CA02.1 a CA02.3.'),
    @('04. Cadastro de áreas comuns com taxa de uso',
      'História: HU03. Prioridade: Must. Iteração: 1. Estimativa: 2 h. Critérios de aceitação: CA03.1 a CA03.3.'),
    @('05. Marcação da unidade em atraso ou em dia',
      'História: HU04. Prioridade: Must. Iteração: 1. Estimativa: 2 h. Critérios de aceitação: CA04.1 a CA04.2.'),
    @('06. Testes do cadastro e do controle de acesso',
      'História: HU01 a HU04. Prioridade: Must. Iteração: 1. Estimativa: 2 h. Critérios de aceitação: CA01.1 a CA04.2.'),
    @('07. Regras de reserva RN01, RN03, RN04 e RN06 como funções testadas',
      'História: HU06, HU07. Prioridade: Must. Iteração: 2. Estimativa: 4 h. Critérios de aceitação: CA06.1 a CA06.7, CA07.1 a CA07.4.'),
    @('08. Pedido de reserva com resposta na hora',
      'História: HU06. Prioridade: Must. Iteração: 2. Estimativa: 4 h. Critérios de aceitação: CA06.1 a CA06.7.'),
    @('09. Agenda mensal de cada área',
      'História: HU05. Prioridade: Must. Iteração: 2. Estimativa: 3 h. Critérios de aceitação: CA05.1 a CA05.3.'),
    @('10. Cancelamento de reserva com a RN06',
      'História: HU07. Prioridade: Must. Iteração: 2. Estimativa: 2 h. Critérios de aceitação: CA07.1 a CA07.4.'),
    @('11. Pedido que aguarda regularização e confirmação ao ficar em dia',
      'História: HU08. Prioridade: Must. Iteração: 2. Estimativa: 3 h. Critérios de aceitação: CA08.1 a CA08.5.'),
    @('12. Testes de integração das reservas',
      'História: HU05 a HU08. Prioridade: Must. Iteração: 2. Estimativa: 2 h. Critérios de aceitação: CA05.1 a CA08.5.'),
    @('13. Regras de ocorrência da RN05 como funções testadas',
      'História: HU13. Prioridade: Must. Iteração: 3. Estimativa: 3 h. Critérios de aceitação: CA13.1 a CA13.6.'),
    @('14. Registro e acompanhamento de ocorrências com a RN08',
      'História: HU11, HU12. Prioridade: Must. Iteração: 3. Estimativa: 4 h. Critérios de aceitação: CA11.1 a CA11.3, CA12.1 a CA12.2.'),
    @('15. Tratamento pelo síndico e sinalização das atrasadas',
      'História: HU13. Prioridade: Must. Iteração: 3. Estimativa: 4 h. Critérios de aceitação: CA13.1 a CA13.6.'),
    @('16. Mural de comunicados',
      'História: HU14, HU15. Prioridade: Must. Iteração: 3. Estimativa: 3 h. Critérios de aceitação: CA14.1 a CA14.3, CA15.1 a CA15.2.'),
    @('17. Página inicial por perfil',
      'História: HU08, HU12, HU15. Prioridade: Must. Iteração: 3. Estimativa: 3 h. Critérios de aceitação: CA08.1 a CA08.5, CA12.1 a CA12.2, CA15.1 a CA15.2.'),
    @('18. Reserva e ocorrência em nome de uma unidade',
      'História: HU09. Prioridade: Should. Iteração: 4. Estimativa: 2 h. Critérios de aceitação: CA09.1 a CA09.2.'),
    @('19. Conferência de taxa, termo e checklist',
      'História: HU10. Prioridade: Should. Iteração: 4. Estimativa: 2 h. Critérios de aceitação: CA10.1 a CA10.3.'),
    @('20. Histórico de ações e exportação',
      'História: HU16. Prioridade: Should. Iteração: 4. Estimativa: 4 h. Critérios de aceitação: CA16.1 a CA16.4.'),
    @('21. Leitura dos comunicados e indicador de não lidos',
      'História: HU14, HU17. Prioridade: Should. Iteração: 4. Estimativa: 3 h. Critérios de aceitação: CA14.1 a CA14.3, CA17.1 a CA17.2.'),
    @('22. Testes de sistema e de desempenho',
      'História: Todas. Prioridade: Should. Iteração: 4. Estimativa: 4 h.'),
    @('23. Ajustes da segunda entrevista nas regras e nas telas',
      'História: Todas. Prioridade: Should. Iteração: 4. Estimativa: 3 h.')
)

foreach ($cartao in $cartoes) {
    Invoke-Gh project item-create $numero --owner '@me' --title $cartao[0] --body $cartao[1] | Out-Null
    Write-Host "  cartão: $($cartao[0])"
}

$url = Invoke-Gh project view $numero --owner '@me' --format json --jq .url
Write-Host "Quadro pronto: $url"
Write-Host 'No site, renomeie as colunas para Backlog, Pronto para fazer, Fazendo, Em revisão e Concluído.'
