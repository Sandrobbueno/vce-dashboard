# Dashboard semanal · Formação Lean Volvo CE (escola ES: CDM, Ascendum, Rieder · escola PT: Nors, Gotemburgo, Tracbel, Dinâmica Equipamentos)

Fonte de verdade: repositório privado GitHub `Sandrobbueno/vce-dashboard` (desde 16/10/2026). Cópia das saídas no Dropbox: `Brazil LEAN/Universidades Lean/VCE/Turmas 2026`. Criado em 14/10/2026.

## Arquitetura (16/10/2026)
A rede das tarefas agendadas do Claude bloqueia `api.hotscool.com` e a liberação feita no ambiente de nuvem "Default" não se aplica a elas (testado em 14 e 16/10). Por isso o trabalho é dividido:
1. **GitHub Actions** (`.github/workflows/semanal.yml`), segunda 07:30 Brasília: testa a API, extrai, gera HTML/e-mail/PDF, passa pela guarda de confidencialidade e faz commit em `history/`, `out/` e `04_PDFs_Semanais/`. A chave da Hotscool fica no segredo `HOTSCOOL_KEY_ES` do repositório, nunca no código.
2. **Envio ao Dropbox pelo próprio Actions** (`dropbox_upload.py`): PDFs datados em `04_PDFs_Semanais/` e saídas em `03_Dashboard/` da pasta Turmas 2026. Autorização única via app do Dropbox (segredos no GitHub).
3. **E-mail aos dealers: o Sandro envia à mão**, com o PDF anexo (decisão de 16/10/2026: o corpo em tabelas ficou poluído e o conector do Outlook não anexa arquivos). `out/<data>/<dealer>_email.html` tem o texto curto em espanhol para copiar.
4. **Tarefa agendada do Claude**, segunda 07:51: confere se a rodada do dia existe, registra os números no doc do projeto e manda um resumo ao Sandro. Não chama a API nem envia e-mail.
Se a rodada do Actions falhar, a tarefa do Claude encontra `out/` sem a data do dia e para, avisando o Sandro. Alternativa manual: rodada no chat com o Mac ligado (extract.js pelo navegador interno).

## Estrutura da pasta Turmas 2026 (reorganizada em 14/10/2026)
| Pasta | Conteúdo |
|---|---|
| `00_Chaves_API/` | `chave_api_es.txt` (escola em espanhol) e, quando existir, `chave_api_pt.txt`. Só a chave, nada mais. Não copiar para outro lugar. |
| `01_Inscricoes/` | Planilha de interessados e lista de bloqueio. |
| `02_Importacao_Plataforma/` | CSVs importados na Hotscool por programa e idioma, e os não importáveis. Foi a origem do roster até 03/12/2026. |
| `03_Dashboard/` | Este pipeline (abaixo). |
| `04_PDFs_Semanais/` | Um PDF por dealer e por semana, nome `AAAA-MM-DD_<Dealer>_Avance_Semanal.pdf`, mais `AAAA-MM-DD_Consolidado_Interno.pdf`. Para enviar, pegar sempre a data mais recente. |

## O que é
Um e-mail por dealer (CDM, Ascendum, Rieder), em espanhol, toda segunda, com inscritos, situação e avanço de cada participante nas duas formações (Expertos Lean 2026 e Liderazgo Lean), mais a evolução semanal. Cada dealer vê **só a sua gente**. Há também um consolidado interno (português) com todos os dealers, os inscritos sem cadastro e quem está na plataforma fora do roster. O roster de cada semana sai da extração da Hotscool; o config só guarda exceção.

## Arquivos
| Arquivo | Para quê |
|---|---|
| `config_es.json`, `config_pt.json` | Trilhas (cursos de cada programa), dealers, **domínios** (o mapa domínio → dealer), destinatários, `excluir_dominios`, e as exceções `incluir` / `excluir` / `notas`. É o que o Sandro edita. Não há mais lista de turma. |
| `roster.py` | Monta o roster a partir do dump: matrícula no programa 2026, dealer pelo domínio, fora bloqueado/inativo e fora de `excluir_dominios`. |
| `extract.py` | Extração direta da API (quando `api.hotscool.com` for alcançável). Grava `history/dump_<lang>_AAAA-MM-DD.json`, com turma (`tu`), estado (`st`) e acesso ao curso (`acc`) quando a API manda. |
| `extract.js` | Mesma extração pelo navegador interno do app Claude (caminho atual, API bloqueada no ambiente em nuvem). |
| `build.py` | Gera `out/<lang>/<data>/`: `<dealer>.html` (dashboard completo), `<dealer>_email.html` (corpo do e-mail), `consolidado.html`, `resumen.json`. O roster vem de `roster.py`. |
| `build.py.b64` | Cópia do `build.py` em base64. **Em sessão na nuvem, ler esta e decodificar**: o `fetch` do conector do Dropbox apaga as tags HTML de dentro das strings do `.py` e quebra o gerador. |
| `pdf.py` | Converte os HTML em PDF (A4 paisagem) com o Chromium do Playwright e grava as cópias datadas em `../04_PDFs_Semanais/`. |
| `history/` | Um dump por semana. É daqui que sai a coluna Δ (vs. dump anterior) e a série "Evolução semanal". **Nunca apagar.** |
| `out/<data>/` | Saídas de cada semana (HTML, e-mail, PDF, resumen.json). |

A chave da API está em `../00_Chaves_API/chave_api_es.txt` (só a chave, 96 caracteres hexadecimais). `extract.py` lê a variável `HOTSCOOL_KEY_ES` ou esse arquivo. Nunca entra em HTML, dump ou e-mail.

## Escola em português (adicionada em 16/10/2026)
- Plataforma "Lean Dealers Academy" (PT), chave `HOTSCOOL_KEY_PT`. Turma cadastrada em 01/10/2026 (início da turma para o cálculo de "acessaram").
- Roster inicial: `importacao_BRASIL_ESPECIALISTAS.csv` (42) e `importacao_BRASIL_LIDERANCA.csv` (18). Desde 04/12/2026 essa lista não manda mais: vale a matrícula na Hotscool. Dealers: Nors (2287), Gotemburgo (2313), Tracbel (2314), Dinâmica Equipamentos (2285).
- Trilha "Especialistas Lean 2026" (id 1311) = Valor 22782, **Os 5 esses 22786** (confirmado pelo Sandro em 16/10/2026; a escola tem outro curso "5 esses" 24798 que não é o da trilha), Gemba 22794, Kanban 24172, Ferramentas de Gestão e Qualidade 22795.
- Liderança Lean = curso 21427 (17 dos 18 líderes estão matriculados só nele).
- Saídas em português; PDFs `AAAA-MM-DD_<Dealer>_Avanco_Semanal.pdf`, consolidado `_Consolidado_Interno_PT.pdf`, textos `_Textos_Email_PT.txt`.

## Regras de cálculo (decididas em 14/10/2026, valem para as duas escolas)
1. **A plataforma manda no roster** (desde 04/12/2026). Quem aparece no relatório de um dealer é quem a extração da Hotscool mostra assim:
   - **Matriculado** num programa VCE 2026 que o relatório cobre: Expertos (`id_trilha` 1298), Liderazgo (622), Especialistas (1311) ou Liderança (a ficha não tem trilha; o curso é o 21427). A matrícula é a trilha do programa — o mesmo `id_trilha` que a extração já usava —, ou uma turma de curso cujo nome traz "2026" e a palavra do programa, ou, quando a ficha não traz a trilha (a API não atribui trilha; ver abaixo), matrícula num curso do programa com cadastro a partir de `inicio_turma` e cargo do programa (Especialistas/Expertos ou Liderança/Liderazgo, inclusive a grafia "Lidenrança").
   - **Dealer pelo domínio do e-mail.** O mapa está em `dealers.*.dominios`, montado a partir do roster de 04/12/2026: `cdm.com.pa` e `cdm.co.cr` → cdm, `ascendum.mx` → ascendum, `rieder.com.py` → rieder, `nors.com` → nors, `gotemburgo.com.br` → gotemburgo, `tracbel.com.br` → tracbel, `dinamicaequip.com.br` → dinamica.
   - **Bloqueado ou inativo fica de fora.** A extração grava `st` (status do aluno, se a API mandar) e `acc` (`GET /v1/students/course/access/{id}/{curso}`). Status de aluno 2 ou 0, ou acesso bloqueado num curso que a pessoa não concluiu, tira da regra automática. Acesso "Bloqueado" num curso já em 100% é o curso fechado depois de concluído e não tira. Quem está em `incluir` fica mesmo assim: a entrada explícita vale sobre o bloqueio e sobre a trilha vazia.
   - **`excluir_dominios`** continua (`leandealers.com`, `hotscool.com`).
   Quem está no programa de especialistas/expertos e também no de liderança entra **só na liderança**. O avanço da outra trilha fica na coluna à parte e não entra na média do programa de especialistas.
   `incluir` declara `email`, `nome`, `dealer`, `programa` e `nota`. Serve para o e-mail que o domínio não coloca e para quem a regra automática não vê e fica por decisão. Em 04/12/2026 ficaram aí Wilson Quiroz e Xavier Acevedo (CDM, expertos), Leonela Cordero, Herbert Víctor, Gerardo Calvo e Rainier Morales (CDM, liderazgo), Ramón Bello Rodríguez (Ascendum, expertos), Rodrigo Miranda (Rieder, liderazgo) e Wellington Pereira Santos (Gotemburgo, liderança), com o mesmo dealer e programa do roster de `7b1014e`. Também Jennifer Santos (Gotemburgo, liderança, id 712628, matrícula em 24/11/2026) e Luiz Gabriel Francisco (Nors, especialistas, matrícula em 03/12/2026): ainda não estão no dump de 30/11, e quando a extração os vir a regra automática não cria uma segunda linha. `excluir` tira alguém à mão (`email` e, se precisar, `programa`). O `excluir` inicial guarda quem já tinha saído e estava bloqueado — Axel Villalba, Nicolly Pletsch, Lindsay Morales, Juan Carlos Navarro e Jimena Villalobos — porque o dump de 30/11/2026 não traz o bloqueio e a ficha de alguns ainda mostra trilha ou curso. `notas` guarda contexto e não muda a conta. Conta anterior a `inicio_turma` que a plataforma não pôs na trilha ou na turma 2026 só entra por `incluir`.
   Até 03/12/2026 era o contrário: o roster das planilhas de 16 e 18/09 mandava e a plataforma só informava progresso. Motivo daquela regra: líderes de Costa Rica e Rieder já existiam com cadastro de 2025, e a trilha não se atribui pela API. Pessoa na plataforma fora da regra de hoje segue só no consolidado interno ("extras").
2. **Expertos Lean 2026 = 5 cursos**: Valor (24185), 5S (24475), Gemba (25040), Kanban (25757), Herramientas (25792). A API não expõe a composição da trilha (403). Os alunos de 2025 também fizeram Fundamentos e Planteando Problemas; esses cursos não contam.
3. **Liderazgo Lean = só o curso Liderazgo Lean (25023)**. Líder que também percorre a trilha Expertos aparece com o % dela numa coluna à parte ("También en Expertos"), sem entrar no avanço do programa.
4. **% da trilha = média simples dos cursos**; curso sem relatório = 0; concluído = 100.
5. **Avanço médio do dealer = média sobre os inscritos** (sem cadastro conta 0). Denominador estável semana a semana.
6. **"Accedieron" = último login a partir de 18/09/2026** (início da turma). Login de 2025 não conta.
7. Situação: Sin registro (não está na plataforma) · Sin acceso (sem login desde o início e 0%) · No inició (acessou, 0%) · En curso · Concluido (100%).
8. Δ sem. = avanço de hoje menos o do dump anterior, em pontos percentuais. Na primeira semana fica "—".
9. Excluídos de tudo: domínios `leandealers.com` e `hotscool.com` (Sandro e Nei têm cadastro na plataforma).
10. Privacidade: dump e HTML só carregam nome, e-mail, unidade, cargo, datas de acesso, progresso, nome da turma e estado de acesso. A API expõe CPF, telefone, endereço e nascimento; nada disso entra.
11. **Confidencialidade entre dealers (regra fixa, 14/10/2026).** Nenhuma saída individual (dashboard, PDF ou e-mail de um dealer) mostra média da rede, ranking, total da turma ou qualquer dado de outro dealer. O dealer só vê e sabe do dele por nós; se a Volvo CE quiser comparar, a responsabilidade é dela. Só o consolidado interno (uso Lean Dealers) junta todos. O `build.py` tem uma guarda que aborta a geração se uma saída individual citar a rede ou o nome de outro dealer; não remover.

## Rotina de segunda
### A. Extrair
- **Se `api.hotscool.com` estiver liberado na rede do Claude** (Admin → Capabilities): `python3 extract.py` (lê a chave de `../00_Chaves_API/chave_api_es.txt` ou de `HOTSCOOL_KEY_ES`).
- **Se não**: abrir `https://api.hotscool.com/v1/api-docs/` no navegador interno do app, rodar `extract.js` (com a chave; a coorte é trilha, cargo e curso do programa, não uma lista de e-mails), conferir a soma de controle (linhas, soma dos %, nº de certificados) depois de transferir, gravar `history/dump_<lang>_AAAA-MM-DD.json`. Exige o Mac ligado e o app aberto.
- Nos dois casos, teste rápido antes de prosseguir: `curl -sS -o /dev/null -w "%{http_code}" https://api.hotscool.com/v1/api-docs/` tem que dar 200.

### B. Gerar
`python3 build.py` e depois `python3 pdf.py` (gera os PDFs datados em `04_PDFs_Semanais/`). O terminal imprime os números por dealer: comparar com a semana anterior antes de enviar. Movimento brusco (avanço médio caindo, inscritos mudando) é motivo para parar e investigar, não para enviar.

### C. Enviar
- Um e-mail por dealer para os `destinatarios` do `config.json`, com `copia` em cópia. Assunto: `Formación Lean Volvo CE · Avance semanal <Dealer> · <data>`.
- O corpo é o `<dealer>_email.html`. O conector do Outlook **não anexa arquivos** e só aceita HTML básico (sem CSS, sem imagem): o dashboard viaja como tabelas no corpo. O PDF completo é para quando a rodada é feita no chat com o Sandro (enviar à mão se quiser).
- Enquanto a lista de destinatários estiver vazia ou o Sandro não autorizar envio automático: **criar rascunho** no Outlook do Sandro (ele revisa e envia), nunca enviar direto.
- Não enviar nada se a extração falhou ou se o dump é o mesmo da semana anterior.

### D. Guardar e registrar
- `history/dump_es_<data>.json` e `out/<data>/` ficam nesta pasta; os PDFs datados em `../04_PDFs_Semanais/`.
- Registrar os números do `resumen.json` no doc do projeto Volvo CE no Claude (`claude/painel-vce-status-semanal.md`).

## Pendências abertas (14/10/2026)
- Destinatários por dealer (nome + e-mail) ainda não informados → `config.json` → `dealers.*.destinatarios`.
- Liberação de `api.hotscool.com` na política de rede do Claude (decide se a tarefa agendada roda sozinha).
- Turma em português (Brasil): mesma estrutura; precisa da chave da escola em português (`00_Chaves_API/chave_api_pt.txt`) e do roster das planilhas `02_Importacao_Plataforma/*/Portugues - Brasil/importacao_BRASIL_*.csv`.
- Primeiro envio: Ascendum (1%) e Rieder (1%, 2 de 10 acessaram) vão receber um retrato ruim. Recomendação: o Sandro envia a primeira semana pessoalmente com uma mensagem de contexto; a automação assume da segunda em diante.

## Ações administrativas pela API (desde 16/10/2026)
A chave de cada escola também escreve. O que dá para fazer a pedido do Sandro no chat, com o Mac ligado (navegador interno) ou por workflow no GitHub:
- **Cadastrar** aluno com unidade/departamento/cargo: `POST /v1/leads/enrollment/groups` (nome, email, id_pais=1, id_unidade, id_departamento, id_cargo, codigo_externo, senha). Cria só o cadastro na escola.
- **Matricular** em curso: `POST /v1/students/enrollment` (nome, email, id_curso, id_pais). Um curso por chamada. **Trilha não é atribuível pela API** (endpoints de trilha dão 403); a trilha tem de ser dada no painel da Hotscool. Sem a trilha, o relatório ainda conta a pessoa se o cadastro é do início da turma em diante, o cargo é o do programa e ela está matriculada num curso dele.
- **Bloquear/desbloquear**: `PUT /v1/students/block-access/school/{id}/{status}` (escola inteira) ou `PUT /v1/students/access/{id}/{curso}/{status}` (um curso). **status: 1 = ativo/desbloqueado, 2 = bloqueado** (não é 0/1). Pelo workflow `bloquear.yml` (`status=2`, `aplicar=sim`; sem `aplicar` só inspeciona). A API não devolve o estado de bloqueio no cadastro, então a confirmação é a resposta 200 do PUT.
- **Corrigir nome**: `PUT /v1/leads/{id}` com `nome`, `email` e `id_pais` (a API exige os três; DDD/telefone zerados são recusados, então não reenviar). Pelo workflow `nome.yml` (sem `aplicar` só inspeciona e lista os endpoints de alteração).
- **Tirar de um curso**: `DELETE /v1/students/withdraw/{id}/{curso}` (apaga o progresso; só com aceite explícito).
- **Excluir aluno não existe** na API. O caminho é bloquear.
Regras: uma ação por pedido, com nome e e-mail confirmados; `enviar_email_notificacao=0` (o Sandro avisa a pessoa); tudo registrado em `acoes.log`. O relatório não se atualiza no config: a próxima extração é que traz a pessoa, se a matrícula for de um programa 2026 e o domínio cair num dealer. E-mail de domínio desconhecido vai para `incluir` no mesmo passo. Consulta por código externo: `GET /v1/students/external_code/{codigo}`.
