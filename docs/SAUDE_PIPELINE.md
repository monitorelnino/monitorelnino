# Saúde do pipeline

Gerado por `scripts/gerar_saude_pipeline.py` a partir de `data/saude_pipeline.json`, que os
jobs escrevem com `scripts/saude_pipeline.py --rodar`. Item 2 do handover de desacoplamento
(27/09/2026). **Arquivo derivado: não se edita à mão.**

Duas classes, e a diferença importa. **Essencial** (`recalcular_mare.py`, `gerar_*.py`): se
erra, o site publica um estado que não corresponde ao dado — reprova o portão. **Coletor**:
fonte fora do ar é rotina, e uma falha isolada não é defeito do pipeline; erro em duas
rodadas seguidas vira alerta, porque aí não é a fonte, é o coletor.

Janela: 2026-11-27 a 2026-12-04 (1371 execução(ões) registrada(s), 7 dias de histórico).

## Alertas

- coletar_diarios_piaui.py: erro em 3 rodadas seguidas — interrompido pelo prazo do elo
- coletar_saude_estadual.py: erro em 3 rodadas seguidas — interrompido pelo prazo do elo
- julgar_saude.py: erro em 2 rodadas seguidas — interrompido pelo prazo do elo
- monitorar_imprensa_regional.py: erro em 3 rodadas seguidas — interrompido pelo prazo do elo
- verificar_links.py: erro em 3 rodadas seguidas — erro: https://xanxere.sc.gov.br/uploads/sites/92/2025/05/PLANO-DE-CONTINGENCIA-XXE.pdf

## Cobertura em 15 dias

cobertura 15d: 4959/5571 com verificação real até 2026-12-04 · por canal: web 188 · QD 527 · consorciado 1807 · DOE 4713

## Última execução de cada script

| script | papel | última execução | duração | itens | status | erro |
|---|---|---|---|---:|---|---|
| `gerar_contadores_financiamento.py` | essencial | 2026-11-29 07:19 | 1 s | — | ok | — |
| `gerar_dados_abertos.py` | essencial | 2026-11-29 07:17 | 0 s | — | ok | — |
| `gerar_feeds.py` | essencial | 2026-11-29 07:17 | 1 s | — | ok | — |
| `gerar_monitor_saude.py` | essencial | 2026-11-29 07:19 | 1 s | — | ok | — |
| `gerar_mortalidade_comparada.py` | essencial | 2026-12-03 08:57 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `gerar_painel.py` | essencial | 2026-11-29 07:17 | 0 s | — | ok | — |
| `gerar_prioritarios.py` | essencial | 2026-11-29 07:19 | 0 s | — | ok | — |
| `gerar_resposta.py` | essencial | 2026-11-29 07:19 | 1 s | — | ok | — |
| `gerar_saude_municipio.py` | essencial | 2026-12-03 01:43 | 1 s | — | ok | — |
| `gerar_selos.py` | essencial | 2026-11-29 07:17 | 1 s | — | ok | — |
| `recalcular_mare.py` | essencial | 2026-12-04 04:18 | 5 s | — | ok | — |
| `analisar_decretos.py` | coletor | 2026-11-29 06:39 | 723 s | — | ok | — |
| `aplicar_promocoes_do_juiz.py` | coletor | 2026-12-03 02:29 | 2 s | 0 | ok | — |
| `atualizar.py` | coletor | 2026-11-29 04:42 | 9450 s | 150 | ok | — |
| `atualizar_boletins.py` | coletor | 2026-11-29 04:42 | 11 s | — | ok | — |
| `atualizar_instrumentos_estaduais.py` | coletor | 2026-11-29 06:29 | 84 s | — | **erro** | código de saída 1 |
| `atualizar_populacao.py` | coletor | 2026-11-29 03:27 | 0 s | — | ok | — |
| `atualizar_recursos.py` | coletor | 2026-11-29 06:39 | 2 s | — | **erro** | código de saída 1 |
| `atualizar_transferencias.py` | coletor | 2026-11-29 06:51 | 1539 s | — | ok | — |
| `bash scripts/verificar_derivados.sh --idempotencia` | coletor | 2026-11-29 07:18 | 77 s | — | ok | — |
| `buscar_financiamento_preventivo.py` | coletor | 2026-12-03 02:47 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `buscar_protocolo_calor.py` | coletor | 2026-12-03 07:35 | 2 s | — | ok | — |
| `classificar_planos_municipais.py` | coletor | 2026-11-28 01:19 | 1 s | — | ok | — |
| `classificar_saude_no_plano.py` | coletor | 2026-12-03 01:43 | 1 s | — | ok | — |
| `coletar_alertas_saude.py` | coletor | 2026-12-03 01:42 | 31 s | — | ok | — |
| `coletar_arboviroses_sinan.py` | coletor | 2026-12-03 01:41 | 58 s | — | ok | — |
| `coletar_boletim_df_arboviroses.py` | coletor | 2026-11-30 01:51 | 144 s | — | ok | — |
| `coletar_boletim_ms_dengue.py` | coletor | 2026-11-30 01:51 | 19 s | — | ok | — |
| `coletar_boletim_pb_arboviroses.py` | coletor | 2026-11-30 01:54 | 46 s | — | ok | — |
| `coletar_boletim_pe_arboviroses.py` | coletor | 2026-11-30 01:54 | 9 s | — | ok | — |
| `coletar_cadastro_prioritarios.py` | coletor | 2026-11-28 01:13 | 70 s | — | **erro** | X nt1_2025: URLError: <urlopen error www.gov.br sem resposta nesta rodada> — nada foi gravado |
| `coletar_cobertura_qd.py` | coletor | 2026-11-28 01:19 | 3410 s | — | ok | — |
| `coletar_datasus_dbc.py` | coletor | 2026-12-03 08:57 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `coletar_dda.py` | coletor | 2026-12-03 01:40 | 58 s | — | ok | — |
| `coletar_declarado_nacional.py` | coletor | 2026-11-29 04:44 | 73 s | — | ok | — |
| `coletar_desfechos_saude.py` | coletor | 2026-12-03 01:32 | 492 s | — | ok | — |
| `coletar_diarios_agape.py` | coletor | 2026-12-04 03:06 | 44 s | — | ok | — |
| `coletar_diarios_amunes.py` | coletor | 2026-12-04 03:05 | 20 s | — | ok | — |
| `coletar_diarios_consorciados.py` | coletor | 2026-12-04 01:35 | 5103 s | 280 | ok | — |
| `coletar_diarios_dioenet.py` | coletor | 2026-12-04 03:07 | 232 s | — | ok | — |
| `coletar_diarios_dosp.py` | coletor | 2026-12-04 03:00 | 280 s | — | ok | — |
| `coletar_diarios_famem.py` | coletor | 2026-12-04 03:07 | 8 s | — | ok | — |
| `coletar_diarios_io.py` | coletor | 2026-12-04 03:05 | 72 s | — | ok | — |
| `coletar_diarios_municipais.py` | coletor | 2026-12-03 01:35 | 2 s | 0 | ok | — |
| `coletar_diarios_piaui.py` | coletor | 2026-12-04 03:11 | 1201 s | — | **erro** (3 seguidas) | interrompido pelo prazo do elo |
| `coletar_doe.py` | coletor | 2026-12-04 03:31 | 2463 s | — | ok | — |
| `coletar_edicoes_doe.py` | coletor | 2026-12-03 02:05 | 2977 s | — | ok | — |
| `coletar_espin.py` | coletor | 2026-12-03 02:55 | 5 s | — | ok | — |
| `coletar_execucao_mps.py` | coletor | 2026-11-29 06:28 | 20 s | — | ok | — |
| `coletar_financiamento.py` | coletor | 2026-11-29 06:28 | 1 s | — | ok | — |
| `coletar_mapbiomas.py` | coletor | 2026-11-30 01:14 | 1 s | — | ok | — |
| `coletar_normais_inmet.py` | coletor | 2026-11-28 01:14 | 14 s | — | ok | — |
| `coletar_obitos.py` | coletor | 2026-12-03 08:57 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `coletar_obitos_registro_civil.py` | coletor | 2026-12-03 01:42 | 40 s | — | ok | — |
| `coletar_pab_brasil.py` | coletor | 2026-11-28 01:14 | 64 s | — | ok | — |
| `coletar_planos_arboviroses.py` | coletor | 2026-12-03 08:57 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `coletar_prioritarios_mma.py` | coletor | 2026-11-28 01:14 | 5 s | — | **erro** | urllib.error.HTTPError: HTTP Error 404: Not Found |
| `coletar_projecao_cil.py` | coletor | 2026-12-03 08:57 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `coletar_recursos_resposta.py` | coletor | 2026-12-04 04:13 | 8 s | — | ok | — |
| `coletar_s2id.py` | coletor | 2026-12-04 04:12 | 25 s | — | ok | — |
| `coletar_saude.py` | coletor | 2026-12-03 01:22 | 106 s | — | ok | — |
| `coletar_saude_estadual.py` | coletor | 2026-12-03 05:05 | 361 s | — | **erro** (3 seguidas) | interrompido pelo prazo do elo |
| `coletar_semiarido_sudene.py` | coletor | 2026-11-28 01:14 | 3 s | — | ok | — |
| `coletar_sg_esus.py` | coletor | 2026-12-03 02:05 | 9 s | — | ok | — |
| `coletar_siconfi_182.py` | coletor | 2026-11-29 06:28 | 1 s | — | ok | — |
| `coletar_sih.py` | coletor | 2026-12-03 08:57 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `coletar_sim.py` | coletor | 2026-12-03 08:57 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `coletar_sinais_risco.py` | coletor | 2026-12-03 01:21 | 97 s | — | ok | — |
| `coletar_sisab.py` | coletor | 2026-12-03 08:57 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `coletar_srag_gripe.py` | coletor | 2026-11-29 06:26 | 144 s | — | ok | — |
| `coletar_srag_sivep.py` | coletor | 2026-12-03 02:04 | 35 s | — | ok | — |
| `coletar_transferegov.py` | coletor | 2026-11-29 06:28 | 2 s | — | ok | — |
| `coletar_transferencias_municipais.py` | coletor | 2026-12-03 01:23 | 61 s | — | ok | — |
| `conferir_emergencias_estaduais.py` | coletor | 2026-12-03 01:24 | 1 s | — | ok | — |
| `consultar_querido_diario.py` | coletor | 2026-12-03 01:23 | 728 s | — | **erro** | portas tentadas: api.queridodiario.org.br: HTTPError HTTP Error 520: <none> \| queridodiario.ok.org.br: TimeoutError The |
| `descobrir_dominios.py` | coletor | 2026-11-29 02:16 | 4109 s | — | **erro** | interrompido pelo prazo do elo |
| `descobrir_planos.py` | coletor | 2026-12-03 02:47 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `desfechos_sus.py` | coletor | 2026-12-03 08:57 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `detectar_marcos_federais.py` | coletor | 2026-12-03 02:47 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `julgar_e_aplicar_descobertas.py` | coletor | 2026-12-03 08:58 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `julgar_filas.py` | coletor | 2026-12-03 02:05 | 1430 s | — | ok | — |
| `julgar_saude.py` | coletor | 2026-12-03 04:12 | 1320 s | — | **erro** (2 seguidas) | interrompido pelo prazo do elo |
| `julgar_saude_municipal.py` | coletor | 2026-12-03 08:57 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `ler_planos_arboviroses.py` | coletor | 2026-12-03 08:57 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `monitorar_atos_resposta.py` | coletor | 2026-12-03 02:47 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `monitorar_busca_web.py` | coletor | 2026-12-03 02:47 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `monitorar_imprensa_regional.py` | coletor | 2026-12-03 02:05 | 2505 s | 20038 | **erro** (3 seguidas) | interrompido pelo prazo do elo |
| `monitorar_imprensa_saude.py` | coletor | 2026-12-03 02:47 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `monitorar_politica_por_inteiro.py` | coletor | 2026-12-03 02:47 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `monitorar_sinais_federais.py` | coletor | 2026-12-03 02:47 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `node scripts/verificar_acessibilidade.js` | coletor | 2026-11-29 07:18 | 2 s | — | ok | — |
| `node scripts/verificar_estrutura.js` | coletor | 2026-11-29 07:17 | 3 s | — | ok | — |
| `node scripts/verificar_runtime.js` | coletor | 2026-11-29 07:17 | 5 s | — | ok | — |
| `node scripts/verificar_runtime_financiamento.js` | coletor | 2026-11-29 07:18 | 6 s | — | ok | — |
| `node scripts/verificar_runtime_mapas.js` | coletor | 2026-11-29 07:17 | 3 s | — | ok | — |
| `node scripts/verificar_runtime_saude.js` | coletor | 2026-11-29 07:18 | 3 s | — | ok | — |
| `node scripts/verificar_runtime_sinais.js` | coletor | 2026-11-29 07:18 | 2 s | — | ok | — |
| `node scripts/verificar_texto_publico.js` | coletor | 2026-11-29 07:18 | 26 s | — | ok | — |
| `preencher_fallback_estatico.py` | coletor | 2026-11-29 07:19 | 1 s | — | ok | — |
| `preservar_evidencias.py` | coletor | 2026-12-03 08:16 | 2 s | — | ok | — |
| `processar_contribuicoes.py` | coletor | 2026-12-03 08:58 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `reconferir_instrumentos_federais.py` | coletor | 2026-12-03 08:57 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `revisar_pistas.py` | coletor | 2026-12-03 08:58 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `scripts/amostra_auditoria_semanal.py` | coletor | 2026-12-03 08:58 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `scripts/busca_dirigida_do_ato.py` | coletor | 2026-12-03 02:47 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `scripts/corrigir_atribuicao_por_dominio.py` | coletor | 2026-12-03 08:58 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `scripts/fechar_saude.py` | coletor | 2026-12-03 05:16 | 1 s | — | ok | — |
| `scripts/ponte_brasil.py` | coletor | 2026-12-03 08:58 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `scripts/preservar_textos_integrais.py` | coletor | 2026-12-03 08:16 | 2 s | — | ok | — |
| `scripts/proveniencia_estadual.py` | coletor | 2026-12-03 02:55 | 1 s | — | ok | — |
| `scripts/reavaliar_fontes_suspensas.py` | coletor | 2026-12-03 08:03 | 860 s | — | ok | — |
| `scripts/sondar_boletim_infogripe.py` | coletor | 2026-11-28 01:15 | 98 s | — | ok | — |
| `scripts/sondar_credenciais.py` | coletor | 2026-12-03 01:24 | 1 s | — | ok | — |
| `scripts/triar_fila.py` | coletor | 2026-12-03 02:05 | 2 s | — | ok | — |
| `scripts/verificar_esquema_de_pista.py` | coletor | 2026-12-03 02:29 | 2 s | — | ok | — |
| `scripts/verificar_funil.py` | coletor | 2026-11-29 03:34 | 0 s | — | ok | — |
| `scripts/verificar_leituras_paradas.py` | coletor | 2026-12-03 02:29 | 3 s | — | ok | — |
| `seguir_pistas.py` | coletor | 2026-12-03 02:47 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `sondar_repositorios_estaduais.py` | coletor | 2026-12-03 02:04 | 0 s | — | ok | — |
| `triar_confianca_pistas.py` | coletor | 2026-12-03 02:47 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `verificar_consistencia.py` | coletor | 2026-11-29 07:17 | 9 s | — | ok | — |
| `verificar_contribuicoes.py` | coletor | 2026-11-29 06:29 | 1 s | — | ok | — |
| `verificar_evidencias.py` | coletor | 2026-11-29 07:17 | 7 s | — | ok | — |
| `verificar_financiamento.py` | coletor | 2026-11-29 07:17 | 1 s | — | ok | — |
| `verificar_links.py` | coletor | 2026-12-03 07:50 | 468 s | — | **erro** (3 seguidas) | erro: https://xanxere.sc.gov.br/uploads/sites/92/2025/05/PLANO-DE-CONTINGENCIA-XXE.pdf |
| `verificar_painel.py` | coletor | 2026-11-29 07:17 | 0 s | — | ok | — |
| `verificar_pista_imprensa.py` | coletor | 2026-12-03 02:47 | 0 s | — | pulado | prazo do elo esgotado antes de começar |
| `verificar_saude.py` | coletor | 2026-11-29 07:17 | 0 s | — | ok | — |
| `verificar_sinais.py` | coletor | 2026-11-29 07:17 | 0 s | — | ok | — |
| `verificar_vigencia.py` | coletor | 2026-11-29 06:39 | 1 s | — | ok | — |
