# Solar da Liberdade: reservas e ocorrências

Trabalho final de Engenharia de Software (UniSATC, 8ª fase).
Grupo: Kauan Nunes Aguiar, Michel Almeida da Rosa e Elias Enns.

Sistema web para o condomínio Solar da Liberdade com quatro módulos:
cadastro, reservas de áreas comuns, ocorrências e mural de comunicados.
As regras de negócio estão descritas no documento da Etapa 2, levantadas nas
entrevistas com a síndica e com uma moradora e no regimento interno de 06/10/2026.

## Como rodar

É preciso ter Python 3.10 ou mais novo.

```
python -m venv .venv
.venv\Scripts\activate            (no Linux ou Mac: source .venv/bin/activate)
pip install -r requirements.txt

flask --app solar init-db         cria o banco solar.db
flask --app solar popular-demo    preenche com dados fictícios
flask --app solar run             abre em http://127.0.0.1:5000
```

Usuários da demonstração, todos com a senha `solar1234`:

| Perfil  | E-mail                   |
|---------|--------------------------|
| Síndico | sindico@solar.local      |
| Morador | morador101@solar.local   |
| Morador com condomínio em atraso | morador302@solar.local |

Os dados da demonstração são inventados. Para uso real, crie um banco
vazio com `init-db` e cadastre o primeiro síndico com
`flask --app solar criar-sindico`.

Variáveis de ambiente: `SOLAR_BANCO` (caminho do arquivo do banco) e
`SOLAR_SECRET` (chave da sessão, obrigatória em uso real).

## Como testar

```
pytest                                   roda os 186 testes
coverage run --branch --source=solar -m pytest
coverage report                          mostra a cobertura
```

O nome de cada teste traz o critério de aceitação que ele verifica:
`test_ca06_2_...` confere o critério CA06.2 da Etapa 2.

## Onde está cada coisa

```
solar/
  dominio/        regras de negócio puras, sem banco e sem web
    regras_reserva.py      RN01 a RN04 e RN06
    regras_ocorrencia.py   RN05
  servicos/       casos de uso: carregam dados, aplicam regras, gravam
  persistencia/   SQL: esquema.sql, repositorios.py, banco.py, copia.py
  web/            rotas Flask, sessão e controle de acesso, telas, CSS
  comandos.py     comandos de terminal
  relogio.py      hora de Brasília
  formatos.py     dinheiro e datas
tests/
  unidade/        regras puras
  integracao/     serviços com banco de verdade
  sistema/        fluxos completos pelo navegador simulado
docs/diagramas/   fontes PlantUML e imagens dos diagramas
```

Para mudar um valor de regra, como o limite de reservas por mês, edite a
constante no início de `solar/dominio/regras_reserva.py` e rode os testes.

## Cópia de segurança

```
flask --app solar copia-seguranca --pasta copias
```

Grava `copias/solar-AAAA-MM-DD.db` e apaga cópias com mais de 30 dias.
Para restaurar, pare o sistema e coloque o arquivo no lugar de `solar.db`.
