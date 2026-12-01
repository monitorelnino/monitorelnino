# CODEMAP · o que cada arquivo afeta

**Gerado por `scripts/gerar_codemap.py` — não editar à mão.** O portão de frescor reprova se ele estiver desatualizado.

Serve a uma pergunta só: **por onde começar a ler** quando um pedido chega. Antes de explorar o repositório, consulte esta tabela e leia apenas o que ela lista para o que a tarefa toca.

**O que ele não é:** análise de dependência completa. Não segue `import` transitivo nem chamada dinâmica — é um índice de primeira ordem, tirado dos `fetch(...)`, dos `gravar(...)` e das listas de páginas dos portões. Para "por onde começo", basta; para "nada mais pode ser afetado", quem responde é o portão de runtime.

**Regra de página: contrato + componentes** (editoria, 02/10/2026). A forma de uma página não vive no HTML: vive em `layout/contratos/<pagina>.json`, que declara seções, ordem, cartões, grades e texto proibido. O HTML e o JavaScript se conformam ao contrato, e `scripts/verificar_conformidade.py` reprova a divergência — nenhum PR de página com contrato é mesclado com ele vermelho. Cartão de número é `.cartao-numero` em `.grade-numeros--3`; figura é `.cartao-mapa` em `.grade-figuras--3`; nada de ajuste de pixel por cartão.

Atualizado em 01/12/2026.

**A coluna `importado por`** (05/10/2026) diz quantos arquivos do repositório importam aquele — é a resposta curta para "o que a minha mudança alcança". Ela não substitui o portão de runtime, mas evita a surpresa: `coletores_base.py` tem 169 importadores, e os dois acidentes de isolamento de 02 e 05/10 custaram 907 atos e seis execuções de log por mexer ali sem ver esse número.

| arquivo | telas que afeta | dados que usa | portões que o cobrem | importado por | toca o índice? |
|---|---|---|---|---|---|
| `defesa-civil.html` | defesa-civil.html | `alertas/vigentes.json`, `emergencias_estaduais.json`, `meta.json`, `resposta/municipios_decretados.json`, `resposta/por_uf.json`, `resposta/topo_defesa_civil.json` (+2) | `verificar_acessibilidade.js`, `verificar_estrutura.js`, `verificar_publicado_navegador.js` | — | não |
| `financiamento.html` | financiamento.html | `financiamento/compromissos_federais.json`, `financiamento/mps_2026.json`, `financiamento/municipios/despesa_182.json`, `financiamento/municipios/fns_municipios_2026.json`, `financiamento/municipios/transferencias_uniao.json`, `financiamento/semana.json` (+6) | `verificar_acessibilidade.js`, `verificar_estrutura.js`, `verificar_publicado_navegador.js`, `verificar_regras_de_dado.py` | — | não |
| `imprensa.html` | imprensa.html | `imprensa/semana.json`, `resposta/por_uf.json` | `verificar_acessibilidade.js`, `verificar_estrutura.js` | — | não |
| `index.html` | index.html | `atos_resposta.json`, `chuvas.json`, `cobertura_declarada_uf.json`, `cobertura_qd.json`, `consist.json`, `contatos_uf.json` (+25) | `verificar_acessibilidade.js`, `verificar_estrutura.js`, `verificar_publicado_navegador.js` | — | não |
| `indice-de-conteudo.html` | indice-de-conteudo.html | — | — | — | não |
| `monitor-de-riscos.html` | monitor-de-riscos.html | `2019.json`, `2020.json`, `2021.json`, `2022.json`, `2023.json`, `2025.json` (+89) | `verificar_acessibilidade.js`, `verificar_estrutura.js` | — | não |
| `mudancas.html` | mudancas.html | `meta.json`, `saude_pipeline.json`, `verificacao_resumo.json` | — | — | não |
| `prefeituras.html` | prefeituras.html | `enquadramento_card.json`, `financiamento/municipios/despesa_182.json`, `financiamento/municipios/fns_municipios_2026.json`, `financiamento/municipios/transferencias_uniao.json`, `geo_uf.json`, `meta.json` (+5) | `verificar_acessibilidade.js`, `verificar_estrutura.js`, `verificar_publicado_navegador.js`, `verificar_regras_de_dado.py` | — | não |
| `proteja-se.html` | proteja-se.html | `contatos_uf.json`, `geo_uf.json`, `meta.json`, `municipios_ibge_referencia.json`, `orientacoes_oficiais.json`, `saude_pipeline.json` (+1) | `verificar_acessibilidade.js`, `verificar_estrutura.js` | — | não |
| `saude.html` | saude.html | `AC.json`, `AL.json`, `AM.json`, `AP.json`, `BA.json`, `CE.json` (+106) | `verificar_acessibilidade.js`, `verificar_estrutura.js`, `verificar_publicado_navegador.js` | — | não |
| `assets/catalogo.js` | defesa-civil.html, financiamento.html, imprensa.html, index.html, monitor-de-riscos.html, prefeituras.html, proteja-se.html, saude.html | — | `verificar_acessibilidade.js`, `verificar_estrutura.js`, `verificar_publicado_navegador.js`, `verificar_regras_de_dado.py` | — | não |
| `assets/colunas.js` | defesa-civil.html, financiamento.html, imprensa.html, index.html, monitor-de-riscos.html, mudancas.html, prefeituras.html, proteja-se.html, saude.html | — | `verificar_acessibilidade.js`, `verificar_estrutura.js`, `verificar_publicado_navegador.js`, `verificar_regras_de_dado.py` | — | não |
| `assets/js/consulta-municipio.js` | defesa-civil.html, financiamento.html, index.html, monitor-de-riscos.html, prefeituras.html, proteja-se.html, saude.html | — | `verificar_acessibilidade.js`, `verificar_estrutura.js`, `verificar_publicado_navegador.js`, `verificar_regras_de_dado.py` | — | não |
| `assets/js/defesa-civil.js` | defesa-civil.html | `alertas/vigentes.json`, `emergencias_estaduais.json`, `meta.json`, `resposta/municipios_decretados.json`, `resposta/por_uf.json`, `resposta/topo_defesa_civil.json` | `verificar_acessibilidade.js`, `verificar_estrutura.js`, `verificar_publicado_navegador.js` | — | não |
| `assets/js/financiamento.js` | financiamento.html | `financiamento/compromissos_federais.json`, `financiamento/mps_2026.json`, `financiamento/municipios/despesa_182.json`, `financiamento/municipios/fns_municipios_2026.json`, `financiamento/municipios/transferencias_uniao.json`, `financiamento/semana.json` (+3) | `verificar_acessibilidade.js`, `verificar_estrutura.js`, `verificar_publicado_navegador.js`, `verificar_regras_de_dado.py` | — | não |
| `assets/js/grade-estados.js` | index.html, saude.html | — | `verificar_acessibilidade.js`, `verificar_estrutura.js`, `verificar_publicado_navegador.js` | — | não |
| `assets/js/imprensa.js` | imprensa.html | `imprensa/semana.json`, `resposta/por_uf.json` | `verificar_acessibilidade.js`, `verificar_estrutura.js` | — | não |
| `assets/js/index.js` | index.html | `atos_resposta.json`, `chuvas.json`, `cobertura_declarada_uf.json`, `cobertura_qd.json`, `consist.json`, `contatos_uf.json` (+24) | `verificar_acessibilidade.js`, `verificar_estrutura.js`, `verificar_publicado_navegador.js` | — | não |
| `assets/mapas.js` | defesa-civil.html, financiamento.html, imprensa.html, index.html, monitor-de-riscos.html, mudancas.html, prefeituras.html, proteja-se.html, saude.html | — | `verificar_acessibilidade.js`, `verificar_estrutura.js`, `verificar_publicado_navegador.js`, `verificar_regras_de_dado.py` | — | não |
| `assets/js/monitor-de-riscos.js` | monitor-de-riscos.html | `2019.json`, `2020.json`, `2021.json`, `2022.json`, `2023.json`, `2025.json` (+72) | `verificar_acessibilidade.js`, `verificar_estrutura.js` | — | não |
| `assets/js/prefeituras.js` | prefeituras.html | `enquadramento_card.json`, `financiamento/municipios/despesa_182.json`, `financiamento/municipios/fns_municipios_2026.json`, `financiamento/municipios/transferencias_uniao.json`, `geo_uf.json`, `meta.json` (+3) | `verificar_acessibilidade.js`, `verificar_estrutura.js`, `verificar_publicado_navegador.js`, `verificar_regras_de_dado.py` | — | não |
| `assets/js/proteja-se.js` | proteja-se.html | `contatos_uf.json`, `geo_uf.json`, `municipios_ibge_referencia.json`, `orientacoes_oficiais.json` | `verificar_acessibilidade.js`, `verificar_estrutura.js` | — | não |
| `assets/js/proveniencia.js` | monitor-de-riscos.html, saude.html | `AC.json`, `AL.json`, `AM.json`, `AP.json`, `BA.json`, `CE.json` (+36) | `verificar_acessibilidade.js`, `verificar_estrutura.js`, `verificar_publicado_navegador.js` | — | não |
| `assets/js/rodape.js` | defesa-civil.html, financiamento.html, index.html, monitor-de-riscos.html, mudancas.html, prefeituras.html, proteja-se.html, saude.html | `meta.json`, `saude_pipeline.json`, `verificacao_resumo.json` | `verificar_acessibilidade.js`, `verificar_estrutura.js`, `verificar_publicado_navegador.js`, `verificar_regras_de_dado.py` | — | não |
| `assets/js/saude.js` | saude.html | `AC.json`, `AL.json`, `AM.json`, `AP.json`, `BA.json`, `CE.json` (+90) | `verificar_acessibilidade.js`, `verificar_estrutura.js`, `verificar_publicado_navegador.js` | — | não |
| `assets/semana.js` | proteja-se.html, saude.html | — | `verificar_acessibilidade.js`, `verificar_estrutura.js`, `verificar_publicado_navegador.js` | — | não |
| `analisar_decretos.py` | — | — | — | — | não |
| `analise_sensibilidade.py` | — | — | — | 2 | não |
| `aplicar_c10_imprensa.py` | — | — | — | — | não |
| `aplicar_promocoes_do_juiz.py` | — | — | — | 4 | SIM |
| `aplicar_revisao.py` | — | — | — | — | não |
| `atualizar.py` | — | — | — | — | não |
| `atualizar_boletins.py` | — | — | — | — | não |
| `atualizar_instrumentos_estaduais.py` | — | — | — | 6 | não |
| `atualizar_populacao.py` | — | `populacao_censo2022.json` | — | — | não |
| `atualizar_recursos.py` | — | `financiamento/por_uf.json`, `recursos_uf.json` | — | — | não |
| `atualizar_transferencias.py` | — | `transferencias_api_raw.json`, `transferencias_revisar.json` | — | — | não |
| `buscador2.py` | — | — | — | 5 | não |
| `buscar_financiamento_preventivo.py` | — | `financiamento_uf.json` | — | — | não |
| `buscar_planos_arboviroses_web.py` | — | — | — | — | não |
| `buscar_planos_fontes_abertas.py` | — | — | — | 2 | não |
| `buscar_protocolo_calor.py` | — | `saude_desfechos/busca_protocolo_calor.json` | — | — | não |
| `classificador_natureza.py` | — | — | — | 4 | não |
| `classificar_pista_civil.py` | — | `pistas_imprensa.json` | — | 5 | não |
| `classificar_planos_municipais.py` | — | `escada_municipal_revisar.json` | — | — | não |
| `classificar_saude_no_plano.py` | — | `saude_no_plano_auto.json`, `saude_no_plano_revisar.json` | — | — | não |
| `coletar_arboviroses_sinan.py` | — | `saude_desfechos/arboviroses_sinan_agregados.json` | — | — | não |
| `coletar_boletim_df_arboviroses.py` | — | `saude_desfechos/ses_df_arboviroses.json` | — | — | não |
| `coletar_boletim_ms_dengue.py` | — | `saude_desfechos/ses_ms_dengue.json` | — | — | não |
| `coletar_boletim_pb_arboviroses.py` | — | `saude_desfechos/ses_pb_arboviroses.json` | — | — | não |
| `coletar_boletim_pe_arboviroses.py` | — | `saude_desfechos/ses_pe_arboviroses.json` | — | — | não |
| `coletar_cadastro_prioritarios.py` | — | `cadastro_prioritarios_federal.json` | — | — | não |
| `coletar_cobertura_qd.py` | — | `cobertura_qd.json` | — | — | não |
| `coletar_datasus_dbc.py` | — | — | — | 2 | não |
| `coletar_dda.py` | — | `saude_desfechos/dda_cache.json`, `saude_desfechos/dda_serie.json`, `saude_desfechos/dda_serie_painel.json` | — | — | não |
| `coletar_declarado_nacional.py` | — | `declarado_nacional.json`, `fontes_consultadas.json`, `fontes_declarado.json` | — | — | não |
| `coletar_desfechos_saude.py` | — | — | — | 1 | não |
| `coletar_diarios_agape.py` | — | — | — | 1 | não |
| `coletar_diarios_amunes.py` | — | — | — | — | não |
| `coletar_diarios_consorciados.py` | — | `atos_resposta.json` | — | 4 | não |
| `coletar_diarios_dioenet.py` | — | — | — | — | não |
| `coletar_diarios_dosp.py` | — | — | — | 4 | não |
| `coletar_diarios_famem.py` | — | — | — | — | não |
| `coletar_diarios_io.py` | — | — | — | — | não |
| `coletar_diarios_municipais.py` | — | `atos_resposta.json`, `cobertura_qd.json` | — | 10 | não |
| `coletar_doe.py` | — | `atos_resposta.json`, `fontes_doe.json`, `{base}/apifront/portal/edicoes/edicoes_from_data/{data}.json` | — | 2 | não |
| `coletar_edicoes_doe.py` | — | `doe_ocorrencias.json` | — | 4 | não |
| `coletar_espin.py` | — | `saude_sinais.json` | — | 1 | não |
| `coletar_execucao_mps.py` | — | `financiamento/mps_2026.json` | — | — | não |
| `coletar_financiamento.py` | — | `compromissos_federais.json`, `consultas.json`, `emendas.json`, `financiamento_uf.json`, `por_uf.json`, `recursos_uf.json` (+2) | — | 1 | não |
| `coletar_fns.py` | — | `fns_2026.json` | — | 1 | não |
| `coletar_mapbiomas.py` | — | `agua_anual.json`, `fogo_colecao.json`, `fogo_monitor.json` | — | — | não |
| `coletar_normais_inmet.py` | — | `normais_capitais.json` | — | — | não |
| `coletar_obitos.py` | — | — | — | — | não |
| `coletar_obitos_registro_civil.py` | — | `saude_desfechos/obitos_registro_civil.json` | — | 1 | não |
| `coletar_orientacoes_oficiais.py` | — | `contatos_uf.json`, `orientacoes_oficiais.json` | — | — | não |
| `coletar_pab_brasil.py` | — | — | — | — | não |
| `coletar_painel_am.py` | — | `pistas_painel_am.json` | — | — | não |
| `coletar_planos_arboviroses.py` | — | `alvos_planos_arboviroses.json`, `pistas_arboviroses.json`, `planos_arboviroses.json` | — | 2 | não |
| `coletar_prioritarios_mma.py` | — | `enquadramento_federal.json` | — | — | não |
| `coletar_projecao_cil.py` | — | `saude_desfechos/projecao_cil.json` | — | — | não |
| `coletar_recursos_resposta.py` | — | `resposta/recursos_liberados.json` | — | — | não |
| `coletar_risco_base.py` | — | `catalogo.json` | — | — | não |
| `coletar_s2id.py` | — | `atos_resposta.json` | — | — | não |
| `coletar_saude.py` | — | `saude_desfechos/calor_excesso_serie.json`, `saude_federal.json`, `saude_sinais.json`, `saude_uf.json` | — | 1 | não |
| `coletar_saude_estadual.py` | — | `pistas_imprensa_saude.json`, `saude_desfechos/fontes_uf.json` | — | 2 | não |
| `coletar_semiarido_sudene.py` | — | `enquadramento_federal.json` | — | 1 | não |
| `coletar_sg_esus.py` | — | `saude_desfechos/sindrome_gripal_serie.json` | — | — | não |
| `coletar_siconfi_182.py` | — | `despesa_182.json` | — | 1 | não |
| `coletar_sih.py` | — | `saude_desfechos/sih_por_municipio.json` | — | 2 | não |
| `coletar_sim.py` | — | `saude_desfechos/sim_por_municipio.json` | — | 1 | não |
| `coletar_sinais_risco.py` | — | — | — | 2 | não |
| `coletar_sisab.py` | — | `saude_desfechos/sisab_por_municipio.json` | — | 1 | não |
| `coletar_srag_gripe.py` | — | `saude_desfechos/infogripe_diagnostico.json` | — | 3 | não |
| `coletar_srag_sivep.py` | — | `saude_desfechos/srag_municipios.json`, `saude_desfechos/srag_serie.json`, `saude_desfechos/srag_sivep_agregados.json` | — | — | não |
| `coletar_transferegov.py` | — | `financiamento/consultas.json`, `financiamento/por_uf.json`, `financiamento/programas_faf_2026.json`, `financiamento/serie_nacional.json`, `transferegov_el_nino_revisar.json` | — | — | não |
| `coletar_transferencias_municipais.py` | — | `estados.json`, `indice.json`, `monitor_saude.json`, `municipios.json`, `saude_uf.json`, `transferencias_uniao.json` | — | 1 | não |
| `coletores_base.py` | — | `atos_resposta.json`, `calendario/fontes_suspensas.json`, `estados.json`, `evidencias.json`, `fontes_consultadas.json`, `indice.json` (+8) | — | **184** | não |
| `conferir_emergencias_estaduais.py` | — | `emergencias_estaduais.json` | — | 1 | não |
| `consultar_querido_diario.py` | — | `pistas_querido_diario.json` | — | 4 | não |
| `converter_contribuicao.py` | — | — | — | — | SIM |
| `data_do_plano.py` | — | — | — | 1 | não |
| `descobrir_dominios.py` | — | `dominios_oficiais.json` | — | — | não |
| `descobrir_planos.py` | — | `s2id_busca_dirigida.json` | — | 5 | não |
| `desfechos_sus.py` | — | — | — | 7 | não |
| `detectar_marcos_federais.py` | — | `marcos_federais_saude.json`, `saude_uf.json` | — | — | não |
| `funil.py` | — | — | — | 10 | não |
| `gerar_card_municipios.py` | — | `municipios_card.json` | — | — | não |
| `gerar_cobertura_declarada.py` | — | `cobertura_declarada_uf.json` | — | — | não |
| `gerar_contadores_financiamento.py` | — | `financiamento/contadores_uf.json` | — | — | não |
| `gerar_dados_abertos.py` | — | — | — | — | não |
| `gerar_feeds.py` | — | — | — | — | não |
| `gerar_financiamento_semana.py` | — | `financiamento/semana.json` | — | — | não |
| `gerar_imprensa_semana.py` | — | `semana.json` | — | 1 | não |
| `gerar_lai.py` | — | — | — | — | não |
| `gerar_monitor_saude.py` | — | `monitor_saude.json` | — | 2 | não |
| `gerar_mortalidade_comparada.py` | — | `saude_desfechos/mortalidade_comparada.json`, `saude_desfechos/obitos.json`, `saude_desfechos/obitos_calor.json`, `saude_desfechos/projecao_cil.json` | — | — | não |
| `gerar_pacote_blog.py` | — | `financiamento/caminhos.json` | — | — | não |
| `gerar_painel.py` | — | `agregados.json`, `atos_resposta.json`, `fichas.json`, `lista.json`, `municipios.json`, `verificacao_municipal.json` | — | — | não |
| `gerar_pdf_indice.py` | — | — | — | — | não |
| `gerar_pdf_metodologia.py` | — | — | — | — | não |
| `gerar_prioritarios.py` | — | `municipios_prioritarios.json` | — | — | não |
| `gerar_resposta.py` | — | `resposta/municipios.json`, `resposta/municipios_decretados.json`, `resposta/por_uf.json`, `resposta/serie_semanal.json` | — | 1 | SIM |
| `gerar_saude_municipio.py` | — | — | — | — | não |
| `gerar_selos.py` | — | — | — | 1 | não |
| `juiz.py` | — | `promocoes_automaticas.json` | — | 9 | SIM |
| `julgar_e_aplicar_descobertas.py` | — | `atos_resposta.json`, `consist.json`, `decretos_historico_uf.json`, `estados.json`, `indice.json`, `municipios.json` (+2) | — | 10 | não |
| `julgar_filas.py` | — | `pistas_descobertas.json`, `pistas_doe.json`, `pistas_imprensa.json`, `pistas_querido_diario.json`, `promocoes_automaticas.json` | — | 6 | não |
| `julgar_saude.py` | — | `pistas_imprensa_saude.json`, `saude_uf.json` | — | 2 | não |
| `julgar_saude_municipal.py` | — | `pistas_arboviroses.json`, `planos_arboviroses.json`, `planos_arboviroses_juiz.json` | — | — | não |
| `ler_planos_arboviroses.py` | — | `planos_arboviroses.json`, `planos_arboviroses_leitura.json` | — | — | não |
| `migrar_saude_instrumentos.py` | — | — | — | 4 | não |
| `monitorar_atos_resposta.py` | — | — | — | — | não |
| `monitorar_busca_web.py` | — | `busca_web_espera.json` | — | 8 | não |
| `monitorar_imprensa_regional.py` | — | — | — | 7 | não |
| `monitorar_imprensa_saude.py` | — | — | — | — | não |
| `monitorar_politica_por_inteiro.py` | — | — | — | — | não |
| `monitorar_sinais_federais.py` | — | — | — | 1 | não |
| `motores_busca.py` | — | — | — | 5 | não |
| `pagina_completa.py` | — | — | — | 6 | não |
| `preencher_fallback_estatico.py` | — | — | — | — | não |
| `preservar_evidencias.py` | — | `estados.json`, `evidencias.json`, `municipios.json` | — | 10 | não |
| `processar_contribuicoes.py` | — | — | — | 1 | não |
| `recalcular_mare.py` | — | — | — | 7 | SIM |
| `reconferir_instrumentos_federais.py` | — | `saude_desfechos/instrumentos.json` | — | — | não |
| `revisar_pistas.py` | — | `pistas_imprensa.json` | — | — | não |
| `robustez_saude.py` | — | — | — | — | não |
| `saude_opendatasus.py` | — | — | — | 2 | não |
| `scripts/commit_do_elo.py` | — | `inventado.json`, `municipios.json`, `novo.json`, `pistas_imprensa.json`, `pistas_revisao.json`, `publicacao.json` | — | 1 | não |
| `scripts/consolidar_noite.py` | — | `focos_pontos.json`, `historico_mudancas.json`, `inventado.json`, `log_buscas.json`, `painel_da_noite.json`, `pistas_imprensa.json` (+2) | — | — | não |
| `scripts/corrigir_atribuicao_por_dominio.py` | — | `pistas_descobertas.json`, `pistas_doe.json`, `pistas_imprensa.json`, `pistas_querido_diario.json` | — | — | não |
| `scripts/deduplicar_fila_de_pistas.py` | — | `pistas_descobertas.json`, `pistas_doe.json`, `pistas_imprensa.json`, `pistas_rejeitadas.json`, `pistas_sinais.json` | — | — | não |
| `scripts/ensaio_da_noite.py` | — | `clima.json`, `derivado.json`, `outro.json` | — | — | não |
| `scripts/fechar_saude.py` | — | `saude_fechamento.json` | — | 1 | não |
| `scripts/fila_do_juiz_querido_diario.py` | — | `fila_qd_169.json` | — | — | não |
| `scripts/gerar_boletim.py` | — | `blog/boletim_mais_recente.json` | — | — | não |
| `scripts/gerar_cadencia_de_publicacao.py` | — | `cadencia_publicacao.json` | — | — | não |
| `scripts/gerar_codemap.py` | — | `a.json`, `b.json`, `c.json`, `cobertura_qd.json`, `geo_uf.json`, `indice.json` (+2) | — | — | não |
| `scripts/gerar_enquadramento_card.py` | — | `enquadramento_card.json` | — | — | não |
| `scripts/gerar_manifesto.py` | — | `painel_da_noite.json`, `saude_pipeline.json`, `transferencias_api_raw.json` | — | — | não |
| `scripts/gerar_prioridade_municipios.py` | — | `prioridade_municipios.json` | — | — | não |
| `scripts/gerar_resumo_do_log.py` | — | `log_buscas_resumo.json` | — | — | não |
| `scripts/gerar_topo_das_paginas.py` | — | `resposta/topo_defesa_civil.json`, `saude_desfechos/topo_saude.json`, `topo_monitor_riscos.json` | — | 1 | não |
| `scripts/ingerir_ocp_midr.py` | — | `ocp_2026.json` | — | — | não |
| `scripts/limpar_fila_de_pistas.py` | — | `pistas_imprensa.json` | — | 4 | não |
| `scripts/migrar_pistas_para_o_esquema.py` | — | `pistas_descobertas.json`, `pistas_doe.json`, `pistas_imprensa.json`, `pistas_querido_diario.json` | — | — | não |
| `scripts/ordem_de_coleta.py` | — | `cursor_de_coleta.json` | — | — | não |
| `scripts/painel_da_noite.py` | — | `painel_da_noite.json` | — | 4 | não |
| `scripts/pistas.py` | — | `pistas_imprensa.json`, `pistas_rejeitadas.json` | — | **35** | não |
| `scripts/preservar_textos_integrais.py` | — | `evidencias.json` | — | — | não |
| `scripts/proveniencia_estadual.py` | — | `estados.json` | — | 1 | não |
| `scripts/quais_portoes.py` | — | `indice.json` | — | — | não |
| `scripts/reaplicar_noite.py` | — | `clima.json`, `coleta_perdida.json`, `evidencias.json`, `fontes_consultadas.json`, `funil/2026-11-22.json`, `novo.json` (+1) | — | 1 | não |
| `scripts/reavaliar_fontes_suspensas.py` | — | `calendario/fontes_suspensas.json` | — | — | não |
| `scripts/registrar_faixas.py` | — | `historico_faixas.json` | — | 1 | não |
| `scripts/remediar_cpf_evidencias.py` | — | `evidencias.json` | — | — | não |
| `scripts/remediar_segredos_evidencias.py` | — | `evidencias.json` | — | 1 | não |
| `scripts/saude_pipeline.py` | — | `a.json`, `b.json`, `saude_pipeline.json` | — | 3 | não |
| `scripts/sondar_rotas_doe.py` | — | `fontes_doe.json` | — | — | não |
| `scripts/testar_escrita_atomica.py` | — | `w.json`, `x.json`, `y.json`, `z.json` | — | — | não |
| `scripts/testar_reposicao_dominio.py` | — | `publicacao.json` | — | — | não |
| `scripts/triar_fila.py` | — | `pistas_imprensa.json` | — | — | não |
| `scripts/unir_conflito_de_rodada.py` | — | `alertas/vigentes.json`, `atos_resposta.json`, `blog/posts.json`, `cadencia_publicacao.json`, `calendario/fontes_suspensas.json`, `citacao_incompleta.json` (+49) | — | 3 | não |
| `seguir_pistas.py` | — | `arquivo/limpeza_26-10-2026/pistas_imprensa_retiradas.json` | — | 1 | não |
| `sondar_paineis.py` | — | `pistas_paineis.json` | — | — | não |
| `sondar_repositorios_estaduais.py` | — | `repositorios_estaduais.json` | — | — | não |
| `triar_confianca_pistas.py` | — | `pistas_imprensa.json` | — | — | não |
| `verificar_consistencia.py` | — | — | — | — | não |
| `verificar_contribuicoes.py` | — | — | — | — | não |
| `verificar_evidencias.py` | — | — | — | 2 | não |
| `verificar_financiamento.py` | — | `financiamento/x.json` | — | — | não |
| `verificar_links.py` | — | `links_historico.json` | — | — | não |
| `verificar_painel.py` | — | `painel/lista.json` | — | — | não |
| `verificar_pista_imprensa.py` | — | — | — | 4 | não |
| `verificar_recorrencia_uf.py` | — | — | — | 1 | não |
| `verificar_resposta.py` | — | — | — | — | não |
| `verificar_saude.py` | — | — | — | — | não |
| `verificar_sinais.py` | — | — | — | — | não |
| `verificar_vigencia.py` | — | `municipios.json` | — | 2 | não |
