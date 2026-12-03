# Falhas da noite — catálogo

Gerado por `scripts/catalogo_de_falhas.py --gerar-doc` a partir de `config/falhas_da_noite.json`. Não editar à mão.

Atualizado em 2026-12-03. 112 falhas; 104 com caso de teste que as reproduz; 8 sem, com o que falta dito.

Falha nova vira linha nova no JSON, com causa, prova e caso de teste.

## F01 · A abertura por cron não disparou

- **Noite:** 2026-10-03→2026-10-04
- **Sintoma:** O cron das 01:00 UTC de `noturno_diarios` e os da busca web não dispararam, e a corrente só abriu à mão às 02:40 UTC de 04/10 (já em 30/09 o cron atrasara 5h30).
- **Causa:** O cron do GitHub é de melhor esforço e descarta ou atrasa agendamentos em horário de pico (:00, :10, :30), e a abertura dependia só dele.
- **Prova:** run 37171775015 (diários, disparo manual 02:40:26 UTC); run 37171798170 (busca web, disparo manual 02:40:55 UTC); atraso de 5h30 medido em 30/09
- **Correção:** PR #544 (minuto fora do pico, reserva às 01:37, vigia às 02:07) e PR #553 (despachante e relógio da nuvem)
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_despachante_nao_depende_do_cron`

## F02 · Publicação parada por 10 pistas fora do esquema

- **Noite:** 2026-10-03→2026-10-04
- **Sintoma:** `Publicar dados` falhou às 04:51 e às 05:16 UTC de 04/10 e nenhum dado novo foi publicado naquela noite.
- **Causa:** O portão `verificar_esquema_de_pista.py` bloqueava a publicação inteira por 10 pistas malformadas, em vez de pô-las em quarentena.
- **Prova:** Publicar dados 04/10 04:51 UTC e 05:16 UTC, passo Portões
- **Correção:** PR #545 (parcial; o defeito voltou em F07) e PR #555 (quarentena pelo próprio portão)
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_pista_invalida_nao_para_a_publicacao`

## F03 · 29 publicações reprovadas por derivado obsoleto

- **Noite:** 2026-10-03→2026-10-06
- **Sintoma:** 29 das 33 falhas do publicador entre 03 e 06/10 foram o portão de derivado obsoleto, com o dado certo; o site chegou a ficar com dado de 05/10 em 06/10.
- **Causa:** Gerador não idempotente (CODEMAP) regenerava diferente no publicador, e um portão de código barrava a publicação de dado.
- **Prova:** Publicar dados 37467174563 (06/10, portões); contagem de 03–06/10 no handover de publicação definitiva
- **Correção:** PR #567 (fase 0, causa A) e PR #570 (idempotência vira portão de PR; perfil `publicacao`)
- **Caso de teste:** `scripts/verificar_idempotencia_dos_derivados.py`

## F04 · 3 publicações reprovadas pela corrida do medidor

- **Noite:** 2026-10-03→2026-10-06
- **Sintoma:** Três publicações reprovaram por "texto ausente" no medidor de layout, com o dado certo.
- **Causa:** `_layout_dump.js` media com `networkidle` mais 1,5 s, antes de o `fetch` de `financiamento.js` escrever a frase exigida pelo contrato.
- **Prova:** contagem de 03–06/10 no handover de publicação definitiva
- **Correção:** PR #570 (espera pela condição do contrato, até 20 s, e duas renderizações); em 08/10 a página deixou de buscar `compromissos_federais.json` quatro vezes
- **Caso de teste:** `scripts/testar_corrida_do_medidor.js`

## F05 · Despachante mudo: dois workflows rejeitados pelo GitHub

- **Noite:** 2026-10-04
- **Sintoma:** `busca_web_cadencia.yml` e `auditoria_seguranca.yml` apareciam com o caminho no lugar do nome, e cada push na `main` gerava um run `failure` com zero jobs; a busca web não rodaria na noite.
- **Causa:** O tique oportunista do #552 foi inserido no meio do `actions/setup-python`, deixando um passo com `run` e `with` ao mesmo tempo, o que só o GitHub rejeita (actionlint e o validador local passavam).
- **Prova:** run 37220698605; commit 5bd3119a (PR #552)
- **Correção:** PR #553 (`with` devolvido ao setup-python; trava em `validar_workflows.py`; `verificar_workflow_aceito.py`; despachante trata rejeição como gravidade alta)
- **Caso de teste:** `scripts/verificar_workflow_aceito.py`

## F06 · Pacote do blog com credencial errada

- **Noite:** 2026-10-04
- **Sintoma:** O workflow `Pacote do blog` falhou às 19:08 BRT de 04/10 (e de novo às 22:08 UTC) com `Repository not found` ao gravar no repositório privado.
- **Causa:** O passo usava `ROBO_DEPLOY_KEY` por SSH, que não alcança o repositório privado, enquanto os outros gravadores usam `ROBO_TOKEN` por HTTPS.
- **Prova:** Pacote do blog 04/10 19:08 BRT; Pacote do blog 04/10 22:08:28 UTC
- **Correção:** PR #554 (o clone avisa e segue), PR #555 (credencial dos outros gravadores) e PR #557 (passo removido: o pacote fica no artefato, por decisão da editoria)
- **Caso de teste:** nenhum — falta: Nenhum teste reprova workflow que grave no repositório privado com credencial diferente da dos demais gravadores; hoje o risco não volta só porque o passo saiu (#557).

## F07 · Oito publicações reprovadas pelo esquema de pista

- **Noite:** 2026-10-04→2026-10-05
- **Sintoma:** A publicação reprovou oito vezes entre 21:23 e 03:57 BRT e o site ficou com dado de 04/10.
- **Causa:** Coletores não migrados ao esquema de 03/10 (sobretudo `rede_social_oficial`) gravavam a fila direto, sem `url_final`, `tipo`, `alvo` e `nivel`, e o portão de esquema bloqueava a publicação inteira.
- **Prova:** 8 runs de Publicar dados 21:23→03:57 BRT; primeira publicação depois da correção: run 37289714404 (05/10 09:42 UTC)
- **Correção:** PR #555 (`scripts/pistas.py` como porta única, oito coletores migrados, quarentena no portão)
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_pista_invalida_nao_para_a_publicacao`

## F08 · Diários cancelados e contados como noite aberta

- **Noite:** 2026-10-04→2026-10-05
- **Sintoma:** O job `diarios / coletar` foi cancelado às 01:14:09 UTC, dois minutos depois de começar, e as tentativas das 03:56 e 04:38 BRT saíram sem trabalhar.
- **Causa:** A guarda "esta noite já abriu?" contava qualquer run criado na janela, inclusive cancelado, então reserva e despachante não refizeram a coleta.
- **Prova:** run 37250382122
- **Correção:** PR #556 (marcador `.feito`; `painel_da_noite.trabalhou`; `janela_da_noite.ja_abriu` exige trabalho)
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_elo_cancelado_e_recuperado`

## F09 · Triagem pendente cancelada pelo grupo `noturno`

- **Noite:** 2026-10-04→2026-10-05
- **Sintoma:** A triagem criada às 01:14:08 UTC foi cancelada sem rodar quando a descoberta chegou às 01:14:12.
- **Causa:** Todos os elos dividiam o grupo de concorrência `noturno`, e o GitHub guarda um só pendente por grupo: o pendente novo cancela o anterior mesmo com `cancel-in-progress: false`.
- **Prova:** relatório do PR #556 (triagem 01:14:08 × descoberta 01:14:12)
- **Correção:** PR #627: grupo `noturno-<elo>`, fila por ordem de chegada (`scripts/vez_na_noite.py`) e reserva dos elos no despachante
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_pendente_cancelado_pela_fila_e_refeito`

## F10 · Conflito de rebase perdeu 114 min de busca web

- **Noite:** 2026-10-04→2026-10-05
- **Sintoma:** A busca web trabalhou 114 minutos e falhou no passo "Commit com rebase" depois de quatro tentativas, descartando a rodada.
- **Causa:** Vários elos gravavam em paralelo `pistas_imprensa.json`, `pistas_revisao.json` e o manifesto, e `_coletor.yml` resolvia com `git rebase -X theirs`, que apaga o lado perdedor em vez de unir.
- **Prova:** mensagem `could not apply 446b1b8… Busca web automática` (4 tentativas)
- **Correção:** PR #556 (classe `FILAS_DE_PISTA` em `unir_conflito_de_rodada.py`; `config/escritores.json`; trabalho recusado sai como artefato)
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_dois_elos_em_paralelo`

## F11 · Painel da noite só mostrava sucesso

- **Noite:** 2026-10-04→2026-10-08
- **Sintoma:** O painel tinha 138 linhas desde 04/10, todas `success`, e os seis elos perdidos de 07→08 não tinham linha.
- **Causa:** A linha do painel só era escrita quando o elo terminava o próprio commit; run cancelado ou com push perdido não deixava rastro.
- **Prova:** medição do lote 0 (#583)
- **Correção:** PR #583 (30 linhas recuperadas da API: descoberta failure ×3, publicar cancelled ×3, elos fora da janela)
- **Caso de teste:** nenhum — falta: Nenhum caso reprova painel sem linha para run cancelado ou com push perdido; os autotestes de `painel_da_noite.py` cobrem só a decisão `trabalhou`.

## F12 · Busca web seguiu morrendo no commit

- **Noite:** 2026-10-05→2026-10-08
- **Sintoma:** 11 de 20 runs da busca web desde 05/10 morreram no passo "Commit com rebase", com 2 a 3 horas de busca cada.
- **Causa:** A busca web tem workflow próprio, fora do `_coletor.yml`, e não recebeu a união pela base comum nem o artefato de trabalho perdido do #556.
- **Prova:** medição do lote 0 (#583): 11 de 20 runs desde 05/10
- **Correção:** PR #583 (guarda, união, artefato e deploy próprio removido na busca web)
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_dois_elos_em_paralelo`

## F13 · Fila de pistas passou de 100 MB

- **Noite:** 2026-10-06
- **Sintoma:** `data/pistas_imprensa.json` foi de 104,79 MB para 187,53 MB em 23 minutos, e todo elo que gravava o arquivo falhou no push (limite GH001 de 100 MB).
- **Causa:** O laço de tentativas do commit fundia de novo o que já estava fundido, multiplicando as pistas.
- **Prova:** triagem 37462427876 (ramo ensaio); sinais 37465646681 (ramo ensaio); publicar 37463752432
- **Correção:** Handover parte 3 (causa C), consolidador de escritor único e trava de tamanho (PR #583)
- **Caso de teste:** `scripts/verificar_tamanho_dos_dados.py --autoteste: o arquivo de 187 MB seria barrado`

## F14 · Domínio reposto sobre árvore reprovada

- **Noite:** 2026-10-06
- **Sintoma:** O publicador repôs o domínio depois de o portão de dado reprovar, com "Portões=failure | Repor=success".
- **Causa:** O passo "Repor o site" tinha `if: always()` e rodava mesmo com portão vermelho ou push cancelado.
- **Prova:** 4 runs de 06/10; run 37732159332 (08/10)
- **Correção:** PR #583 (achado A2-04: deploy só depois do push e com portão verde)
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_portao_vermelho_nao_repoe_o_dominio`

## F15 · Corrente da `main` disparada pelo ramo de ensaio

- **Noite:** 2026-10-06→2026-10-07
- **Sintoma:** A publicação da fase 0 e os elos do `ensaio` puxaram a corrente antiga na `main` de dia (juiz e evidências falharam no commit em 06/10; quatro descobertas em 07/10, uma cancelando a triagem pendente).
- **Causa:** `workflow_run` dispara para run do workflow nomeado em qualquer ramo, e os elos não filtravam `branches: [main]`.
- **Prova:** juiz 37518704648; evidências 37517687385; artefatos coleta-perdida-juiz-37518704648 e coleta-perdida-evidencias-37517687385
- **Correção:** PR #569 (guarda da janela) e PR #583 (achado A2-05: `branches: [main]` nos `workflow_run`)
- **Caso de teste:** nenhum — falta: Nenhum portão ou ensaio reprova `workflow_run` sem `branches: [main]` num elo que grava na `main`.

## F16 · Guarda da janela nunca barrou: 96 commits de dia

- **Noite:** 2026-10-06→2026-10-08
- **Sintoma:** 96 commits de coletor entraram na `main` fora de 01:00–09:00 UTC entre 05 e 08/10, todos com o passo da guarda verde.
- **Causa:** `if ! guarda | tee` rodava em `bash -e` sem `pipefail` e lia o status do `tee`, sempre 0.
- **Prova:** run 37637363692 (juiz 07/10 14:31 UTC, guarda success e Coletar executado); prova do conserto: run 37781162237 (08/10 13:02 UTC, Coletar skipped)
- **Correção:** PR #583 (`shell: bash` e `|| rc=$?` nos passos que decidem; portão de encanamento)
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_guarda_com_o_shell_do_actions`

## F17 · Quatro elos perderam o commit no rebase

- **Noite:** 2026-10-06→2026-10-07
- **Sintoma:** Sinais físicos (duas vezes) e descoberta (duas vezes) perderam o commit no passo de rebase-e-push.
- **Causa:** Não registrada nas notas para esta noite; a noite seguinte mostrou o resolvedor recusando o carimbo de `saude_pipeline.json` (F19).
- **Prova:** conferência da central de 07/10 08:50 UTC
- **Correção:** PR #583 (item 0.2, se a causa for a mesma de F19)
- **Caso de teste:** nenhum — falta: Falta o diagnóstico desta noite, com o arquivo que conflitou, antes de se poder apontar um caso.

## F18 · Fila de recusas dobrou e barrou a publicação

- **Noite:** 2026-10-07
- **Sintoma:** `data/pistas_rejeitadas.json` foi de 4,8 MB para 9,0 MB numa execução, e a trava de tamanho reprovou a publicação na prévia.
- **Causa:** `pistas.rejeitar` empilhava registro idêntico a cada reencontro, e o deduplicador pulava o arquivo de recusas porque a lista se chama `rejeitadas`.
- **Prova:** commit 44332410
- **Correção:** commit 44332410 (campo `vezes`; deduplicador atende os dois formatos)
- **Caso de teste:** `scripts/deduplicar_fila_de_pistas.py --autoteste: recusa repetida sai, recusa de outro motivo fica`

## F19 · Carimbo que recusava a noite

- **Noite:** 2026-10-07→2026-10-08
- **Sintoma:** Seis elos perderam o commit (diários com 2h23 de coleta, descoberta, juiz e dois sinais) e foram para artefato `coleta-perdida-*`.
- **Causa:** Todo elo commita `data/saude_pipeline.json` com a sua hora, e o resolvedor recusava divergência em qualquer escalar; o laço tentava cinco vezes e desistia.
- **Prova:** 37711273308; 37711285165; 37723194156; 37727858615; 37742559024; 37746774655
- **Correção:** PR #583 (item 0.2: o carimbo maior vence em `unir_log`) e PR #584 (reaplicação da noite)
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_carimbo_nao_recusa_a_noite`

## F20 · Vigia viu `queued` como noite não aberta

- **Noite:** 2026-10-08→2026-10-09
- **Sintoma:** Às 01:11 o vigia contou zero execuções na janela e disparou a corrente de novo, com os diários ainda à espera de runner.
- **Causa:** O filtro do vigia, da guarda de abertura e de `painel_da_noite.trabalhou` só aceitava `in_progress`, `success` e `failure`.
- **Prova:** run 37868393670 (diários); run 37868726158 (triagem)
- **Correção:** PR #607 (`queued`, `requested`, `waiting` e `pending` contam como noite aberta; vigia só age após 25 min)
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_fila_de_runner_nao_e_falha`

## F21 · Diários e triagem cancelados na fila

- **Noite:** 2026-10-08→2026-10-09
- **Sintoma:** `diarios / coletar` foi cancelado às 01:13:32 e a triagem por `workflow_run` às 01:16:09, os dois sem passo executado e sem `.feito`.
- **Causa:** O terceiro disparo (F20) entrou como pendente novo no grupo `noturno` compartilhado, e o GitHub cancelou o pendente anterior.
- **Prova:** run 37868393670; run 37868726158
- **Correção:** PR #627: grupo `noturno-<elo>`, fila por ordem de chegada (`scripts/vez_na_noite.py`) e reserva dos elos no despachante
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_pendente_cancelado_pela_fila_e_refeito`

## F22 · Despachante mudo: cron pulado, reserva não refez

- **Noite:** 2026-10-08→2026-10-09
- **Sintoma:** Não houve run do despachante entre 00:29 e 06:43 nem do vigia depois de 01:10; os diários só foram redisparados à mão, às 02:32.
- **Causa:** Três dos quatro observadores do despachante dependiam do cron do GitHub, que pulou 01:07, 01:27, 01:47, 02:07 e 02:27, e o `relogio.yml` declarado não existia.
- **Prova:** redisparo de 02:32 com triggering_actor do dono do repositório; Relógio da nuvem rodou 01:08 e 02:08 sem redisparar
- **Correção:** PR #612 (`relogio.yml`: push no ramo `relogio` chama o despachante)
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_despachante_nao_depende_do_cron`

## F23 · Perda de push no passo 1a

- **Noite:** 2026-10-08→2026-10-09
- **Sintoma:** Os diários coletaram de 02:33 a 04:24 e o passo "Commit com rebase-e-push (item 1a)" falhou em 11 s; o juiz das 04:27 também; os artefatos ficaram sem reaplicação até o dia seguinte.
- **Causa:** A `main` andou durante a coleta (merges e publicações) e a união pela base comum não cobriu o conflito; `reaplicar_noite.py` existia e nada o chamava.
- **Prova:** run 37875038703 (coleta-perdida-diarios-37875038703, 18,7 MB); run 37883961718 (coleta-perdida-juiz-37883961718, 18,7 MB)
- **Correção:** PR #612 (todo elo reaplica no começo; artefatos de 08→09 reaplicados)
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_coleta_perdida_volta_para_dentro`

## F24 · `.feito` perdido junto com o push

- **Noite:** 2026-10-08→2026-10-09
- **Sintoma:** Diários e juiz trabalharam, mas a `main` ficou sem `diarios.feito` e sem o `juiz.feito` novo.
- **Causa:** O marcador era gravado na árvore e chegava à `main` no mesmo commit do dado, então morreu com o push perdido.
- **Prova:** run 37875038703; run 37883961718; data/noite/2026-10-09 só com juiz.feito e sinais-fisicos.feito às 06:05
- **Correção:** PR #612 (artefato `feito-<elo>-<noite>` antes do commit; dono `scripts/marcador_de_elo.py`)
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_marcador_sobrevive_ao_push`

## F25 · `main` vermelha no portão de layout durante a noite

- **Noite:** 2026-10-09
- **Sintoma:** "Portões" no push da `main` reprovou em todo push de 02:57 a 06:06 UTC, no portão de layout.
- **Causa:** O cartão de atos federais do Financiamento dizia "sem coleta" sobre uma série em disco cuja origem não data os atos, ausência de outra classe.
- **Prova:** 83db187 (#598); e4a718e (#599); f5f7850 (#600); 28e88c5 (#602); 9a72f76
- **Correção:** PR #604 (classe `sem_data_na_origem`)
- **Caso de teste:** `scripts/verificar_regras_de_dado.py --autoteste: classe de ausencia declarada passa, e sem exigir periodo`

## F26 · Diários cancelados na fila e contados pelo despachante

- **Noite:** 2026-10-09→2026-10-10
- **Sintoma:** `diarios / coletar` ficou na fila de 01:10:45 a 01:14:44 e foi cancelado sem passo; o despachante das 02:26 não redisparou, e os diários só rodaram às 07:42, com commit às 09:11.
- **Causa:** Pendente substituído no grupo de concorrência `noturno`, e o despachante contava run cancelado como execução da janela.
- **Prova:** run 38012085139; descoberta 38012418805 skipped
- **Correção:** PR #627: grupo `noturno-<elo>`, fila por ordem de chegada (`scripts/vez_na_noite.py`) e reserva dos elos no despachante
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_pendente_cancelado_pela_fila_e_refeito`

## F27 · Triagem duplicada por `workflow_run`

- **Noite:** 2026-10-09→2026-10-10
- **Sintoma:** Além da triagem por disparo manual, que rodou de 01:10 a 01:35, uma segunda triagem por `workflow_run` entrou na fila e foi cancelada sem passo.
- **Causa:** A triagem tem dois gatilhos na mesma noite (disparo do despachante e término dos sinais físicos) e nada impede a segunda; o cancelamento veio da fila do grupo.
- **Prova:** run 38012414909 (workflow_run, cancelada); run 38012115315 (dispatch, success); noite 10→11: runs 38100940441 (despachante, 01:10) e 38101135888 (workflow_run, 01:13), ambos em `triagem / vez`
- **Correção:** PR #627 (grupo por elo: a duplicata da triagem não cancela outro elo; a vez serializa); 11/10: `nao_antes_do_cron` no temporizador da triagem — o despachante não a dispara antes das 08:30, e na abertura só a corrente a chama
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_triagem_uma_vez_na_abertura`

## F28 · Portões vermelhos no push da abertura: coleta de alertas vencida

- **Noite:** 2026-10-09→2026-10-10
- **Sintoma:** Portões no push da `main` reprovam na abertura (01:12 e 01:14 em 10/10 e em 14/10) e voltam a verde minutos depois, sem mudança de código.
- **Causa:** A coleta de alertas roda uma vez por noite e passa das 24 horas antes do elo de sinais; a página entra no modo "Sem atualização desde" e três verificações de `verificar_runtime_mapas.js` (cruzamento, busca, contagem de mapas) e a coerência da Imprensa (que lia a data da parada como número e não tinha a tolerância do relógio para "sem dado") não conheciam esse modo; o cartão de tipos de alerta não declarava a parada (id morto).
- **Prova:** run 38012291473; run 38012410116; run 38494501765 (5c6d1448, reproduzido local); run 38494711100 (8a87e861, reproduzido local)
- **Correção:** Verificadores julgam o modo vencido com a regra que já existia (`contadorDeAlerta`, `mapasCobrados`, `SEM_ATUALIZACAO`); a coerência não lê data como número e aplica o retrato datado também a "sem dado"; o cartão de tipos declara a parada pelo seu subtítulo. O portão de robustez passa a envelhecer os alertas (perturbação 7) e reprova a regressão.
- **Caso de teste:** `scripts/verificar_imprensa_coerencia.py --autoteste: F28: coleta vencida nas duas páginas`

## F29 · Descoberta e evidências sem `.feito`

- **Noite:** 2026-10-09→2026-10-10
- **Sintoma:** Descoberta (07:43 e 09:12) e evidências (09:14 e 09:16) rodaram e não gravaram marcador em `data/noite/2026-10-10/`.
- **Causa:** Os dois esperaram no grupo atrás dos diários (que só rodaram às 07:42) e chegaram à coleta depois das 09:00 UTC, quando a guarda da janela adia a coleta na `main`.
- **Prova:** balanço da central de 10/10 09:30 UTC
- **Correção:** PR #627 (reserva dos elos refaz dentro da janela o elo sem `.feito`)
- **Caso de teste:** `scripts/despachar_temporizadores.py --autoteste: elo da corrente pulado só é refeito depois de o anterior ter trabalhado`

## F30 · Portões vermelhos após o commit dos diários

- **Noite:** 2026-10-10
- **Sintoma:** "Portões" no push da `main` reprovou desde 09:12 no passo de dado e coleta, depois do commit dos diários.
- **Causa:** Em `coletar_s2id.py` o canal do DOU decidia por chaves montadas antes de o MIDR gravar na mesma rodada e reacrescentou 44 reconhecimentos federais (mesma portaria, `http` × `https`).
- **Prova:** `verificar_consistencia.py` vermelho desde 09:12; `atos_resposta.json` 1122 → 1078; push 20272a72 verde às 10:59
- **Correção:** PR #626 (`incorporar_ato_dou` em `coletar_s2id.py`)
- **Caso de teste:** `coletar_s2id.py --autoteste: o DOU não reacrescenta o que o MIDR acabou de acrescentar`

## F31 · Artefato do marcador nunca existiu

- **Noite:** 2026-10-10
- **Sintoma:** O artefato `feito-<elo>-<noite>` saía como `feito-<elo>-` com caminho `data/noite//<elo>.feito`, ou seja, não subia; a segunda prova do marcador nunca funcionou.
- **Causa:** O passo de upload lia `env.NOITE`, e o passo que grava o marcador não exportava `NOITE` para `$GITHUB_ENV`.
- **Prova:** comentário de 10/10 em `.github/workflows/_coletor.yml`
- **Correção:** PR #627 (`echo "NOITE=$NOITE" >> "$GITHUB_ENV"`)
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_env_usada_e_exportada`

## F32 · Elo fora da `main` empurrava para a `main`

- **Noite:** 2026-10-10
- **Sintoma:** Um elo disparado no ramo `ensaio` (ou em qualquer ramo) partia da `main` e empurrava `HEAD:main`; como a guarda da janela não barra fora da `main`, o commit chegaria à `main` de dia.
- **Causa:** `_coletor.yml` fazia `git fetch ... main` + `git push ... HEAD:main` sem olhar o ramo do disparo.
- **Prova:** `.github/workflows/_coletor.yml`, passo "Commit com rebase-e-push" (achado ao desenhar o ensaio real, 10/10); F15 (corrente da `main` disparada pelo ramo de ensaio, 06→07/10)
- **Correção:** PR #632 (o passo de commit não empurra para a `main` fora dela) e PR do ensaio real (cada ramo `ensaio-real/` empurra para si mesmo)
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_fora_da_main_nao_empurra`

## F33 · O ensaio real não criou o próprio ramo

- **Noite:** 2026-10-10
- **Sintoma:** O primeiro ensaio real (run 38066288496, 16:06 UTC) falhou no primeiro passo: o push do ramo `ensaio/2026-10-10-38066288496` foi recusado com `directory file conflict`.
- **Causa:** Já existe o ramo `ensaio` (campanha de dia); o git não aceita `ensaio/...` ao lado de `ensaio`.
- **Prova:** run 38066288496; Issue robo-registro#49
- **Correção:** Prefixo `ensaio-real/` em todo o mecanismo (`_coletor.yml`, `ensaio_real_da_noite.yml`, `elo_de_ensaio.py`, `ensaio_real.py`)
- **Caso de teste:** `scripts/ensaio_real.py --autoteste: o prefixo do ramo do ensaio não colide com ramo existente`

## F34 · O ensaio real via marcadores da noite de verdade

- **Noite:** 2026-10-10
- **Sintoma:** No 2º ensaio real (run 38068199849, 16:34 UTC) o ramo nasceu da `main` com `juiz.feito`, `sinais-fisicos.feito`, `triagem.feito` e `diarios.feito` da noite de 09→10; o ensaio os contaria como feitos sem rodar o juiz e os sinais.
- **Causa:** O ramo do ensaio é criado a partir da `main`, e a noite do ensaio (de dia) tem a mesma data da noite que acabou.
- **Prova:** run 38068199849; ramo ensaio-real/2026-10-10-38068199849, pasta data/noite/2026-10-10/
- **Correção:** O ramo começa sem `data/noite/<noite>/`, e o veredito só aceita marcador cujo `run <id>` é de um run do ensaio
- **Caso de teste:** `scripts/ensaio_real.py --autoteste: marcador escrito por run que não é do ensaio não conta (F34)`

## F35 · Sinais físicos e semanais sem começar (permissão do job `vez`)

- **Noite:** 2026-10-10
- **Sintoma:** `noturno_sinais.yml` terminou em `startup_failure` com zero jobs a partir de 14:06 de 10/10 (cron) e no ensaio real (run 38073694723); os semanais de sinais e de ESPIN/links teriam o mesmo destino.
- **Causa:** O job `vez` do `_coletor.yml` (#627) pede `actions: read`, e três chamadores concediam só `contents: read`; workflow reutilizável não pode pedir mais do que o chamador concede.
- **Prova:** run 38058307837 (sinais, 14:06, startup_failure); run 38073694723 (sinais no ensaio real)
- **Correção:** `actions: read` em `noturno_sinais.yml`, `semanal_espin_e_links.yml` e `semanal_sinais_e_links.yml`
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_chamador_do_coletor_concede_o_que_ele_pede`

## F36 · Checagem pré-noite atrasada julga a noite seguinte

- **Noite:** 2026-10-11
- **Sintoma:** Cron 22:53/23:43 chegou às 01:20 e 02:10 (≈2h27 de atraso) e a checagem saiu vermelha julgando a noite de 12/10, com o ensaio real verde das 21:44 de 10/10 tido como "não é de hoje".
- **Causa:** `noite_seguinte` só tratava hora < 1 como a noite corrente, e o ensaio "do dia" era comparado com a data do relógio, não com a véspera da noite.
- **Prova:** runs 38101488701, 38104258410 (vermelhos); run 38092479085 (22:43, dispatch, verde)
- **Correção:** Dentro da janela (01:00–09:00) a checagem está atrasada: sai verde sem veredito, com o motivo; a noite é a corrente até 09:00; o ensaio vale se é da véspera da noite.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_checagem_pre_noite_nao_e_cega`

## F37 · Checagem pré-noite cega: fila "vazia" com seis elos rodando

- **Noite:** 2026-10-11
- **Sintoma:** Às 02:11 a pergunta 3 afirmou "fila de runs vazia — nenhum run aberto" com diários, duas triagens, busca web e dois semanais em curso.
- **Causa:** `gh run list --json workflowName,status,path` — `path` não é campo do `gh run list`; `_gh_json` devolvia None calado e quem chamava fazia `or []`.
- **Prova:** run 38104258410 vs. runs 38100911938, 38100940441, 38101135888 `in_progress`
- **Correção:** Runs abertos pela API REST (`/actions/runs?status=…`, que traz `path`); erro do `gh` anotado e virando a pergunta vermelha "as consultas ao GitHub responderam".
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_checagem_pre_noite_nao_e_cega`

## F38 · Fila semanal longa estoura o teto e não commita nada

- **Noite:** 2026-10-11
- **Sintoma:** `Semanal — sinais climáticos e links` cancelado no teto de 150 min em 04/10 e três vezes em 11/10 (01:10, 03:42, 06:42), sem commit; `transferencias_uniao.json` parado em 01/10 e Portões no push da `main` vermelhos desde 11/10 (frescor do Financiamento, 10 dias > 9).
- **Causa:** O teto do job mata também os passos de commit; a fila somava cobertura do QD 56 min + clima municipal 41 min + domínios > 47 min, e o que os comandos curtos já tinham gravado morria junto.
- **Prova:** runs 37205422226, 38100963895, 38109274967, 38118915381 (cancelled); run 38131168911 (Portões push, FRESCOR DO FINANCIAMENTO)
- **Correção:** Prazo da coleta no `_coletor.yml` (teto − margem, contado do início do job): `saude_pipeline.py --prazo` pula o comando que não caberia e interrompe o que passa, restaurando JSON ilegível; longos no fim da fila semanal; transferências no elo diário dos sinais; válvula `coleta-dia/*` para recuperar de dia por PR.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_fila_longa_ainda_commita`

## F39 · Comentário da fila virava comando; sonda do InfoGripe quebrada

- **Noite:** 2026-10-11
- **Sintoma:** Cada linha `# …` de `comandos` rodava como `saude_pipeline.py --rodar '#' …` (FileNotFoundError no log, dezenas por run); `scripts/sondar_boletim_infogripe.py` saía com NameError antes de sondar.
- **Causa:** O laço só pulava linha vazia; a sonda usava `pathlib` sem importar.
- **Prova:** run 38118915381, job 114409430097
- **Correção:** O laço pula comentário; `import pathlib` na sonda.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_fila_longa_ainda_commita`

## F40 · Monólito semanal verde sem coletar nada; saúde parada desde 26/09

- **Noite:** 2026-10-11
- **Sintoma:** `Atualização semanal de dados` (run 38100952269, 11/10 01:10, dentro da janela) terminou `success` com todos os passos de coleta `skipped`; `saude_sinais.json` com `gerado_em` 26/09, InfoDengue e calor de 25/09.
- **Causa:** Em 08/10 (A2-18) o passo `janela` foi posto no job `repor_dominio_manual`, antes do checkout; o job `atualizar` lê `steps.janela` em todo passo e não tinha esse passo — expressão de passo inexistente resolve vazio. A camada de saúde só rodava dentro de `atualizar.py`.
- **Prova:** run 38100952269 (jobs: 37 passos skipped); data/saude_sinais.json gerado_em 26/09/2026
- **Correção:** Passo `janela` no job `atualizar`, depois do checkout; camada de saúde em elo diário próprio (`noturno_saude.yml`); `validar_workflows.py` reprova `steps.<id>` sem passo no mesmo job; portão de frescor da Saúde (9 dias).
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_passo_condicionado_existe_no_job`

## F41 · Leitura de PDF sobrescreve o texto integral do diário

- **Noite:** 2026-10-11
- **Sintoma:** `verificar_evidencias.py` reprova seis itens: `texto_integral` não bate com `texto_integral_hash` (escondido na `main` porque o frescor do Financiamento reprovava antes).
- **Causa:** `preservar_evidencias.py --ler` escolhia itens com URL de PDF sem `texto_arquivo`, inclusive os do Querido Diário que já tinham `texto_integral` em `evidencias/<h>.txt`, e gravava o texto do PDF sob o mesmo nome.
- **Prova:** commit f8a6ff77 (evidencias automático 11/10 06:36); evidencias/5ade71a70e49….txt e mais cinco
- **Correção:** A fila de leitura exclui item com `texto_integral` (`precisa_leitura`); os seis `.txt` voltam ao conteúdo selado e os campos da leitura saem do índice.
- **Caso de teste:** `preservar_evidencias.py --autoteste: (F41)`

## F42 · Reposição do domínio falha e o passo sai verde

- **Noite:** 2026-10-11
- **Sintoma:** Domínio parado no estado de ~10:00 UTC de 11/10; todo `Publicar dados` verde até 18:00.
- **Causa:** O passo "Repor o site no domínio" procurava "Deploy is live" e, sem ele, só emitia `::warning::` — o Netlify respondia "Unauthorized: could not retrieve site" a cada deploy.
- **Prova:** run 38160933469 (17:48 UTC): passo de reposição success com "Error: Unauthorized: could not retrieve site"
- **Correção:** O passo termina com `::error::` e `exit 1` (publicar_dados.yml e atualizar.yml, depois de empurrar o dado e registrar o relatório); `validar_workflows.py` reprova deploy que só avisa, salvo exceção declarada `f42-aviso-ok:`.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_deploy_falho_e_vermelho`

## F43 · Checagem pré-noite com dois falsos alarmes

- **Noite:** 2026-10-11
- **Sintoma:** Dispatch 38171285483: ✗ "despachante vivo (74 min)"; dispatch 38169379684: ✗ "fila vazia".
- **Causa:** O despacho roda também dentro de `relogio.yml` (`--origem relogio-claude`), que a pergunta não contava; e a fila contava runs de ramos `ensaio-real/*` e `coleta-dia/*`, que não disputam a noite.
- **Prova:** run 38171285483 (20:13 UTC, 11/10); run 38169379684 (19:52 UTC, 11/10)
- **Correção:** Despachante vivo = o mais recente entre `despachante.yml` e `relogio.yml`; runs de `ensaio-real/*` e `coleta-dia/*` fora da fila.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_checagem_pre_noite_nao_e_cega`

## F44 · Painel da noite cheio poda a cabeça e o resolvedor recusa

- **Noite:** 2026-10-12
- **Sintoma:** Saúde (01:44), diários (02:52) e triagem (03:18) perderam o commit; trabalho em artefatos `coleta-perdida-*`.
- **Causa:** `painel_da_noite.py` cortava `noites[-400:]` em `registrar` e `recuperar_da_api`; com 400 linhas cada escrita podava a cabeça, os lados deixavam de começar com a base e `unir_conflito_de_rodada.py` recusava ("o lado nosso não começa com a base item a item").
- **Prova:** run 38190909909 (saúde), job 114623279805, 01:44:06 UTC; commit a30b4a32 (painel 394 → 400, cabeça de 04/10 podada)
- **Correção:** Sem corte no produtor; o painel une em multiconjunto de linhas inteiras (base + o que cada lado tem a mais) no resolvedor, na reaplicação e na consolidação; as 16 linhas podadas voltam do histórico.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_painel_cheio_nao_perde_o_commit`

## F45 · Reaplicação ignora arquivo de dono único e marca o artefato como reaplicado

- **Noite:** 2026-10-12
- **Sintoma:** Semanal de sinais (run 38206236236) perdeu o commit pelo F44; a reaplicação das 07:36 (2795810d) trouxe pistas e logs, e cadastro federal, enquadramento, clima municipal e cobertura do QD ficaram para trás, com `sinais-e-links.reaplicado` gravado.
- **Causa:** `reaplicar_noite.porta_de` só conhecia fila, jsonl, log, contador, evidências e marcador; o resto do artefato caía em "não reaplica" sem aviso.
- **Prova:** commit 2795810d (12/10 07:36): sinais-e-links.reaplicado sem data/enquadramento_federal.json; data/saude_pipeline.json: coletar_prioritarios_mma.py ok às 05:08
- **Correção:** O elo grava base e arquivos alterados no artefato (`data/.coleta_perdida.json`); a reaplicação copia o arquivo de dono único quando a árvore está como na base, e recusa nomeado quando outro escritor mexeu.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_coleta_perdida_de_dono_unico_volta`

## F46 · Segunda noite sem o painel de calor rebaixa a lacuna para "aguardando primeira coleta"

- **Noite:** 2026-10-13
- **Sintoma:** Portões no push da `main` vermelhos desde 01:31 (frescor da saúde: `painel_calor_ms` em `aguardando_primeira_coleta`).
- **Causa:** `vencer_calor` (item 1.6) tira `calor_excesso` e guarda em `calor_excesso_anterior`; na noite seguinte o `except` testava só `calor_excesso` e gravava `aguardando_primeira_coleta`, sem olhar `ultima_coleta_ok`.
- **Prova:** run 38332550145, job estrutura, 01:31 UTC; commit dab6ad2f: lacuna → aguardando_primeira_coleta com ultima_coleta_ok 25/09/2026
- **Correção:** `falha_calor`: só fonte que nunca coletou fica "aguardando"; a que já coletou segue `vencer_calor` (lacuna com a última coleta boa), sem sobrescrever o retrato guardado. Estado da `main` reposto no mesmo PR.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_segunda_falha_do_calor_mantem_a_lacuna`

## F47 · Ensaio real atravessa a virada da noite e espera o marcador na noite errada

- **Noite:** 2026-10-13
- **Sintoma:** Ensaio real 38328343011 (cron das 18:13 chegou às 00:39) esperou desde 01:02 até o teto de 110 min: veredito vermelho e Issue falsos.
- **Causa:** Cada elo do ramo calculava a noite pelo relógio (`janela_da_noite.py --noite`); o ramo nasceu com 2026-10-12 e o juiz, às 01:01, gravou em `data/noite/2026-10-13/`. Nada impedia o cron atrasado de começar em cima da noite.
- **Prova:** run 38328343011, ramo ensaio-real/2026-10-13-38328343011; juiz.feito em data/noite/2026-10-13/ no ramo; condutor esperando 2026-10-12
- **Correção:** O workflow grava `.noite_do_ensaio` no primeiro commit do ramo; `noite_corrente` a usa só em `ensaio-real/*` (CLI `--noite` e `marcador_de_elo`). Cron a menos de 120 min da janela ou dentro dela: "pulado, fora de hora".
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_ensaio_real_fixa_a_noite`

## F48 · Busca web, monólito à parte, morre no teto sem commitar desde 08/10

- **Noite:** 2026-10-13
- **Sintoma:** Canal `busca_web` com zero execuções gravadas de 09 a 13/10; runs da noite cancelados no teto de 150 min (11/10 01:10; 12/10 01:10, 04:06, 07:17; 13/10 01:00, 03:53) com sincronizar e commit `skipped`.
- **Causa:** `busca_web_cadencia.yml` tinha caminho de coleta próprio (guarda, rodadas, sincronização, commit, artefato copiados à mão) e não recebeu o prazo da coleta do F38, posto só no `_coletor.yml`.
- **Prova:** run 38330051297: passo das rodadas cancelled 01:02→03:30; run 38343789380: passo das rodadas cancelled 03:54→06:23
- **Correção:** A busca web vira chamador do `_coletor.yml` (um caminho de coleta: prazo, janela, `.feito`, artefato, reaplicação, commit); derivados pela cadeia canônica. 278 → 47 linhas.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_busca_web_pelo_coletor`

## F49 · União de conflito grava os logs compactos e os produtores, indentados

- **Noite:** 2026-10-13
- **Sintoma:** Cada commit da noite reescreve `saude_pipeline.json` e `painel_da_noite.json` inteiros (0 ↔ 5–7 mil linhas), alternando entre o commit do elo (união) e o da publicação (produtor).
- **Causa:** `unir_conflito_de_rodada.py` escrevia `LOGS_QUE_SO_CRESCEM` e o painel com `separators=(",", ":")`, supondo que o produtor gravasse compacto; os produtores gravam por `coletores_base.gravar_em`, indentado.
- **Prova:** commits 7d7d101e (juiz, 0 linhas) e ff8b1df1 (publicação, 6.756 linhas) de data/saude_pipeline.json; commits 45434034 (diários, 0) e 9f90cc09 (descoberta, 5.188) de data/painel_da_noite.json
- **Correção:** A união grava pela mesma porta dos produtores (`gravar_em`); o formato deixa de depender de quem commitou por último.
- **Caso de teste:** `scripts/unir_conflito_de_rodada.py --autoteste: a união grava no formato do produtor`

## F50 · União recusa o ramo que já uniu a main uma vez

- **Noite:** 2026-10-13
- **Sintoma:** Os PRs de dado de `coleta-dia/*` (#693, #694) recusaram `saude_pipeline.json` e `log_buscas/2026-10.jsonl` na segunda vez que trouxeram a `main` ("o lado nosso não começa pela base"); a união teve de ser feita à mão.
- **Causa:** `unir_log` e `unir_jsonl` exigiam que cada lado começasse com a base, item a item. Depois da primeira união, as linhas da `main` ficam depois das do ramo, e a base da segunda união deixa de ser prefixo.
- **Prova:** PR #693: saude_pipeline.json recusado no segundo merge da main (13/10 09:45); PR #694: log_buscas/2026-10.jsonl recusado no segundo merge da main (13/10 10:05)
- **Correção:** Os logs que só crescem unem por multiconjunto (base + o que cada lado tem a mais), a mesma regra que o painel da noite já usava desde o F44; `unir_painel` e a classe à parte saem.
- **Caso de teste:** `scripts/unir_conflito_de_rodada.py --autoteste: F50: ramo que ja uniu a main uma vez une de novo`

## F51 · Diários municipais consultam sempre os mesmos 50 municípios

- **Noite:** 2026-10-13
- **Sintoma:** Em outubro, o canal do diário municipal (Querido Diário) consultou 50 municípios distintos no mês inteiro: os mesmos 50 em toda noite, nas três chamadas da noite.
- **Causa:** `noturno_diarios.yml` chama `coletar_diarios_municipais.py --tamanho 50` três vezes sem `--lote`; o padrão era lote 1, ou seja `ordem[0:50]` sempre. A rotação só existia com `--pendentes-desde`, usado pelo `atualizar.py`.
- **Prova:** data/log_buscas/2026-10.jsonl, canal DOM: 50 ibge por dia em 01–12/10, interseção de 50 entre noites seguidas, 50 distintos no mês
- **Correção:** Sem `--lote`, a rodada toma os próximos da ordem de prioridade sem consulta ao Querido Diário nos últimos 45 dias (`pendentes_na_janela`, que já existia); 150 por noite cobrem os 5.571 numa volta. Em 14/10/2026 a rotação de 45 dias deu lugar à varredura semanal dos municípios com diário indexado no Querido Diário (decisão da editoria).
- **Caso de teste:** `coletar_diarios_municipais.py --autoteste: F51: sem --lote, todo indexado pendente na semana`

## F52 · Busca web pede só motores que não respondem do runner

- **Noite:** 2026-10-13
- **Sintoma:** A busca web voltou a rodar (F48) mas rendeu 1 pista em 560 consultas: 532 `motor_sem_resposta` e resultados alheios à consulta (wikipedia, reddit).
- **Causa:** O disjuntor de `motores_busca.py` só conhecia seis motores (duckduckgo, bing, brave, mojeek, startpage, qwant); desligava os mudos e o piso de dois trazia de volta os que respondiam lixo. O único motor que responde do runner, `google cse`, nunca era pedido.
- **Prova:** medir_revocacao.yml run 38433496633: 15 municípios com plano × 9 strings, revocação 60%, 761 de 761 candidatos de `google cse`; duckduckgo CAPTCHA/403, brave 429
- **Correção:** Sai o disjuntor (sentinela, contagem, desligamento, piso, arquivo de estado); a lista de motores é a medida — hoje só `google cse` — e muda por medição, com registro.
- **Caso de teste:** `motores_busca.py --autoteste: lista de motores declarada e não vazia`

## F53 · Monitor de imprensa (saúde) cai ao ler pista de outro produtor

- **Noite:** 2026-10-13
- **Sintoma:** `monitorar_imprensa_saude.py` termina com `KeyError: 'hash'` em 19 rodadas seguidas; nenhuma pista nova de imprensa de saúde entra na fila.
- **Causa:** A fila `pistas_imprensa_saude.json` tem dois produtores. Desde 01/10, `coletar_saude_estadual.py` (origem `funil_saude_estadual`) grava pela porta única pistas sem o campo `hash`, que só o monitor escreve; a dedução do monitor lia `p["hash"]` de toda pista.
- **Prova:** docs/SAUDE_PIPELINE.md (14/10): 'monitorar_imprensa_saude.py: erro em 19 rodadas seguidas — KeyError: 'hash''; data/pistas_imprensa_saude.json (14/10): 694 de 728 pistas sem `hash`, todas `funil_saude_estadual`, a primeira de 01/10/2026
- **Correção:** A dedução usa só quem tem `hash`, como o monitor regional já faz; a pista do outro produtor fica intacta. O autoteste passa a ter uma pista sem `hash` na fila.
- **Caso de teste:** `monitorar_imprensa_saude.py --autoteste: F53: pista de outro produtor sem hash`

## F54 · A reaplicação nunca recebia o manifesto da coleta perdida

- **Noite:** 2026-10-14
- **Sintoma:** O elo dos diários perdeu o push (run 38494173602: a união recusou 2 caminhos) e a reaplicação das 04:07 (run 38494227421) trouxe só filas, logs e evidências: `portas: (não reaplica)=199`, nenhuma decisão de dono único. DOE, atos de resposta e S2iD da noite ficaram só no artefato.
- **Causa:** O manifesto do F45 era `data/.coleta_perdida.json`. O `actions/upload-artifact` v4 descarta arquivo oculto por padrão; o manifesto nunca entrou no artefato, e sem ele a regra de três vias não roda.
- **Prova:** run 38494227421, passo 'Reaplicar o que a noite perdeu': 'portas: (não reaplica)=199, contador=17, evidencias=1, feito=51, fila=8, jsonl=3, log=4' — nenhuma porta `dono_unico:`; _coletor.yml: upload-artifact@ea165f8 (v4.6.2), sem `include-hidden-files`
- **Correção:** O manifesto passa a ser `data/coleta_perdida.json`, visível ao upload. O ensaio do F45 reprova manifesto com nome oculto.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_coleta_perdida_de_dono_unico_volta`

## F55 · Push dos diários recusado por dois índices que todo elo escreve

- **Noite:** 2026-10-14
- **Sintoma:** Run 38494173602 (diários, 01:09–02:51 UTC): 'Commit com rebase-e-push' falhou com '2 caminho(s) sem resolução conhecida; a rodada não comita'. DOE, atos de resposta e S2iD da noite não chegaram à main; `fontes_doe.json` segue com a tentativa de 12/10.
- **Causa:** Entre a base do elo e o push, a main mudou `data/evidencias.json` e `data/robots_registro.json` (commit 19db929b, 01:33). Nenhum dos dois tinha classe no resolvedor, e todo coletor os escreve. A reaplicação, por sua vez, unia a lista `evidencias` do índice, que está vazia: o índice vive em `itens`.
- **Prova:** git log ce2e450c..main até 02:52 UTC: só 19db929b toca arquivos fora das classes — evidencias.json, robots_registro.json e cobertura_declarada_uf.json (este, mesclado pelo git no elo seguinte); run 38494227421: 'evidencias: +0 no índice'
- **Correção:** `unir_conflito_de_rodada.py` une os dois índices pela base comum (`INDICES_POR_CHAVE`); a reaplicação une `itens` por sha256. Os dois entram em `config/escritores.json`.
- **Caso de teste:** `scripts/unir_conflito_de_rodada.py --autoteste: F55: índice de evidências une`

## F56 · Dois coletores da descoberta morrem com NameError toda rodada

- **Noite:** 2026-10-14
- **Sintoma:** `monitorar_politica_por_inteiro.py`: erro em 19 rodadas seguidas (`NameError: name 'ler'`); `monitorar_redes_oficiais.py`: erro em 4 (`NameError: name 'caidos'`), depois de gravar as pistas.
- **Causa:** `ler` usado sem import; `caidos`/`motivos` sobraram do disjuntor removido no F52 (#706). Nenhum portão lia nome sem definição: o autoteste não passa pelo `main` desses coletores.
- **Prova:** docs/SAUDE_PIPELINE.md (14/10): as duas linhas de erro com a contagem; pyflakes em todo .py versionado: 4 nomes sem definição (os dois acima, `gravar_em` em aplicar_c10_imprensa.py, `time` em coletar_sinais_risco.py)
- **Correção:** Import de `ler`; sai o bloco do disjuntor; os outros dois imports. `verificar_repositorio.py` (portão que já cobria script de workflow) passa a reprovar nome sem definição em todo .py, pelo pyflakes.
- **Caso de teste:** `scripts/verificar_repositorio.py --autoteste: nome usado sem import reprova (F56)`

## F57 · Ensaio real vermelho por disparo que falhou e contou como feito

- **Noite:** 2026-10-14
- **Sintoma:** Ensaio real 38584779850: 'faltam: descoberta, evidencias, juiz, sinais-fisicos' por 107 minutos; veredito vermelho e Issue #182 no robo-registro, sem nenhum elo ter falhado.
- **Causa:** `scripts/ensaio_real.py --conduzir` registrava o elo como disparado mesmo quando o `gh workflow run` falhava. A API devolveu 'could not create workflow dispatch event: HTTP 500' para a descoberta às 15:00:38, e o condutor nunca tentou de novo.
- **Prova:** log do run 38584779850, passo 'Conduzir a corrente': 'HTTP 500 (…/workflows/368685439/dispatches)' seguido de '→ disparado noturno_descoberta.yml'
- **Correção:** O elo só conta como disparado quando o `gh` sai com 0; a volta seguinte, um minuto depois, repete.
- **Caso de teste:** nenhum — falta: reproduzir exige a API do GitHub devolvendo 500 no disparo; o ensaio simulado não dispara workflow

## F58 · Diários perdem o commit: o resolvedor recusa o livro de fontes e dois derivados

- **Noite:** 2026-10-15
- **Sintoma:** Run 38664144535 (diários, 3h10 de coleta): 'RECUSADO data/cobertura_declarada_uf.json, data/fontes_consultadas.json, data/verificacao_municipal.json: caminho sem resolução conhecida'; o trabalho foi para o artefato.
- **Causa:** Desde 14/10 (#723, #725) diários e busca web marcam fontes diferentes no livro dos mesmos municípios, e o livro estava declarado 'pendente' no resolvedor. `verificacao_municipal.json` e `cobertura_declarada_uf.json` são regerados pela cadeia, mas não estavam entre os regeneráveis; e o coletor dos diários ainda escrevia em `verificacao_municipal.json` um espelho que `recalcular_mare.py --write` apagava a cada publicação (0 de 5.571 registros com o campo na main).
- **Prova:** log do run 38664144535, passo 22: as três linhas RECUSADO
- **Correção:** O livro une pela regra do produtor (janela de fontes, nível que não rebaixa, verificação mais recente); os dois derivados resolvem com a versão de cima e a cadeia regera; sai o espelho morto.
- **Caso de teste:** `scripts/unir_conflito_de_rodada.py --autoteste: F58: livro de fontes une as consultas dos dois lados; nível não rebaixa`

## F59 · Triagem e descoberta perdem o commit: árvore suja depois da união

- **Noite:** 2026-10-15
- **Sintoma:** Runs 38664701838 (triagem) e 38681351792 (descoberta): a união resolve, e o `rebase --continue` responde 'You must edit all merge conflicts' nas cinco tentativas.
- **Causa:** Depois da união o coletor rodava a cadeia de derivados, que reescreve `MARE_Indice_Documentacao.pdf` (fora da lista do `git add`); o `rebase --continue` recusa árvore com alteração não indexada.
- **Prova:** log dos dois runs: 'DERIVADOS: … MARE_Indice_Documentacao.pdf' seguido de 'You must edit all merge conflicts'; reprodução local: arquivo rastreado sujo faz `git rebase --continue` sair 1 com a mesma mensagem
- **Correção:** A união segue direto para o `rebase --continue`; quem regenera é o bloco A2-09, depois do rebase, que agora indexa `data/` e descarta o que o elo não comita.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_dois_elos_em_paralelo`

## F60 · Reaplicação concorrente duplica as linhas dos logs

- **Noite:** 2026-10-15
- **Sintoma:** Depois da reaplicação da manhã de 15/10: `data/log_buscas/2026-10.jsonl` 30.787 → 37.069 linhas com só +160 distintas; `saude_pipeline.json` com a mesma execução 7 vezes; `painel_da_noite.json` +244 linhas, +14 distintas.
- **Causa:** Cada elo reaplicava os artefatos ainda sem marcador e levava o resultado no PRÓPRIO commit; dois elos (e a busca web de cadência, fora da vez) reaplicaram os mesmos artefatos, e a união pela base comum soma o que os dois lados acrescentaram. O artefato de um elo perdido levava junto o que ele tinha reaplicado, que voltava de novo na reaplicação seguinte.
- **Prova:** data/log_buscas/2026-10.jsonl em 54b76676 (30.787/20.970 distintas) e 2b20b34e (37.069/21.130); data/saude_pipeline.json em 2b20b34e: 54 execuções repetidas, sete cópias cada
- **Correção:** A reaplicação vai ao ramo no seu próprio commit, antes da coleta, e recomeça do zero (fetch + reset) se o push for recusado — nunca por união. O commit do elo e o artefato da perda partem da reaplicação já empurrada.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_coleta_perdida_volta_para_dentro`

## F61 · Dois seguidores de pistas em paralelo perdem a rodada da busca web

- **Noite:** 2026-10-15
- **Sintoma:** Busca web de cadência 38705589401 (08:25→09:14 UTC) coletou e perdeu o commit: 'RECUSADO data/pistas_imprensa.json: os dois lados mudaram o campo seguimento da mesma pista para valores diferentes'.
- **Causa:** `seguir_pistas.py` rodava na descoberta, na busca web de cadência e na rodada semanal, fora de um grupo comum; dois seguiam as mesmas pistas no mesmo dia e gravavam `seguimento` com contagens diferentes — o caso que a porta recusa por regra.
- **Prova:** log do passo de commit do job 116324104565: linha RECUSADO data/pistas_imprensa.json, campo 'seguimento'; descoberta 945e1140 (08:38) seguiu pistas durante a cadência
- **Correção:** Um seguidor: `seguir_pistas.py` só na descoberta, dentro da vez da noite; sai da cadência e da rodada semanal.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_busca_web_pelo_coletor`

## F62 · Juiz de saúde estadual pulado pelo prazo: saude_uf.json parado em 02/10

- **Noite:** 2026-10-14
- **Sintoma:** Elo saude-estadual 38494227421 (14/10 02:52→04:08): --fontes 52 min, --canais interrompido, e '--doe', 'julgar_saude.py --aplicar' e 'fechar_saude.py' 'pulado — prazo do elo esgotado antes de começar'. Página de saúde mostrava verificação de setembro.
- **Causa:** O juiz, único comando que grava saude_uf.json, era o último da lista, depois de coletas que esperam timeout em hosts mortos (9 hosts com Errno 110); e, interrompido, não gravava nada do que julgara.
- **Prova:** log do job 115654953384: '[saude] coletar_saude_estadual.py: 3142s' (--fontes) e 'julgar_saude.py: pulado — prazo do elo esgotado antes de começar'; data/pistas_imprensa_saude.json: 251 pistas oficiais sem veredito do juiz (15/10)
- **Correção:** O juiz vem primeiro, sobre a fila acumulada, e usa `julgar_filas.julgar_lista`: interrompido pelo prazo, grava o que julgou.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_busca_web_pelo_coletor`

## F63 · Relógio da nuvem morreu no checkout da main na abertura da noite

- **Noite:** 2026-10-16
- **Sintoma:** Run 38833479557 (push em `relogio`, 01:08:21): actions/checkout de ref main de 01:08:25 a 01:13:24, cancelado pelo timeout-minutes: 5 do job; 'Despachar o que está devido' skipped. A abertura saiu 32 min atrasada pelo tique oportunista.
- **Causa:** O relógio (e o despachante) faziam checkout completo da main — 7 GB de evidencias/ — para ler scripts/, config/ e data/noite/, num job de 5 min; os demais checkouts da noite levaram 50–72 s, este travou.
- **Prova:** log do run 38833479557: checkout 01:08:25→01:13:24, job cancelado; run 38864675061 (relogio ef329f00, esparso): checkout em 8 s
- **Correção:** Checkout esparso (scripts, config, data/noite) na cópia do ramo `relogio` (ef329f00), no espelho da main e no `despachante.yml`.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_despachante_nao_depende_do_cron`

## F64 · Juiz de saúde interrompido pelo prazo avançava o corte da verificação

- **Noite:** 2026-10-15
- **Sintoma:** Run 38813432942 (ramo coleta-dia/2026-10-15-saude-estadual): julgar_saude.py interrompido pelo prazo do elo após 17 de 251 pistas; saude_uf.json saiu com corte 15/10/2026 sem nenhuma mudança de conteúdo.
- **Causa:** julgar_saude.py --aplicar carimbava o corte com a data do dia sempre que gravava; desde o F62 ele grava também quando interrompido, e o carimbo passou a dizer verificado o que ficou pendente.
- **Prova:** commit 1efeffc2: data/saude_uf.json só muda `corte` 02/10→15/10; data/saude_pipeline.json registra julgar_saude 'interrompido pelo prazo do elo'
- **Correção:** O corte só avança quando `julgar_lista` termina a fila (devolve não-interrompido); o julgado grava sempre.
- **Caso de teste:** nenhum — falta: caso de teste exige fila sintética no main() de julgar_saude; julgar_lista (que devolve a interrupção) tem caso próprio em julgar_filas

## F65 · Descoberta de planos revia os mesmos alvos e levava 9 noites para cobrir os 54

- **Noite:** 2026-10-16
- **Sintoma:** descobrir_planos.py --limite 20 no elo da descoberta: a fatia de alvos (27 UFs × 2 setores) girava pela hora do relógio; numa noite após a outra a janela recuava só 6 alvos.
- **Causa:** Início da fatia = (hora desde a época × 20) mód 54 (#731). O elo roda numa hora quase fixa: 24 × 20 ≡ 48 (mód 54), passo de −6 alvos por noite.
- **Prova:** aritmética do #731: (h+24)·20 − h·20 = 480 ≡ 48 (mód 54); 54/6 = 9 noites para a cobertura completa
- **Correção:** fatia_da_noite: a fatia anda 20 alvos por dia (três noites cobrem os 54); prazo próprio de 12 min no elo (prazo=12min, saude_pipeline) com salvamento parcial no SIGINT.
- **Caso de teste:** `descobrir_planos.py --autoteste › fatia anda por noite e cobre os 54 alvos em 3 noites`

## F66 · Triagem e preparação de pistas em dois elos paralelos perdem o commit do juiz

- **Noite:** 2026-10-16
- **Sintoma:** Juiz 38864702454 (08:10→09:22 UTC) julgou 150 pistas e perdeu o commit: 'RECUSADO data/pistas_imprensa.json: os dois lados mudaram o campo nivel_confianca da mesma pista'; o trabalho foi para o artefato coleta-perdida-juiz-38864702454.
- **Causa:** triar_confianca_pistas.py e revisar_pistas.py --preparar rodavam também na busca web de cadência e na rodada semanal, fora da vez da noite e em paralelo com descoberta e juiz; regravavam nivel_confianca e preparacao de pistas existentes.
- **Prova:** log do passo de commit do job 116875901428: linha RECUSADO, campo nivel_confianca; busca_web 27678664 (08:35) mudou nivel_confianca de 6 pistas (B→C) triadas pela descoberta das 07:48 na mesma noite
- **Correção:** Um dono por campo: triagem só na descoberta, preparação só no juiz; saem da busca web de cadência e da rodada semanal.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_busca_web_pelo_coletor`

## F67 · A chave do OpenAQ não chegava ao elo dos sinais: medição do ar apagada três semanas

- **Noite:** 2026-09-26→2026-10-16
- **Sintoma:** data/sinais_risco.json: fontes.openaq.status = aguardando_credencial ('OPENAQ_API_KEY ausente no ambiente'); 27 UFs com ar_medido vazio, com a chave cadastrada e aceita na sonda de 26/09.
- **Causa:** Segredo só entra num workflow reutilizável se o chamador o repassa. coletar_sinais_risco.py foi para noturno_sinais.yml (e roda em semanal_sinais_e_links.yml), que repassavam só ROBO_DEPLOY_KEY ao _coletor.yml; o comentário do _coletor.yml dizia que só o atualizar.yml passava chaves.
- **Prova:** noturno_sinais.yml e semanal_sinais_e_links.yml: bloco secrets só com ROBO_DEPLOY_KEY; validar_workflows.py (regra nova) reprova os dois com a main de 16/10; coleta no executor 16/10 (coleta-dia/2026-10-16-ar, run 38937054359): fontes.openaq.status = coletado, 8 capitais
- **Correção:** Os dois chamadores repassam OPENAQ_API_KEY e INMET_API_TOKEN; validar_workflows.py reprova chamador do _coletor.yml cujo comando cita no fonte uma chave opcional que ele não repassa.
- **Caso de teste:** `scripts/validar_workflows.py`

## F68 · Juiz da saúde estadual parou na 17ª de 251: host morto julgado pista a pista, e queda de rede virava recusa

- **Noite:** 2026-10-15
- **Sintoma:** julgar_saude.py --aplicar: 4.332 s, 17 julgadas (16× 'documento não baixado: URLError', todas do AP), interrompido pelo prazo; saude_uf.json com corte 02/10.
- **Causa:** julgar_pista tentava cada URL com buscar (timeout 150 s e repetições, ~4,5 min) mesmo quando o host já tinha falhado na pista anterior; e a falha de rede gravava veredito de recusa, que tira a pista da fila para sempre.
- **Prova:** log do run 38813432942 (coleta-dia/2026-10-15-saude-estadual): 16 URLError seguidas em editor.amapa.gov.br; fila de 16/10: 44 pistas pendentes e 16 recusadas por URLError no mesmo host
- **Correção:** Host sem resposta de rede sai do resto da rodada; falha de rede é pendente (sem veredito, volta na rodada seguinte), HTTP continua recusa; veredito antigo de queda de rede volta à fila; o corte só avança sem pendente.
- **Caso de teste:** `julgar_saude.py --autoteste (três casos F68)`

## F69 · Busca web com fila vazia: marca de motor mudo de antes de 14/10 contava como município consultado

- **Noite:** 2026-10-16→2026-10-17
- **Sintoma:** run 38989629349: 5× monitorar_busca_web.py --tamanho 150 com '0 municípios consultados, 0 pistas' (10 s) e busca_web.feito gravado.
- **Causa:** pendentes_na_janela contava qualquer entrada da fonte na janela de 15 dias. O livro ainda guarda 758 marcas 'decisão motor_sem_resposta' gravadas antes da regra de 14/10 (só resposta real marca); 191 municípios só tinham essa marca e saíam da fila.
- **Prova:** data/fontes_consultadas.json em 17/10: 5.571 com entrada desde 03/10; 5.380 com resposta real; log do run 38989629349 (abertura da noite 16→17, central 02:20 UTC)
- **Correção:** pendentes_na_janela ignora a marca de motor mudo; o livro não perde histórico; a fila volta a ter os 191 municípios. Fila vazia com nada devido continua sendo trabalho feito (regra 3).
- **Caso de teste:** `monitorar_busca_web.py --autoteste`

## F70 · Juiz commitou na main às 09:24 UTC, fora da janela da noite

- **Noite:** 2026-10-16→2026-10-17
- **Sintoma:** commit 'juiz automático (17/10/2026 09:24 UTC)' na main; o elo disparado às 07:58 commitou 24 min depois do fim da janela.
- **Causa:** O prazo da coleta era só teto do job menos margem; a guarda da janela olha só o início do elo. Elo de 90 min disparado perto das 08:00 passa das 09:00.
- **Prova:** painel_da_noite: juiz 2026-10-17 07:58→08:47 e commit às 09:24 (rebase-e-push); 15/10: juiz 08:41→09:09
- **Correção:** Na main, o prazo da coleta de todo elo termina no fim da janela menos a margem (`janela_da_noite.py --fim-da-janela`); o que sobra fica para a noite seguinte.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_fila_maior_que_o_prazo`

## F71 · Fila de pistas passou de 50 MB: URL gravada duas vezes em cada pista verificada

- **Noite:** 2026-10-16→2026-10-17
- **Sintoma:** main vermelha desde 09:24 (run 39021011449): data/pistas_imprensa.json com 50,1 MB, acima do teto do portão de tamanho.
- **Causa:** verificar_pista_imprensa.py gravava em verificacao_fonte.url a mesma URL da pista (19.954 de 19.978), 5,8 MB que ninguém lia.
- **Prova:** grep: verificacao_fonte.url sem leitor em .py/.js/.html; #815: 50,1 → 44,2 MB sem apagar pista
- **Correção:** O verificador não grava mais a cópia; as cópias iguais saíram do dado (#815). O crescimento de ~2 MB/noite da fila segue a tratar.
- **Caso de teste:** `scripts/verificar_tamanho_dos_dados.py`

## F72 · Juiz promoveu plano com endereço de notícia e a rede de proteção estava desligada

- **Noite:** 2026-10-17→2026-10-18
- **Sintoma:** main vermelha desde 18/10 02:36 e Publicar dados barrado: verificar_fichas_municipais reprova Ilhabela/SP (plano com endereço de notícia).
- **Causa:** aplicar_promocoes_do_juiz gravava o registro sem a régua D1 (rodar_portoes não inclui o portão das fichas) e o resolvedor de domínio caía em `except ImportError → None` porque `municipio_do_dominio` vive em scripts/.
- **Prova:** python3 scripts/verificar_fichas_municipais.py na main: 1 problema (Ilhabela/SP); `from municipio_do_dominio import` falha fora de scripts/ (ModuleNotFoundError)
- **Correção:** A promoção valida o registro com problemas_de_documento antes de gravar e importa scripts.municipio_do_dominio sem fallback; o registro saiu do banco (#851).
- **Caso de teste:** `scripts/verificar_fichas_municipais.py`

## F73 · Fila de pistas voltou a passar de 50 MB: texto de trabalho de pista encerrada

- **Noite:** 2026-10-18→2026-10-19
- **Sintoma:** data/pistas_imprensa.json com 52,7 MB em 18/10 e 56,1 MB em 19/10 07:07; portão de tamanho vermelho.
- **Causa:** Pista encerrada guardava título, trecho, verificação, preparação e histórico de tentativas, que só serviram para julgá-la; a fila cresce 1–3 MB por elo de busca.
- **Prova:** 20 MB dos 56 MB eram texto de pistas encerradas (medida por aberta()); trecho_documento e criterios de veiculo_nao_listado sem leitor
- **Correção:** limpar_fila_de_pistas.compactar tira o texto de trabalho da pista encerrada, aplicado pela triagem toda noite; 56,1 → 45,9 MB (#851). A poda das 9.165 pistas de decreto sem leitor aguarda a editoria.
- **Caso de teste:** `scripts/limpar_fila_de_pistas.py`

## F74 · Busca de pistas entregava redirecionador, página inicial, domínio alheio e o município errado

- **Noite:** 2026-10-26 (medição em todas as decisões)
- **Sintoma:** Das 31.735 decisões do juiz, só 3.496 leram um documento: 21.464 links do Google News nunca abertos, 3.209 consultas estaduais com rótulo de setor no campo município, 2.031 domínios não oficiais, 964 pares com domínio de outro ente ou UF, 3.119 páginas iniciais e listas.
- **Causa:** A porta da fila validava o esquema, não a entrada: qualquer domínio virava pista, a repetição era por URL crua e alvo, e o seguidor só seguia notícia A/B.
- **Prova:** notas/amostra500_julgamentos_26-10-2026.json (robo-registro); §1c do HANDOVER_REJULGAMENTO_PARALELO_26-10-2026
- **Correção:** Buscador 2: regras B1–B11 em buscador2.py, aplicadas na porta (scripts/pistas.py) e no seguidor (seguir_pistas.py); monitorar_redes_oficiais.py sai, a consulta estadual vai por UF (monitorar_busca_web.py --ufs).
- **Caso de teste:** `buscador2.py`

## F75 · União de conflito colapsava as recusas repetidas de pistas_rejeitadas.json

- **Noite:** 2026-10-29 (pistas_rejeitadas perdeu linhas na união)
- **Sintoma:** A `main` caiu de 39.872 para 33.335 entradas de pistas_rejeitadas.json depois do #1314; a trava 'união ≥ maior lado' passou porque conta chaves.
- **Causa:** O resolvedor tratava o log como fila de pistas (uma entrada por chave), mas a mesma pista recusada de novo é outra linha (39.161 entradas, ~20,7 mil chaves).
- **Prova:** scripts/unir_conflito_de_rodada.py: unir_fila_de_pistas deduplica por chave_da_pista; autoteste: caso 'repetidas contam' reprovava antes da correção
- **Correção:** pistas_rejeitadas.json passa a LOGS_QUE_SO_CRESCEM (multiconjunto pela base comum, total recalculado); sai de FILAS_DE_PISTA; autoteste do caso.
- **Caso de teste:** `scripts/unir_conflito_de_rodada.py`

## F76 · Ensaio real vermelho: elo morreu no checkout e o condutor esperou 83 min

- **Noite:** 2026-10-30
- **Sintoma:** Ensaio real 41134829009 (#1384): 'faltam: juiz, sinais-fisicos' até o teto de 110 min; Issue #351 no robo-registro; o run agendado do #1385 foi pulado ('Hora de ensaiar?') e ficou sem prova.
- **Causa:** O run do juiz no ramo (41138495642) terminou 'failure' em 2 min, preso no passo de checkout (infraestrutura do runner); `ensaio_real.py --conduzir` registra o elo como disparado e nunca o vê terminar sem sucesso, ao contrário do despachante da noite, que redispara.
- **Prova:** jobs do run 41138495642: 'juiz / coletar' failure, passo checkout in_progress, demais pending, 22:30–22:32 UTC; log do run 41134829009: juiz disparado no min 27, 'faltam: juiz, sinais-fisicos' do min 28 ao 109
- **Correção:** `a_refazer`: o condutor consulta os runs do ramo e redispara uma vez o workflow cujo último run terminou sem sucesso.
- **Caso de teste:** `scripts/ensaio_real.py --autoteste (4 casos de a_refazer)`

## F77 · Ensaio real vermelho: push do ramo passou de 2 GiB depois de esperar na fila

- **Noite:** 2026-11-02
- **Sintoma:** Ensaios reais 41373381856 e 41377512541 (#1437, #1438): 'remote: fatal: pack exceeds maximum allowed size (2.00 GiB)' no push do ramo ensaio-real; Issue no robo-registro.
- **Causa:** O dispatch fixa o SHA da main; o job esperou ~70 min na fila do grupo de concorrência e a main andou. O checkout é raso (depth 1) e o remoto já não anunciava aquele SHA, então o git não tinha ponta conhecida para subtrair e empacotou a árvore inteira.
- **Prova:** log do job 125079621531: push de HEAD para ensaio-real/2026-11-02-41377512541 rejeitado, 03:36:56 UTC; run 41377512541: criado 02:24, job iniciado 03:35 (fila atrás do run 146)
- **Correção:** `git fetch --depth=1 origin main` antes do push do ramo: a ponta atual passa a ser base conhecida e o pacote leva só o commit novo.
- **Caso de teste:** `.github/workflows/ensaio_real_da_noite.yml`

## F78 · Buscador 2: lotes de reprocessamento não baixam a fila (599 links com mesmo id e alvos diferentes)

- **Noite:** 2026-11-02
- **Sintoma:** Lotes 6 e 7 do Buscador 2 (#1442, #1445) fecharam links, mas `a_seguir(reprocessar=True)` ficou em 610 antes e depois do lote 7.
- **Causa:** `pistas.sincronizar` casava memória e disco por `chave_da_pista` (o `id`); a mesma URL existe como uma pista por alvo (599 pistas, 325 ids), então todas as pistas da memória caíam numa só do disco e as outras nunca recebiam `buscador2_em` nem o status de fechada.
- **Prova:** agregação em data/pistas_imprensa.json da main c27ccb26: 599 links do Google News sem buscador2_em, 325 chaves distintas; 781 chaves duplicadas no arquivo (1.645 excedentes); simulação offline com o código antigo: pistas marcadas só em 325 de 599; com a chave por alvo: reprocessar 610 → 0
- **Correção:** `sincronizar` casa por `chave_da_pista` + alvo (`_chave_com_alvo`); nada é apagado nem unido.
- **Caso de teste:** `scripts/pistas.py --autoteste (sincronizar atualiza cada pista de mesmo id e alvos diferentes)`

## F79 · Ensaio real vermelho: o GitHub recusou os cinco pushes do elo diários e o log culpou a main

- **Noite:** 2026-11-05
- **Sintoma:** Ensaio real 42127323105: `pushes_perdidos: [coleta-perdida-diarios-42127826132]`; cinco pushes com `fatal error in commit_refs` / `[remote rejected] (failure)`, todos registrados como "push recusado (main avançou)".
- **Causa:** O laço de push (`_coletor.yml`, `publicar_dados.yml`) dava um só nome e uma só espera (10 s × tentativa) a qualquer recusa; falha do servidor do GitHub não é corrida com a main.
- **Prova:** central, 06/11 00:25: o elo coletou, os cinco pushes ao ramo do ensaio voltaram erro do servidor; #1541 só muda regex de leitura
- **Correção:** `scripts/empurrar.py` faz o push, classifica a recusa (servidor × corrida), nomeia e espera 30 s × tentativa no servidor; os dois workflows passam a chamá-lo.
- **Caso de teste:** `scripts/empurrar.py --autoteste: commit_refs`

## F80 · Ensaio real vermelho: 502 da API do GitHub no disparo dos elos, e o ensaio esperou 110 min por elo que nunca começou

- **Noite:** 2026-11-06
- **Sintoma:** Ensaio real 42196031171 (main 866132aa): `could not create workflow dispatch event: HTTP 502` para noturno_diarios ×2 e noturno_triagem; veredito com seis elos sem marcador, nenhum run no ramo ensaio-real.
- **Causa:** O passo "Provocar dois pendentes" disparava com `&` + `wait` sem ler o código de saída: o passo terminava verde, e `ensaio_real.py --conduzir` já parte do pressuposto de que diários e triagem foram disparados.
- **Prova:** run 42196031171: passo de disparo com 502 nos três `gh workflow run`, `elos_sem_marcador` com os seis elos, `pushes_perdidos` e `cancelados_sem_refazer` vazios; o #1548 não entra no job: o ensaio não chama scripts/empurrar.py
- **Correção:** O passo repete cada disparo até 5 vezes com espera crescente e falha na hora, nomeando o GitHub, se todas recusarem.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_ensaio_real_fixa_a_noite`

## F81 · Rodada completa de domingo perde o commit: `atualizar` coletava os sinais de risco que são do elo `noturno_sinais`

- **Noite:** 2026-11-08
- **Sintoma:** `atualizar / coletar` (run 42433051903, dispatch 01:10 UTC) coletou 39 min e perdeu o commit com 33 caminhos `RECUSADO … sem resolução conhecida` (`data/riscos_municipio/*.json`, `alertas/vigentes.json`, `ar_medido.json`, `focos_referencia.json`, `sinais_risco*.json`) e `pistas_imprensa.json`; igual em 25/10 (40149551634) e 01/11 (41259903124). A reaplicação das 02:59 recuperou o artefato.
- **Causa:** `atualizar.py` chamava `coletar_sinais_risco.py`, cujos arquivos têm dono único em `config/escritores.json` (`noturno_sinais.yml`, elo das 01:17): no domingo as duas coletas gravavam os mesmos caminhos na mesma madrugada e o resolvedor recusava.
- **Prova:** `atualizar.py` linha 165 (antes do #1616) rodava `coletar_sinais_risco.py`; `config/escritores.json` declara `data/riscos_municipio/` de `noturno_sinais.yml`; logs do run 42433051903, linhas 2324–2368, 33 caminhos RECUSADO; mesma assinatura nos dois domingos anteriores; ensaio real 42468692596 (main e2731670, depois do #1616) verde
- **Correção:** A chamada saiu de `atualizar.py` (#1616, −8 linhas): o elo `noturno_sinais` segue como único coletor, todo dia.
- **Caso de teste:** nenhum — falta: O ensaio simulado não roda `atualizar.py` com a coleta de sinais do elo na mesma noite; a prova é o ensaio real verde e a ausência da chamada no código.

## F82 · Elo grava `.feito` mesmo quando o prazo pulou o último comando; a válvula registra `python3 x.py` como o script `python3`

- **Noite:** 2026-11-07
- **Sintoma:** Noite 06→07: `julgar_e_aplicar_descobertas.py`, `aplicar_promocoes_do_juiz.py` e `scripts/amostra_auditoria_semanal.py` pulados por prazo às 08:57 no elo `juiz`; noite 03→04: `proveniencia_estadual.py` pulado no `doe-incremental`, que gravou `.feito`. Na válvula `coleta-dia/*` a linha de saúde saía com o script `python3`.
- **Causa:** O marcador só olhava a fila declarada em `restante`; comando pulado por prazo não entrava em lugar nenhum, e `saude_pipeline.rodar` registrava `argv[0]` (o interpretador) quando o comando vinha como `python3 x.py`.
- **Prova:** linhas `pulado` de `data/saude_pipeline.json` em 06/11 08:xx, 07/11 08:xx e 08/11 08:xx; `.feito` do `doe-incremental` de 04/11 gravado depois do pulo; LOTES: blocos da central de 04/11 (item c) e da J18 de 07/11 10:3x
- **Correção:** `saude_pipeline.py --terminou-pulando <epoch>` diz se o último comando do elo foi pulado; o marcador soma 1 ao restante e grava `.parcial`, que a reserva refaz na janela. `nome_do_script` registra o `.py` do comando.
- **Caso de teste:** `scripts/saude_pipeline.py --autoteste: terminou_pulando`

## F83 · Créditos do Netlify esgotados: 35 h de domínio congelado, publicador vermelho sem nomear a causa

- **Noite:** 2026-11-07
- **Sintoma:** De 07/11 ~13:00 a 08/11 21:01 UTC o site no ar ficou na foto de 07/11 10:21 (Inmet e Cemaden 'Sem atualização desde 07/11 05:44', cartões municipais velhos, #1625 invisível). Todo `Repor o site no domínio` do publicador saiu vermelho; o vigia abriu as Issues #397, #400 e #401 sem a causa no corpo.
- **Causa:** O Netlify cobra 15 créditos por deploy de produção (prévia e falha custam zero) e o publicador repunha o domínio a cada rodada com dado novo — 26 deploys em 05/11 e 25 em 06/11, 375 créditos/dia contra 300/mês (Free) ou 1.000/mês (Personal). Resposta da API: 'Account credit usage exceeded - new deploys are blocked until credits are added'.
- **Prova:** runs 42389755567 (07/11 16:12) e 42470034368 (08/11 10:12) de verificar_publicado.yml: 'credit usage exceeded'; passo Repor com conclusion=failure em todo publicar_dados.yml de 07/11 16:xx a 08/11 19:xx; último 'Deploy is live' antes do bloqueio: run 42362761178, 07/11 10:21 UTC
- **Correção:** #1626: `repor_dominio.sh` decide por `scripts/janela_de_deploy.py` (último deploy de produção no ar via listSiteDeploys; só deploya se `manifesto=<hash>` mudou e a janela de 12 h fechou); vigia trata ADIADO como aviso e põe o relatório do deploy no corpo da Issue; reposição manual usa --forcar. Créditos repostos pela editoria em 08/11 ~20:50 UTC; domínio reposto às 21:01.
- **Caso de teste:** `scripts/janela_de_deploy.py --autoteste (10 casos)`

## F84 · Rodada semanal disparada no sábado de Brasília: financiamento sem coleta desde 01/11

- **Noite:** 2026-11-08
- **Sintoma:** Portão de frescor vermelho na main em 11/11: mps_2026, despesa_182 e programas_faf_2026 com gerado_em 01/11; por_uf e serie_nacional com corte 22/10. Todo PR reprovado.
- **Causa:** O temporizador `rodada_semanal` é devido no domingo UTC a partir das 01:00, e o despachante o disparou às 01:10 UTC de 08/11 (22:10 de sábado em Brasília). `atualizar.py` decide a cadência no fuso da redação, viu sábado e encerrou sem coletar. O cron das 03:10 UTC chegou às 10:10 e a guarda da janela o adiou. Nenhuma rodada coletou no domingo.
- **Prova:** run 42433051903 (08/11 01:10 UTC): atualizar.py sem etapas de coleta; run 42470261402 (08/11 10:10 UTC): COLETA ADIADA pela guarda da janela; run 42977418722 (11/11 07:09 UTC): '[cadência] ... não é domingo ... encerra sem coletar'
- **Correção:** `nao_antes_do_cron: true` em `rodada_semanal`: o despachante só a julga devida a partir das 03:10 UTC de domingo (00:10 de Brasília), quando `atualizar.py` já vê domingo. Recoleta de 11/11 pela válvula `coleta_de_dia` (financiamento-semanal).
- **Caso de teste:** `scripts/despachar_temporizadores.py --autoteste (dois casos F84: 01:10 UTC de domingo não devido; 03:20 devido)`

## F85 · Edição do diário publicada com atraso ficava "sem edição" para sempre (AM)

- **Noite:** 2026-11-13
- **Sintoma:** `data/doe_edicoes/AM.json` com 06/11 e 09/11 em `sem_edicao_na_data`; em 15/11 o portal do diário do Amazonas lista as duas (ids 18266 e 18270) e ainda não lista 12 e 13/11.
- **Causa:** O portal do Amazonas sobe a edição dias depois da data. `coletar_edicoes_doe` só tentava de novo a data "sem edição" por três dias; passada a janela, a ausência virava final e a edição nunca era lida.
- **Prova:** run 43698793376 (15/11): `edicoes_from_data/2026-11-06.json` e `2026-11-09.json` com `itens`; `2026-11-12.json` e `2026-11-13.json` com "Edição não existente!"; data/doe_edicoes/AM.json em 15/11: 16 datas `sem_edicao_na_data`, entre elas 06/11 (medida em 09/11) e 09/11 (medida em 10/11)
- **Correção:** `ausencia_a_rever`: a ausência de edição só é final quando medida pelo menos dez dias depois da data; até lá a data volta a ser tentada em toda rodada. As já gravadas com medição precoce são relidas uma vez.
- **Caso de teste:** `coletar_edicoes_doe.py --autoteste (caso "ausência de edição só é final medida dez dias depois da data")`

## F86 · Lote de evidências acima de 2 GB derrubava o elo e o juiz era pulado

- **Noite:** 2026-11-14
- **Sintoma:** Noite de 14→15/11: `Noturno — evidências e OCR` vermelho seis vezes e `Noturno — juiz automático` pulado seis vezes; o juiz rodou uma vez, pela reserva. Releases `evidencias-2026-10` e `evidencias-2026-11` sem ativo.
- **Causa:** O envio do lote mensal ao Release era um job dentro do workflow do elo. O lote de novembro chegou a 2.152 MB e o GitHub recusa ativo de 2 GB (HTTP 422, `size must be less than 2147483648`); o `--clobber` já tinha apagado o ativo anterior. Run vermelho por causa de um acessório, e o elo seguinte só roda depois de run verde.
- **Prova:** run 43696015366 (15/11 08:45 UTC): job `publicar_lote`, HTTP 422 `size must be less than 2147483648`; noturno_juiz.yml em 15/11: 6 runs `skipped`, 1 `success`; noturno_evidencias.yml: 6 `failure`
- **Correção:** O lote sai em partes pelo primeiro dígito do hash, cada uma abaixo do teto, publicadas uma a uma em workflow próprio (`lote_de_evidencias.yml`); `validar_workflows.py` reprova job acessório dentro de workflow de que um elo depende.
- **Caso de teste:** `scripts/empacotar_evidencias.py --autoteste (caso das partes) e scripts/validar_workflows.py (job acessório em elo da corrente)`

## F87 · Pista de imprensa nascia sem data de entrada e vencia no mesmo dia

- **Noite:** 2026-11-17→2026-11-18
- **Sintoma:** `main` vermelha depois da descoberta das 03:53 UTC de 18/11: portão da fila não humana com 4 pistas de imprensa pendentes há mais de 21 dias, gravadas naquela noite.
- **Causa:** `monitorar_imprensa_regional.registrar` e `monitorar_imprensa_saude.registrar` gravavam a pista sem `registrado_em`; desde 17/11 `pistas.data_da_pista` cai em `data_publicacao`, e a matéria de 2025 ou de maio a julho de 2026 entrava já vencida.
- **Prova:** commit da descoberta `249d7560` (18/11 03:53 UTC): 4 pistas sem `registrado_em`, `data_publicacao` anterior a 28/10; #1856: carimbo na criação; Portões verde (run 6843)
- **Correção:** Os dois monitores carimbam `registrado_em` ao criar a pista (#1856). Raiz que fica: os dois escrevem a fila por fora de `scripts/pistas.py` (dívida nomeada em `config/escritores_legados.json`); a porta carimbaria sozinha.
- **Caso de teste:** `monitorar_imprensa_regional.py --autoteste: pista nasceu sem a data de entrada`

## F88 · Triagem e anotação de confiança desfaziam uma à outra toda noite

- **Noite:** 2026-11-17→2026-11-18
- **Sintoma:** `data/pistas_imprensa.json` com cerca de 150 mil linhas de diff por noite: 22.825 pistas encerradas perdem `sinais`, `alertas` e `pontos_confianca` na triagem e os recebem de volta na descoberta seguinte.
- **Causa:** `triar_confianca_pistas.anotar_e_gerar_fila` anotava a fila inteira, inclusive a pista encerrada; `triar_fila.py --aplicar` compacta a encerrada (`limpar_fila_de_pistas.compactar`) e apaga esse texto de trabalho.
- **Prova:** `main` 70b2ee5e (18/11): 22.825 de 22.825 encerradas com `sinais`/`alertas`/`pontos_confianca`; noturno_descoberta.yml roda `triar_confianca_pistas.py`; noturno_triagem.yml roda `scripts/triar_fila.py --aplicar`
- **Correção:** A anotação pula a encerrada (`limpar_fila_de_pistas.encerrada`, a mesma regra que a verificação da descoberta já usa).
- **Caso de teste:** `triar_confianca_pistas.py --autoteste: encerrada não recebe texto de trabalho`

## F89 · Elo commitava o dado do PDF-índice sem o PDF e deixava a `main` vermelha até o publicador

- **Noite:** 2026-11-17→2026-11-20
- **Sintoma:** Portão 12 vermelho no push da `main` depois de commits de elo (triagem 18/11 02:09, 18/11 08:51, 20/11 04:05): `MARE_Indice_Documentacao.pdf` obsoleto; o publicador seguinte resselava e a `main` voltava a verde.
- **Causa:** `_coletor.yml` regenera a cadeia canônica (que reescreve o PDF a partir de `data/verificacao_resumo.json` e afins) e sela o hash novo no manifesto, mas o `git add` do elo listava só `data/`, `dados-abertos/`, `feeds/`, `selos/`, `evidencias/` e o manifesto: o PDF ficava para trás e o `git checkout -- .` o descartava.
- **Prova:** run 44672129649 (commit 681ebdda, triagem 20/11 04:05): job `portoes · dado`, 'DERIVADOS… MARE_Indice_Documentacao.pdf | 2 +-'; o commit muda `data/verificacao_resumo.json`; run 44221172481 (18/11 02:09, triagem): mesmo PDF obsoleto
- **Correção:** O PDF-índice entra nas três listas de `git add` do elo; conflito nele já se resolve por regeneração (`unir_conflito_de_rodada.REGENERAVEIS`).
- **Caso de teste:** `scripts/verificar_derivados.sh (portão 12 no push da `main`)`

## F90 · Pista que completava 22 dias na madrugada só vencia na noite seguinte e deixava a `main` vermelha o dia inteiro

- **Noite:** 2026-11-21→2026-11-22
- **Sintoma:** Portões no push da `main` vermelhos desde 03:03 UTC de 22/11 (`23d989b`; a Issue #467 abriu às 03:00): 'FILA NÃO HUMANA: 3 item(ns)… pendente há mais de 21 dias (2026-10-31)'.
- **Causa:** `triar_fila.py` contava o prazo por `hoje_editorial()` (Brasília). A triagem roda ~01:15 UTC, 22h em Brasília do dia anterior: a pista com 21 dias não vencia; à meia-noite de Brasília passava a 22 e o portão (mesmo relógio, horas depois) reprovava até a triagem da noite seguinte.
- **Prova:** run 45005339883 (job `portoes · estrutura`): 3 pistas de 2026-10-31; run 44970676196 (triagem 22/11 01:16 UTC): triar_fila rodou com hoje=2026-11-21; o run de 08:37 pulou (triagem.feito); desfecho_por_prazo nas pendentes: 0 vencidas com 2026-11-21, 3 com 2026-11-22
- **Correção:** O prazo da triagem conta pela data da noite (`janela_da_noite.noite_corrente`), que é o dia que vem; vencidas fechadas no próprio PR.
- **Caso de teste:** `scripts/triar_fila.py --autoteste ('a triagem das 01:16 UTC fecha quem faz 22 dias naquele dia')`

## F91 · O B2 nunca resolvia o Google News: a limpeza de 19/10 apagou o título de 5.802 links, e a busca no veículo não tinha o que procurar

- **Noite:** 2026-11-23 (B2, reprocesso manual)
- **Sintoma:** Lotes do Buscador 2 de 22 e 23/11 com 0 redirecionamento resolvido em 5.802 links do Google News; 195 de 199 pistas seguidas com falha de rede.
- **Causa:** `scripts/limpar_fila_de_pistas.compactar` tirava `titulo` e `trecho` de toda pista encerrada (decisão de 19/10 para cortar tamanho). Os links do B2 fecharam sem título, e `resolver` só busca no veículo com título. Além disso, `seguir` não passava veículo nem título ao B2.
- **Prova:** data/pistas_imprensa.json em origin/main: 5.802 links do Google News, 2 com título; arquivo/limpeza_26-10-2026/pistas_imprensa_retiradas.json: 1.863 desses links com título guardado
- **Correção:** `compactar` guarda `titulo` nos links do Google News; `seguir` passa veículo e título ao B2, com teto de 300 buscas por rodada, e reabre uma vez as pistas fechadas que têm título e veículo (`e_b2_sem_busca`).
- **Caso de teste:** `seguir_pistas.py --autoteste ('B2: busca no veículo com o título do arquivo, e a URL achada entra como pista nova')`

## F92 · Elo do juiz caía no passo do Tesseract: trava do apt com órfão do navegador e espelho lento

- **Noite:** 2026-11-19 e 2026-11-23 (juiz; 23/11 no ensaio real)
- **Sintoma:** `Noturno — juiz automático` falhou antes da coleta: 19/11 (runs 44472852709 e 44498370064) com `Could not get lock /var/lib/dpkg/lock-frontend ... held by process 2804 (apt-get)`; 23/11 (run 45152658482) com o passo parado até o teto de 5 min.
- **Causa:** O passo do navegador (`timeout 240 npx playwright install --with-deps`) bateu o teto; o `timeout` encerra o `npx`, não o `apt-get` filho sob `sudo`, que segue com a trava. O passo seguinte (`apt-get update && install` do Tesseract) não esperava trava nem repetia conexão parada.
- **Prova:** job 137617766269: passo do navegador 2 min 22 s, passo do Tesseract 5 min até o teto; teste local (apt 2.8, Ubuntu 24.04): com a trava de `lists/` segura, `apt-get update` sai em 1 s com ou sem DPkg::Lock::Timeout; `install` espera a trava do dpkg com a opção
- **Correção:** `_coletor.yml`: `install` com DPkg::Lock::Timeout=240; `update` repetido até 12 vezes a cada 10 s; Acquire::Retries=3 e Acquire::http::Timeout=30 contra espelho parado; teto do passo 8 min. Pacote que não instala derruba o elo com o nome do passo e a reserva refaz (D1).
- **Caso de teste:** nenhum — falta: caso no ensaio simulado (ele não instala pacote do sistema); o ensaio real roda o passo no elo do juiz, e a reprodução local da trava está no PR

## F93 · O teto de 300 buscas no veículo valia por bloco, não por rodada: o lote fez cerca de 1.500 buscas

- **Noite:** 2026-11-23→2026-11-24 (reprocesso manual, run 45305563320)
- **Sintoma:** Run 45305563320: blocos de 193–200 buscas, em sete blocos; 0 links do Google News resolvidos, e o commit da rodada foi recusado pela união.
- **Causa:** `seguir()` criava o contador de buscas por chamada, e a rodada chama `seguir()` a cada bloco de BLOCO URLs. O teto valia por bloco.
- **Prova:** log do run 45305563320: sete blocos com 'busca(s) no veículo' de 193 a 200 cada
- **Correção:** `contador_buscas` é da rodada e passa a cada bloco; teste que roda dois blocos e conta 300.
- **Caso de teste:** `seguir_pistas.py --autoteste ('B2: o teto vale para a rodada inteira, somado entre blocos')`

## F94 · Rodada de domingo perde o commit quando ela e o juiz julgam a mesma pista na mesma noite

- **Noite:** 2026-11-15 e 2026-11-22 (atualizar, domingo)
- **Sintoma:** `atualizar / coletar` (run 44980777132, 22/11, 4h09 de coleta) perdeu o commit: `pistas_imprensa.json` recusado por `julgamento_automatico` e `pistas_imprensa_saude.json` por `repeticoes`; a reaplicação (job 137144544975) recusou de novo as duas filas.
- **Causa:** `atualizar.py` roda `julgar_e_aplicar_descobertas.py`, que grava `julgamento_automatico` na pista; o elo do juiz grava o mesmo campo na mesma noite. O resolvedor não tinha regra para o campo e recusava o arquivo inteiro.
- **Prova:** logs do run 44980777132 e do job 137144544975 (handover de erros do GitHub, item 2); `julgar_e_aplicar_descobertas.py` grava `pista['julgamento_automatico'] = {'data': hoje, **r}`
- **Correção:** D2 no resolvedor: APLICADA vence ABSTENCAO; duas ABSTENCAO, a data mais nova e, no mesmo dia, a da `main`; duas APLICADA diferentes ou caso não coberto: a pista fica como na `main`, a fila une e o caso sai como aviso no log. `repeticoes` já soma pela base (A1, 23/11). Cinco casos D2 em `unir_conflito_de_rodada.py --autoteste`.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_dois_elos_em_paralelo`

## F95 · Coletor do cadastro federal caiu sem deixar tentativa e o frescor avermelhou a main

- **Noite:** 2026-11-21→22 (semanal sinais e links); main vermelha de 24/11 03:32 em diante
- **Sintoma:** Portões no push da `main` vermelhos desde 24/11 03:32: `FRESCOR — DEFESA CIVIL: cadastro_prioritarios_federal.json: 10 dias desde 2026-11-14 (limite 9)`.
- **Causa:** No run 44970135352 (22/11 01:09) `coletar_cadastro_prioritarios.py` recebeu `Connection reset by peer` do gov.br ao baixar a nota técnica e terminou em exceção, sem gravar nem registrar tentativa; o run das 15:33 foi adiado pela guarda (fora da janela). Sem tentativa no painel, a regra de 01/11 (fonte que recusa) não se aplicava.
- **Prova:** run 44970135352, passo `coletar_cadastro_prioritarios.py`: `URLError ... [Errno 104] Connection reset by peer`, status erro; run 45327223052 (Portões na main): `cadastro_prioritarios_federal.json: 10 dias desde 2026-11-14`
- **Correção:** Falha ao baixar nota técnica ou validação reprovada registra a tentativa (`registrar_tentativa_coletor`, resultado `falhou`, motivo, arquivo) e sai com erro; o frescor passa a medir a idade do dado sem reprovar quem tentou. Coleta refeita por dispatch na janela (run 45332094178).
- **Caso de teste:** `coletar_cadastro_prioritarios.py --autoteste: nota técnica que não abre deixa tentativa que o frescor aceita`

## F96 · O prazo do estoque de pendentes venceu com a fila cheia e a `main` ficou vermelha

- **Noite:** 2026-11-15→2026-11-16
- **Sintoma:** Portões no push da `main` vermelhos por 6h41 em 16/11: `FILA NÃO HUMANA` com 914 pistas pendentes de documento há mais de 21 dias.
- **Causa:** O portão dava prazo declarado ao estoque antigo (`PRAZO_DO_ESTOQUE = 2026-11-15`): até a data o passivo só era contado; depois dela virou falha. Nenhuma rotina fechava o estoque antes da data, e a triagem aplicava o prazo só às pistas da rodada do juiz.
- **Prova:** handover de erros do GitHub de 23/11, item 3: 914 pistas, 6h41 de `main` vermelha; #1800: recusas fechadas com motivo, servidores inalcançáveis como `inacessivel_persistente`, 11 registros fora do esquema fechados
- **Correção:** #1800 fechou o estoque, cada pista com o motivo; desde #1824 a triagem aplica o prazo à fila inteira, toda noite.
- **Caso de teste:** `scripts/verificar_fila_nao_humana.py --autoteste: pendente de 30 dias depois do prazo do estoque: reprova`

## F97 · Três contas de prazo com datas diferentes: a pista sem `registrado_em` nunca vencia na triagem e reprovava no portão

- **Noite:** 2026-11-16→2026-11-17
- **Sintoma:** Portões no push da `main` vermelhos por 5h52 em 17/11: `FILA NÃO HUMANA` com duas pistas pendentes há mais de 21 dias (Curitiba/TCE-PR de 26/10 e um decreto de MS de 03/06).
- **Causa:** O portão lia `registrado_em` e, sem ele, a data de publicação; a triagem e a limpeza liam só `registrado_em`. A pista sem o campo nunca vencia para quem fecha e vencia para quem reprova.
- **Prova:** #1824: as duas pistas citadas pelo portão, sem `registrado_em`; 9 pistas fechadas por prazo no próprio PR, com a mesma data para os três
- **Correção:** `scripts/pistas.py` tem `DIAS_DE_VIDA`, `data_da_pista` e `dias_na_fila`, e o portão, a triagem e a limpeza passam a usá-las; pista sem data legível fecha com o motivo dito (#1824).
- **Caso de teste:** `scripts/triar_fila.py --autoteste: data de publicação conta quando falta o registro (a mesma data do portão)`

## F98 · A quarentena não movia pista sem `id` e a publicação ficou parada por 3h40

- **Noite:** 2026-11-18→2026-11-19
- **Sintoma:** Desde 03:23 UTC de 19/11 a `main` vermelha e o publicador reprovando: `verificar_esquema_de_pista.py` dizia que a quarentena NÃO limpou a fila ativa (7, depois 29 pistas de `data/pistas_imprensa.json`); nenhuma publicação automática de 02:48 a 06:52.
- **Causa:** `quarentenar()` recortava a identidade do texto do problema (`split(":")`): pista sem `id` tinha a URL como identidade, e `https` nunca casava. As 29 pistas vinham de `monitorar_imprensa_regional.py`, que gravava a fila por fora de `scripts/pistas.py`.
- **Prova:** reprodução na `main` `f21077be` (#1921); run do publicador de 19/11: 'a quarentena NÃO limpou a fila ativa'
- **Correção:** A quarentena confere cada pista sozinha; o coletor grava pela porta (`pistas.gravar_lote`) e sai de `escritores_legados.json` (#1921). Caso da pista sem `id` e sem endereço acrescentado em 24/11 (#2049).
- **Caso de teste:** `scripts/verificar_esquema_de_pista.py --autoteste: pista sem `id` (identidade = URL, com dois-pontos) também sai da fila ativa`

## F99 · PR de dado da válvula nascia em conflito e os Portões não rodavam nele

- **Noite:** 2026-11-23→2026-11-24
- **Sintoma:** #2038 e #2045 abertos pela válvula `dirty` e sem run de `pull_request`; a A3 disparou `portoes.yml` à mão, numa base sem o #2037, e leu vermelho de frescor que a `main` já não tinha.
- **Causa:** O ramo `coleta-dia/*` nasce da `main` do disparo e o `_coletor.yml` só fazia rebase sobre o próprio ramo; em duas horas de coleta a `main` mudou log, filas e manifesto. PR em conflito não ganha run de `pull_request`.
- **Prova:** #2045: mergeable_state dirty, só run de workflow_dispatch (45384876602); #2038: só run de workflow_dispatch
- **Correção:** Na válvula, antes do push, `git merge` da `main` com a união pela base comum (`unir_conflito_de_rodada.py`); se a união recusar, o PR sai como antes e o aviso nomeia /merge-main.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_valvula_traz_a_main`

## F100 · Lote do Buscador 2 perdido: a união recusou `buscador2_em` com datas diferentes

- **Noite:** 2026-11-23→2026-11-24
- **Sintoma:** Válvula `buscador2-reab-2026-11-24` (run 45305563320, 01:33→04:11) falhou no commit; 2h38 de trabalho só no artefato `coleta-perdida-…`.
- **Causa:** O seguidor regrava `buscador2_em` (e `busca_veiculo_em`) com a data de cada passada; o lote e a noite passaram pela mesma pista em dias diferentes e `_politica_do_campo` não tinha regra para o campo, então recusava a fila inteira.
- **Prova:** LOTES 24/11 04:12: conflito de rebase em `data/pistas_imprensa.json`, campo `buscador2_em` dos dois lados; seguir_pistas.py: `p["buscador2_em"] = hoje_iso` a cada pista seguida; `restantes` compara com a data de hoje
- **Correção:** Os dois campos unem pela data mais nova (a última passada), como `rejeitada_em` une pela mais antiga.
- **Caso de teste:** `scripts/unir_conflito_de_rodada.py --autoteste ('F100: buscador2_em e busca_veiculo_em vencem a data mais nova (última passada)')`

## F101 · Publicador perde o commit: derivado regenerado depois da união fica fora do índice

- **Noite:** 2026-11-24→2026-11-25
- **Sintoma:** Run 45526087142 (01:29): job `publicar` morreu em "Empurrar com rebase (item 1a)" com "commit perdido para main em movimento"; recuperado pelo run das 01:51.
- **Causa:** No laço de rebase, depois da união e da cadeia canônica, o índice recebia só os caminhos com escritor declarado (`commit_do_elo.py publicar --somente-indice`); o cartão, as páginas e os PDFs regenerados ficavam sujos e `rebase --continue` recusava nas cinco tentativas.
- **Prova:** log do job `publicar` do run 45526087142: "4 caminho(s) resolvido(s)", "caminho sem escritor declarado, fora do commit: data/municipios_card.json", "You must edit all merge conflicts" ×5
- **Correção:** O laço põe no índice todo arquivo rastreado que a regeneração mudou (`git add -u`), o mesmo conjunto que o commit local já leva; `--somente-indice` sai do `commit_do_elo.py`.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_publicador_segue_o_rebase`

## F102 · PR de dado da válvula conflita com a publicação em `data/saude_pipeline.json`

- **Noite:** 2026-11-24→2026-11-25
- **Sintoma:** #2078 (D3, válvula `a1-d3b`) nasceu limpo e conflitou três vezes enquanto os Portões rodavam; merge só depois de tirar à mão a linha da válvula do log.
- **Causa:** A válvula comitava as próprias linhas de `data/saude_pipeline.json`; de dia a publicação automática anexa ao mesmo log a cada run, e o merge do GitHub não usa o resolvedor da base comum.
- **Prova:** LOTES 25/11 10:5x e 11:0x: três realinhamentos do #2078, conflito só em `data/saude_pipeline.json`
- **Correção:** No commit do `_coletor.yml`, ramo `coleta-dia/*` devolve o log da corrente à base antes do `git add`; as linhas da válvula ficam no resumo do job.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_valvula_nao_comita_o_log`

## F103 · Portões de PR rodam no commit anterior ao selo; execução pulada conta como aprovada

- **Noite:** 2026-11-24→2026-11-25
- **Sintoma:** De 24/11 10:35 a 25/11 09:30 UTC, 11 de 12 execuções vermelhas de "Portões" em PR (`✗ DERIVADOS: o manifesto está obsoleto`) rodaram no commit sem selo; o commit selado teve os quatro jobs pulados (#2059, run 45447763800).
- **Causa:** O PR carregava derivados que são função do repositório inteiro (manifesto, `mudancas.html`, `CODEMAP.md`); o `ready_for_review` do #2040 corria com o push do selo.
- **Prova:** robo-registro notas/HANDOVER_SELO_NA_MAIN_25-11-2026.md §1: tabela por execução (head testado × commit do selo × hora do "pronto")
- **Correção:** PR 1 (D3/D4): o publicador regenera e commita `CODEMAP.md` com o resto; no push da `main`, derivado velho passa com aviso enquanto a `main` aguarda selo (`scripts/selo_da_main.py`) e reprova quando selada. PR 2 (D1/D2): o selo sai do PR.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_main_se_sela`

## F104 · Rebase limpo do publicador sela a `main` com derivado velho

- **Noite:** 2026-11-26→2026-11-27
- **Sintoma:** Portões vermelhos na própria publicação: c8827d0 (26/11 18:10, run 45873921293) e 31ffb54 (20:45, run 45893576823) com `mudancas.html` e manifesto obsoletos; e7655e17 (27/11 11:46, run 45993494777) com `data/cobertura_declarada_uf.json` e manifesto.
- **Causa:** O laço de push só regenerava os derivados no caminho com conflito; quando a `main` recebia um merge entre a regeneração e o push (#2143, #2161), o rebase limpo assentava o selo, calculado sobre a base antiga, em cima do dado novo.
- **Prova:** run 45992794523 (Publicar dados, head 6afebaa9): `Successfully rebased`, `88ca0839..e7655e17 HEAD -> main`, sem regeneração; 88ca0839 é o #2161
- **Correção:** publicar_dados.yml: regenerar e emendar o commit sempre que a base do rebase mudou, limpo ou unido; a união só fica com a versão de cima do derivado.
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_publicador_segue_o_rebase`

## F105 · Semanal de sinais e links perde o commit: painel dos coletores de saúde sem resolução declarada

- **Noite:** 2026-11-28→2026-11-29
- **Sintoma:** Run 46209863114 (semanal_sinais_e_links, dispatch 01:09 UTC): 'RECUSADO data/saude_desfechos/coletores_painel.json: caminho sem resolução conhecida'; a rodada não comitou e o trabalho foi para o artefato.
- **Causa:** `coletores_painel.json` é append-only por declaração do produtor (`coletores_base.registrar_tentativa_coletor`, uma linha por tentativa) e tem vários escritores (`coletar_sg_esus`, `coletar_srag_sivep`, `coletar_transferegov`, `coletar_cadastro_prioritarios`), mas não constava de `LOGS_QUE_SO_CRESCEM` em `scripts/unir_conflito_de_rodada.py`.
- **Prova:** log do run 46209863114, passo 'Commit com rebase-e-push': CONFLICT em 9 caminhos, um só RECUSADO (coletores_painel.json)
- **Correção:** #2205 (+6 linhas): entrada em `LOGS_QUE_SO_CRESCEM` com a chave `tentativas`, unida por multiconjunto pela base comum.
- **Caso de teste:** `scripts/unir_conflito_de_rodada.py --autoteste: painel dos coletores: tentativas dos dois lados somam pela base`

## F106 · Atraso de uma UF come o prazo do canal 2 e o recente das outras não é lido

- **Noite:** 2026-11-26→2026-11-27
- **Sintoma:** Diário do DF sem edição lida desde 18/11 (Issue "Leitura parada", 29/11); AL, CE, PB, PE, RJ, RN, RS e SC sem tentativa desde 22/11.
- **Causa:** A recuperação lia o atraso inteiro de cada UF (até 400 datas desde 29/06) antes de passar à seguinte; MS releu 103 edições e RO 46, e o prazo de 80 min acabou antes do DF.
- **Prova:** run 45921002386 (DOE incremental, 27/11): `MS: 103 edição(ões) lida(s)`, `RO: interrompido pelo prazo do elo`; DF ausente da saída
- **Correção:** coletar_edicoes_doe.passadas_da_recuperacao: primeira passada com os últimos 14 dias de toda UF, segunda com o atraso.
- **Caso de teste:** `coletar_edicoes_doe.py --autoteste (caso "recuperação: o recente de toda UF antes do atraso de qualquer uma")`

## F107 · Relógio da nuvem mudo 13 h sem alarme; a noite abriu com 29 min de atraso

- **Noite:** 2026-11-29→2026-11-30
- **Sintoma:** `relogio.yml` sem run de 29/11 12:08 a 30/11 02:08 UTC; o cron do despachante teve vão de 6 h (19:07→01:28) e a checagem pré-noite das 22:53 só rodou às 03:46, com o relógio já de volta.
- **Causa:** `relogio_silencioso` existia com autoteste e sem chamador: nenhum observador transformava o silêncio do relógio em aviso. O silêncio coincidiu com a cota da conta (rotinas com USAGE_LIMIT_REACHED de 13:33 a 20:43 de 29/11).
- **Prova:** Central, abertura da noite 29→30/11 (robo-registro LOTES); list_triggers 30/11: "Relógio do MARÉ" ativa, último run 05:08 SUCCEEDED; B2, B3, Redução e caixa falharam por USAGE_LIMIT_REACHED em 29/11
- **Correção:** despachar_temporizadores.vigiar_relogio: o despacho que não vem do relógio abre a Issue "Relógio da nuvem silencioso" pelo `avisos.py` e a fecha no primeiro tique; `abrir_issue` passa a usar `avisos.avisar`.
- **Caso de teste:** `scripts/despachar_temporizadores.py --autoteste: F107: o despacho dos outros observadores vigia o silêncio do relógio`

## F108 · PR de dado da válvula conflita com a publicação em `docs/MANIFEST_SHA256.txt`

- **Noite:** 2026-11-30 (dia, válvula)
- **Sintoma:** #2244 (válvula `a3-n2-s22-sp2`) precisou de quatro merges da `main` no ramo; a cada publicação o PR voltava a conflitar no manifesto.
- **Causa:** A válvula comitava o manifesto regenerado no ramo; ele é selo do publicador (D1/D7) e muda a cada publicação, e o merge do GitHub não usa o resolvedor.
- **Prova:** robo-registro LOTES 30/11, bloco "Janela A3 19:0x": SP2 com quatro uniões, conflito no manifesto e no log; arquivos do #2244 incluem `docs/MANIFEST_SHA256.txt`
- **Correção:** `_coletor.yml`: em `coleta-dia/*` o manifesto volta a `HEAD` no commit e depois da regeneração do A2-09 (`SELO`); o Portões do PR já tolera o selo ausente (`selo_da_main.py`).
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_valvula_nao_comita_o_log`

## F109 · Checagem pré-noite vermelha por ensaio real ainda em curso

- **Noite:** 2026-11-30→2026-12-01
- **Sintoma:** Checagem 46529954137 (22:43 UTC) reprovou "ensaio real do dia verde" com "último: em curso em 21:43"; o ensaio 46519512037 (21:42) já estava verde e o em curso (46519733584) terminou verde às 23:13.
- **Causa:** `coletar_fatos` lia só o último run do ensaio real (`--limit 1`); run na fila do grupo `ensaio-real-da-noite` (sem conclusão) virava vermelho.
- **Prova:** run 46529954137, job conferir, passo "As seis perguntas"; runs de ensaio_real_da_noite.yml de 30/11: 46519512037 success 22:29, 46519733584 success 23:13
- **Correção:** #2272 (`checagem_pre_noite.coletar_fatos`): julga-se o último run concluído; ensaio em curso sem concluído do dia é aviso, não vermelho; concluído vermelho do dia reprova mesmo com outro em curso.
- **Caso de teste:** `scripts/checagem_pre_noite.py --autoteste: ensaio em curso, sem concluído de hoje, é aviso e não vermelho (30/11)`

## F110 · `main` vermelha depois do elo de desfechos, até a publicação seguinte

- **Noite:** 2026-11-30→2026-12-01
- **Sintoma:** Portões no push de faf9c159 (01/12 08:08) e f3e0675f (29/11 07:50) reprovaram o cartão de SRAG da Saúde (valor e datas da semana consolidada) e `verificar_runtime_saude.js`; ficaram vermelhos até a publicação seguinte.
- **Causa:** O elo de desfechos comita `data/saude_desfechos/srag.json` com semana nova e não regera `topo_saude.json`; só o `publicar_dados.yml` rodava `gerar_topo_das_paginas.py` e `gerar_financiamento_semana.py`, fora da cadeia `verificar_derivados.sh` que o elo roda. O topo inteiro media o relógio real e não cabia na cadeia.
- **Prova:** Portões no push de faf9c159 e f3e0675f; topo de faf9c159 regerado localmente: vermelho → verde
- **Correção:** #2279 (A2): `gerar_topo_das_paginas.py --saude` grava só o topo da Saúde pelo corte. #2283 (A1): `--saude` e `gerar_financiamento_semana.py` entram na cadeia e em `REGENERAVEIS`; o topo da Defesa civil segue só no publicador (relógio real de 24 h).
- **Caso de teste:** `scripts/ensaio_da_noite.py::ensaio_derivado_do_publicador_na_cadeia`

## F111 · Buscador 2 repete no mesmo run a pista que caiu na rede: 2.000 URLs gastas em duas pistas, efeito zero

- **Noite:** 2026-12-01 (válvula buscador2-sem-titulo-2, run 46738054408)
- **Sintoma:** A 2.ª tranche sem título (20:28→22:07 UTC, 1.000 iterações) registrou 2.000 seguidas, 0 fechadas, 0 candidatos, 0 novas; todas com vias {'falha_de_rede': 2}. O efeito publicado (PR #2289) mostrou 3 pistas alteradas.
- **Causa:** `seguir()` devolve à fila a pista cuja busca caiu na rede (`falha_de_rede`), e o laço `while` de `seguir_pistas.py --reprocessar` seleciona de novo as duas de maior prioridade a cada iteração, sem memória da rodada; o orçamento (`--limite`) descontava 2 por iteração e o laço só parava quando `rede == 0`.
- **Prova:** log do job 142967385181 (run 46738054408): 1.000 linhas de resumo, 2.000 seguidas, 0 fechadas, vias {'falha_de_rede': 2} em todas; pistas_imprensa.json por agregação: 68 pistas com URLError, 288 com MuroDeRobo (recusa, não retentada), 74 HTTPError
- **Correção:** `seguir()` recebe `ja_tentadas` e registra `tentadas_ids`; o laço de `--reprocessar` acumula as tentadas da rodada e para quando nenhuma pista é seguida (`seguidas == 0`), não quando não há rede. Teste `queda de rede não se repete no mesmo run (laço de 01/12)`.
- **Caso de teste:** `seguir_pistas.py --autoteste: t_rodada_nao_repete_pista_que_caiu_na_rede`

## F112 · Motor de busca mudo fechou 455 pistas como "sem resposta em três noites"

- **Noite:** 2026-12-03 (válvula buscador2-reprocessa-fila, run 47105535049)
- **Sintoma:** A válvula de 2.000 URLs (13:31 UTC) fechou 455 pistas com o motivo "motor de busca sem resposta em três noites (B10)" (388 delas já recusadas pelo juiz: o status mudou, e o motivo do juiz segue em status_anterior). O SearXNG devolveu 0 resultado nas buscas no veículo da rodada (log: "resultados 0"), e nenhum redirecionamento do Google News foi resolvido.
- **Causa:** `seguir()` contava cada busca vazia como tentativa do B10: com o motor mudo, três rodadas bastavam para fechar. Não se distinguia "motor sem resposta" de "busca sem resultado".
- **Prova:** l; o; g;  ; d; o;  ; r; u; n;  ; 4; 7; 1; 0; 5; 5; 3; 5; 0; 4; 9; :;  ; "; 3; 0; 0;  ; b; u; s; c; a; (; s; );  ; n; o;  ; v; e; í; c; u; l; o;  ; (; r; e; s; u; l; t; a; d; o; s;  ; 0;  ; .; .; .; ); ";  ; e;  ; "; 2; 0; 0;  ; f; e; c; h; a; d; a; (; s; );  ; {; '; m; o; t; o; r;  ; d; e;  ; b; u; s; c; a;  ; s; e; m;  ; r; e; s; p; o; s; t; a;  ; e; m;  ; t; r; ê; s;  ; n; o; i; t; e; s; '; :;  ; 2; 0; 0; }; "; ;;  ; a; g; r; e; g; a; ç; ã; o;  ; d; o;  ; r; a; m; o;  ; c; o; l; e; t; a; -; d; i; a; /; 2; 0; 2; 6; -; 1; 2; -; 0; 3; -; b; u; s; c; a; d; o; r; 2; -; r; e; p; r; o; c; e; s; s; a; -; f; i; l; a; :;  ; 4; 5; 5;  ; f; e; c; h; a; d; a; s; ,;  ; 4;  ; p; i; s; t; a; s;  ; n; o; v; a; s; ,;  ; 0;  ; u; r; l; _; f; i; n; a; l;  ; r; e; s; o; l; v; i; d; a; .
- **Correção:** `seguir()` deixa a pista sem resposta do motor para o fim da rodada; só conta tentativa B10 se o motor devolveu algum resultado na rodada; motor mudo na rodada inteira volta amanhã, sem contar e sem fechar. Os dados desse run não entram na main.
- **Caso de teste:** `seguir_pistas.py --autoteste: B2: motor mudo não fecha a pista: volta com data (B10)`
