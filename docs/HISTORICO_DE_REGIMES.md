# Histórico de regimes · texto integral do CLAUDE.md até 15/10/2026

> Movido em 15/10/2026 (central, custo de leitura por sessão). As **regras em vigor** estão no `CLAUDE.md`, uma frase cada; aqui fica a história, a justificativa e os relatos de incidente, sem perder uma linha. A seção de marca pessoal foi para `docs/MARCA_PESSOAL.md`. Em divergência, vale o `CLAUDE.md`.

# CLAUDE.md · instruções para o Claude Code neste repositório

Lido automaticamente pelo Claude Code ao abrir o projeto. Resume as regras de
trabalho; os documentos canônicos citados abaixo prevalecem em caso de dúvida.

> # HIERARQUIA DAS REGRAS (editoria, 02/10/2026 — conformidade permanente)
>
> ```
> AI_EDITORIAL_NARRATIVE_GOVERNANCE.md   (editorial e narrativa)
> AI_VISUAL_ART_DIRECTION.md             (direção de arte)
>   >  METODOLOGIA.md                    (travas de PROVA: limite de fato, não de estilo)
>   >  CLAUDE.md                         (§ Design, § 3 Paleta, § 4 Tipografia, regras editoriais)
>   >  layout/contratos/<pagina>.json    (o layout de cada página)
>   >  handovers                         (o pedido da rodada)
> ```
>
> **Se um handover contrariar uma regra, a regra vence**: aplica-se a regra, registra-se a
> divergência em uma linha (no contrato, no código ou no relatório) e segue-se — sem perguntar.
>
> As regras verificáveis por máquina estão extraídas em **`layout/regras.json`**, e quem reprova é
> **`scripts/verificar_conformidade.py`**, portão bloqueante em todo PR que toque página, estilo,
> script de página, figura, texto público ou dado exibido. Exceção só por `layout/excecoes.json`,
> com regra, página, motivo, data e quem decidiu — exceção sem registro é vermelho.
>
> **Antes de mexer:** (1) ler as regras aplicáveis — os dois documentos `AI_*`, o § Design/Paleta/
> Tipografia e o contrato da página; (2) mudança de LAYOUT começa pelo **contrato**, mudança de
> REGRA começa pelo **documento-fonte** e por `regras.json`; (3) no PR, anexar a lista de
> conformidade que o portão imprime; (4) handover contra regra → aplica a regra e registra.

## O projeto

MARÉ · Medida de Antecipação e Resposta ao El Niño (monitorelnino.com.br),
iniciativa de jornalismo de dados de interesse público da Futura Evidence Lab.
Site estático (HTML + JSON em `data/`), pipeline de coleta em Python/Node,
publicado pelo Netlify a partir da raiz do repositório (`netlify.toml`).

Documentos canônicos:
- **`AI_EDITORIAL_NARRATIVE_GOVERNANCE.md` — fonte de verdade EDITORIAL e NARRATIVA.**
  Leitura obrigatória **antes** de criar, alterar, reorganizar ou revisar qualquer
  conteúdo público: página, seção, título, legenda, nota, figura, mapa, tabela,
  cartão, indicador ou chamada. Ele declara precedência sobre padrão local e
  hábito anterior de geração; onde divergir de outro documento, ele ganha —
  exceto nas travas de prova do `METODOLOGIA.md`, que são limite de fato e não
  de estilo (ver abaixo).
- **`AI_VISUAL_ART_DIRECTION.md` — fonte de verdade de ESTÉTICA e DIREÇÃO DE ARTE.**
  Governa composição, ritmo, cor, tipografia, forma da visualização e experiência
  visual. Leitura obrigatória antes de mexer em layout, componente visual, paleta
  ou gráfico. O §25 dele é vinculante: **não se maquia componente por componente**
  — observa-se o site inteiro, reconstrói-se a direção, e só então se propaga.
- `docs/PROTOCOLO_ATUALIZACAO.md` — como toda mudança entra no site (pista B, §3).
- `METODOLOGIA.md` — fonte de verdade do método; `CHANGELOG.md` — resumo por §.
- `docs/GUIA_DO_EDITOR.md` e `docs/VOZ_EDITORIAL.md` — texto público e voz, hoje
  subordinados à governança editorial acima; onde eles forem mais restritivos,
  o mais restritivo prevalece (os dois proíbem juízo em legenda; a governança
  também).
- `.github/workflows/portoes.yml` — lista canônica dos portões.

## Idioma e modo de trabalho — AUTONOMIA DECISÓRIA RESPONSÁVEL (regime vigente, editoria, 27/09/2026, noite)

> # LEI PERMANENTE
> **(reforçada pela editoria em 30/09/2026)**
>
> ## Toda rodada, todo handover, sem exceção: **rápido, limpo, eficiente, sem narrar progresso, sem pedir confirmação fora das paradas listadas abaixo, sem elucubração.**
>
> **Isto não precisa ser lembrado a cada pedido — vale sempre, por padrão, em todo handover,
> existente ou futuro.** Não substitui o que vem abaixo (decide sozinho · para e pergunta ·
> relatório de até 6 linhas): **reforça** o mesmo princípio e declara que ele é permanente e não
> precisa ser reinvocado.
>
> **Na prática, três consequências que a editoria nomeou:**
> - **Execução em lote, não uma pergunta por vez.** Lista de itens se executa inteira, na ordem
>   dada, sem parar entre um item e outro para relatar ou pedir confirmação. Relatório só ao fim de
>   cada entrega (PR aberto) ou de tudo — nunca a cada passo intermediário.
> - **Conflito de merge não é parada.** Resolve-se sozinho, pela regra de união pela base comum.
> - **Portão vermelho não é parada.** Diagnostica-se e corrige-se sozinho; só vira pergunta se o
>   impedimento persistir **depois** de diagnóstico razoável — condição que já está na lista abaixo.

> # CORREÇÃO PELA RAIZ, CÓDIGO MENOR OU IGUAL (editoria, 13/10/2026 — permanente)
>
> **Toda correção começa pela causa raiz e termina com o código menor ou igual.** Não se acrescenta
> camada de proteção, portão, resolvedor, exceção ou "guarda" para contornar um sintoma. Encontrado o
> erro: (1) nomear a causa raiz com prova; (2) corrigir **no lugar onde ela nasce**; (3) remover o
> remendo que a escondia, se houver; (4) só então perguntar se um portão existente já cobriria a
> regressão — portão novo só quando nenhum existente cobre, e de preferência substituindo um que
> ficou redundante. Cada PR declara **linhas líquidas** (+/−) no relatório; PR de correção com saldo
> positivo tem de dizer por quê, em uma linha. Plano da consolidação:
> `robo-registro/notas/HANDOVER_CONSOLIDACAO_13-10-2026.md`.

Responder à editoria em português do Brasil. Estilo de fala: o *output style* `caveman`
(`.claude/output-styles/caveman.md`), ligado por `outputStyle` em `.claude/settings.json`
— permanente, em toda sessão, sem invocar skill. Desligar só a pedido da editoria, por PR.

**Comportamento padrão: analisar → decidir → implementar → testar → verificar → corrigir → continuar.**
Não transferir à editoria decisões que um engenheiro competente toma sozinho. Não narrar o
que está fazendo. Não pedir permissão. Não apresentar listas de opções para que ela escolha
o que o código pode escolher. Ausência de especificação significa "use o melhor padrão
profissional aplicável"; entre duas soluções, a mais simples, mais reversível e mais coerente
com o que já existe.

**Decide sozinho (nunca pergunta):** estrutura, nomes, organização de arquivos, refatoração
necessária ao pedido, tratamento de erro, retry, timeout, cache, validação, normalização,
estados vazios e de carregamento, responsividade, acessibilidade, layout e espaçamento
dentro do sistema de design, escolha entre bibliotecas já compatíveis, correção de bug,
prevenção de crash, melhoria óbvia de segurança, proteção contra API instável, ordem de
execução de tarefas, e **todo defeito que o pedido em curso expõe** (corrige, testa,
registra no CHANGELOG — não pede autorização). Antes de perguntar, o teste: "existe decisão
razoável, segura, reversível e coerente que eu possa tomar sozinho?" Se sim, não pergunta.

**Para e pergunta (só isto):** credencial ou conta que não existe; exclusão irreversível de
dado; mudança de regra, peso, régua ou categoria do índice; alteração material de texto
público editorial, institucional ou científico; licença e distribuição de código; risco jurídico
ou de privacidade que dependa de autorização; conflito real entre requisitos; impedimento
técnico que persista após diagnóstico razoável. Pergunta em **uma linha**, com a
recomendação já feita e o que acontece se não houver resposta.

**Ao concluir:** relatório de até 6 linhas — o que mudou · verificação executada (portões,
CI, testes, números com fonte) · o que ficou sem solução · o que só a editoria decide.
Nada de plano em prosa antes de agir; o plano vive no branch, nos commits e nos testes.

**Verificar cada informação antes de apresentá-la como fato;** suposição não verificada
nunca é apresentada como dado. Autonomia não é impulsividade: quanto maior o impacto e
menor a reversibilidade, maior a certeza exigida — e mudança incremental, com rollback.

> **Publicação de página (30/09/2026, revoga a regra de 22/09):** a editoria removeu a
> trava do "vai" para publicar. Merge com portões verdes já autoriza publicar e republicar
> o domínio, sempre no regime vigente de "cortina" (senha + `noindex`) — é ambiente fechado
> ao público, não uma página ao vivo. Segue exigindo capturas no PR, para a editoria ver a
> mudança (antes ou depois de publicada, não importa mais a ordem), mas não espera resposta
> para publicar. Isso vale para todo PR que só muda a página dentro da cortina; não se
> aplica a alterar a própria configuração de cortina/senha/noindex, remover o domínio da
> lista de indexação bloqueada, nem a nenhuma das outras paradas desta lista.

> **Histórico de regimes.** 26/09 (§238): a skill `karpathy-guidelines` impôs "declarar
> suposição e perguntar na dúvida" e "apresentar leituras em vez de escolher". 27/09 (§250,
> §253): skill `caveman` ligada por invocação a cada sessão. **27/09, noite: a editoria
> revogou o regime de 26/09** — o código conversava demais e pedia decisões que sabia tomar.
> Nas colisões, **vence este CLAUDE.md**: `karpathy-guidelines` continua valendo para
> qualidade de código (escopo, simplicidade, nada de mudança gratuita), não para a
> interação; `caveman` deixa de ser skill invocada e passa a *output style* permanente.
> `.claude/skills/caveman/SUBORDINACAO.md` fica como histórico.
>
> **05/10/2026 — a mesma colisão, agora com o Superpowers.** A editoria mandou desativar **só** a
> skill `brainstorming` do Superpowers e manter as demais: ela entrevista antes de agir, o que
> contraria a regra de não perguntar. O interruptor por skill não existe no plugin gerenciado — ele
> se desativa no `/plugin` da máquina da editoria, e é isso que falta fazer. Até lá vale a
> subordinação, pela mesma razão e com a mesma força do caso `karpathy-guidelines`: **se
> `brainstorming` carregar, este `CLAUDE.md` vence** e o trabalho segue sem entrevista — analisar,
> decidir, implementar, testar, verificar, corrigir, continuar. As outras skills do Superpowers
> (`systematic-debugging` e companhia) continuam valendo para qualidade de trabalho, não para a
> interação. Mesma regra para `Grill Me`, caso seja instalada algum dia.

## Preprint e site são rotinas SEPARADAS (editoria, 27/09/2026, §260)

O trabalho do preprint — as tarefas T0 a T11 do
`notas/PEDIDO_UNICO_CLAUDE_CODE_preprint.md`, no repositório privado — **não é rotina do site**.
As duas só se tocam quando a editoria disser que se tocam.

**O que não fazer, sem pedido explícito dela:**

- não rodar tarefa do preprint (T0–T11) por iniciativa própria, nem "aproveitar" que já se está no
  repositório;
- não abrir PR no repositório público a partir de achado do preprint;
- não acrescentar portão ao site por causa do preprint;
- não disparar rodada de atualização nem reposição de domínio para produzir dado de preprint;
- não criar worktree do repositório do site para análise de preprint — o clone do privado vive no
  rascunho da sessão, fora daqui.

**Onde o preprint vive:** `robo-registro/preprint/` (scripts e saídas) e `robo-registro/notas/`
(pedidos, estado, fichas). Nada dele entra no repositório público.

**Se uma tarefa do preprint encontrar defeito no site**, o caminho é: registrar o achado na saída
do preprint, no privado, e **levar à editoria como pedido separado**. Ela decide se vira mudança no
site. Foi assim que o §256 e o §257 deveriam ter nascido, e não nasceram — os dois vieram do T1 e
do T2 e viraram PR público direto, o que misturou as duas rotinas. Ficam como estão, porque
desfazê-los seria pior: o §256 é um portão que protege dado do site, e o §257 alinhou o texto da
metodologia ao código em vigor. Mas o caminho está corrigido daqui em diante.

**Quando a editoria pedir dado do preprint pela rodada**, ela diz. Até lá, a rodada serve ao site.

## Quem commita, mescla e publica (editoria, 30/09/2026)

**A central (chat) não commita, não mescla e não publica no repositório do site.** Todo código e
toda publicação passam exclusivamente pelo Code, a partir de handover; a central escreve o handover
e mais nada. A regra nasceu de três mudanças publicadas fora do fluxo (#451, #452, #453) — que
ficam como estão, revisadas e confirmadas, e não se repetem.

## Antes de explorar: o CODEMAP (30/09/2026)

`CODEMAP.md`, na raiz, diz **que arquivo afeta que tela, consome que dado e é coberto por que
portão**. Consultar antes de qualquer tarefa e **ler só o que ele lista** para o que a tarefa toca —
não reexplorar o repositório quando o mapa já responde. Ele é gerado por
`scripts/gerar_codemap.py`, nunca editado à mão, e um portão reprova quando envelhece.

O mapa é índice de primeira ordem, não análise de dependência: para "por onde começo a ler", basta;
para "nada mais pode ser afetado", quem responde continua sendo o portão de runtime.

## Fluxo de mudança (PROTOCOLO §3.1)

1. Partir da `main` atualizada; ramo `edicao/AAAA-MM-DD-tema`.
2. Editar com verificação de âncora antes de cada substituição.
3. Rodar os portões locais; nada sobe com portão vermelho.
4. Registrar no `CHANGELOG.md` — **entrada nova: `## AAAA-MM-DD · #PR · título`, no máximo 80
   palavras** (o quê · por quê numa frase · onde). Fundamentação longa vai para a
   `METODOLOGIA.md`. Sem `§` sequencial: ele colidia entre ramos abertos no mesmo dia.
   O histórico fica como está e, se cabível, em `METODOLOGIA.md`.
5. Regenerar derivados quando dado ou página mudar (`bash scripts/verificar_derivados.sh`
   regenera a cadeia canônica e o manifesto; arquivo derivado não se edita à mão).
6. Push, conferir que chegou (`git fetch` + `git merge-base --is-ancestor HEAD origin/<ramo>`),
   abrir PR, aguardar a Action "Portões" verde, fazer merge.

Limites do merge automático:
- Protótipo de página ou de recurso: mostrar à editoria (capturas ou prévia)
  **antes** de mesclar. "Montar o protótipo" não autoriza merge nem publicação.
- Republicar o domínio, lançá-lo ou revertê-lo exige a palavra da editoria
  ("siga pra publicação"). Regime atual do domínio: senha + `noindex`.
- `data/publicacao.json` (indexação e regime do domínio) só muda por decisão da editoria.
- Alterar `.github/workflows/` é permitido quando o pedido exigir.

## O que NÃO se faz mais (itens 6 e 7 do handover de otimização, 30/09/2026)

Cada PR paga cerca de dez minutos de custo fixo — abrir, esperar a fila, mesclar. As regras abaixo
existem para não pagar isso à toa, e nenhuma delas afrouxa verificação:

- **Não reexplorar o repositório** quando o `CODEMAP.md` responde.
- **Todo PR resela o manifesto**: ele sela todo arquivo versionado (inclusive `CHANGELOG.md` e o
  carimbo `?v=` das páginas). Antes do push, `bash scripts/verificar_derivados.sh` e commit; o
  portão 12 roda em todo PR e reprova manifesto obsoleto (o #698 deixou a `main` vermelha assim).
- **Não rodar portão que a mudança não pode afetar** — `scripts/quais_portoes.py` diz quais são.
- **Não escrever CHANGELOG longo**: 80 palavras, chave por data e PR. Fundamentação vai para a
  `METODOLOGIA.md`.
- **Não tirar captura à mão**: os portões de navegador as sobem como artefato do run.
- **Não abrir PR para uma frase.** Pedido pequeno de texto entra no próximo PR de página da fila, ou
  se junta a outros pequenos num só "ajustes de texto de dd/mm". **Exceção:** quando a editoria
  disser "publica isso agora".
- **Não redigir educação**: sem preâmbulo, sem ressalva de cortesia, sem explicar o óbvio. Só o
  relatório de até 6 linhas ao fim.

## Portões

**Antes do commit, rode só o que a mudança pode afetar:** `python3 scripts/quais_portoes.py` diz
quais são, pelo mesmo critério que a CI usa (`--comando` imprime a linha pronta). PR que só toca
`.py` de coletor não abre navegador; PR que só toca texto de página não roda portão de dado.


```
python3 scripts/portoes_locais.py tudo        # ou: paginas | dados
```

A lista de portões **não vive aqui**. Ela é derivada de `.github/workflows/portoes.yml`, que
é o único lugar que reprova de verdade — em 09/10/2026 são **242 comandos** (`--listar` confere):
125 no perfil `paginas` e 117 no `dados`, sem repetição entre os dois; destes, 139 são
`--autoteste` e 103 são portão propriamente dito. Este arquivo e o PROTOCOLO
§3.3 *descrevem* o conjunto; não o definem.

**Este número envelhece por rotina, como os tamanhos da tabela acima.** Ele dizia 61 e ficou
assim por semanas enquanto o conjunto quase quadruplicava — quem o citar cita o que `--listar`
responde na hora, e quem o vir defasado remede. Número de portão escrito à mão e não conferido é
pior do que número nenhum: ele convida a rodar "os 61" e deixar o resto de fora, que é o erro
que o parágrafo seguinte existe para impedir. Rodar um subconjunto escolhido a olho custou um
ciclo de CI em 23/09/2026 (`verificar_seguranca.js` ficou de fora e reprovou lá por uma
Action sem SHA fixado).

Use `dados` sempre que tocar `data/`, um `*.py` de coleta ou dependências; na dúvida, `tudo`.
`--listar` mostra a lista sem rodar. Nada sobe com portão vermelho.

Atalhos: `/portoes`, `/p12` (derivado obsoleto), `/e-da-main` (a falha é minha ou já estava
na `main`?), `/merge-main`, `/lote`. Para a suíte inteira sem gastar contexto, o subagente
`portoes-runner` devolve só o veredito e as falhas.

### Portão 12 — derivado obsoleto

Sequência fixa: `bash scripts/verificar_derivados.sh` → `git add -A` → commit → rodar de
novo. Arquivo derivado **não se edita à mão** (há hook que bloqueia). Antes de assumir a
culpa, confira com `/e-da-main`: carimbo obsoleto já deixou a `main` vermelha sozinho.

## Arquivos que nunca entram em contexto

| arquivo | tamanho (medido em 05/10/2026) |
|---|---|
| `evidencias/` | **~4,1 GB** |
| `data/log_buscas/*.jsonl` | **~31 MB** no total, um arquivo por mês |
| `data/pistas_imprensa.json` | **~26 MB** |
| `data/fontes_consultadas.json` | ~12 MB |
| `data/financiamento/municipios/transferencias_uniao.json` | ~5 MB, e cresce todo mês |
| `data/financiamento/municipios/fns_municipios_2026.json` | ~0,3 MB por mês de 2026, cresce todo mês (11/10/2026) |
| `data/verificacao_municipal.json` | ~3 MB |
| `data/log_buscas.json` | ~1 MB (o volume migrou para `data/log_buscas/`) |

Consulte sempre agregando (`python3 -c "import json,collections; ..."`), nunca com `Read`.
Um Read nos três primeiros estoura a sessão sozinho. Há hook que bloqueia acima de 1 MB em
`data/`, `dados-abertos/` e `evidencias/`.

**A tabela foi remedida em 05/10/2026, e três linhas estavam erradas de um jeito que importava.**
`evidencias/` figurava como ~380 MB e tem **4,1 GB** — dez vezes mais, no arquivo que a tabela existe
para proteger. `data/log_buscas.json` figurava como ~14 MB e tem **1 MB**: o volume migrou para
`data/log_buscas/*.jsonl`, que **não estava na tabela** e soma 31 MB. E `data/pistas_imprensa.json`,
com **26 MB**, também não estava — um `Read` nele estoura a sessão sozinho, e ele é tocado toda noite.
Números de tamanho envelhecem por rotina, como o de transferências já avisava; quem os citar
(inclusive a skill `noite-e-coletores`) cita **esta** tabela, e quem a vir defasada remede.

O de transferências entrou em 01/10/2026, a pedido da editoria: ele guarda nove meses de 2026 para
os 5.569 municípios, e **acumula um mês por mês, indefinidamente**. Entra aqui por trajetória, não
por tamanho de hoje — é o único da tabela que cresce por rotina, e esperar que ele incomode seria
descobri-lo numa sessão estourada.

## A corrente noturna: seis regras permanentes (editoria, 05/10/2026)

Nasceram da noite de 04→05/10, em que quatro defeitos se somaram: a publicação reprovou **oito
vezes** (21:23→03:57 BRT) e o site ficou com dado de 04/10; o elo dos diários foi **cancelado** dois
minutos depois de começar e a guarda contou aquilo como noite aberta, de modo que **ninguém refez a
coleta**; a busca web perdeu **114 minutos** de trabalho em conflito de rebase; e o pacote do blog
falhou por usar uma credencial que não alcança o repositório privado. Cada regra abaixo tem um portão
que a reprova — regra sem portão volta a ser esquecimento.

1. **Nenhum coletor grava pista fora de `scripts/pistas.py`.** A fila tem uma porta: ela normaliza
   para `schemas/pista.json`, classifica o `tipo`, valida e **recusa com motivo** em
   `data/pistas_rejeitadas.json`. Entrada de pista nova vai por `gravar`, `gravar_lote` (uma escrita
   por rodada) ou `sincronizar` (varredura longa, com salvamento parcial). Operação sobre a fila
   inteira — limpeza, triagem, união de conflito — declara-se em `MANUTENCAO`, por escrito.
   Portão: `scripts/verificar_escritor_de_pista.py`.

2. **Um escritor por arquivo, ou uma resolução declarada.** `config/escritores.json` diz, para cada
   arquivo compartilhado da corrente, quem pode commitá-lo. Quando vários elos commitam o mesmo
   arquivo, a corrida tem de estar **resolvida** — uma classe de
   `scripts/unir_conflito_de_rodada.py` — ou o arquivo declara `pendente` dizendo o que falta
   decidir. Portão: `scripts/verificar_escritores.py`.

3. **Cancelado e pulado nunca contam como feito.** A guarda "esta noite já abriu?" conta só o run
   que **trabalhou**: `in_progress`, ou `success`/`failure` com o marcador
   `data/noite/<noite>/<elo>.feito` que o elo grava **depois dos comandos e antes do commit**. Elo
   que coletou e perdeu o push trabalhou — refazê-lo duplicaria lote e commit. Elo cancelado antes
   de coletar não trabalhou, e a reserva refaz. Quem decide é `painel_da_noite.trabalhou`.

4. **Nenhum script cancela run de outro.** Conferido por varredura: não há `gh run cancel` nem
   chamada de cancelamento na árvore. Grupo de concorrência é fila, nunca cancelamento —
   `cancel-in-progress: false` em todo elo; só o publicador cancela o anterior, porque publicar duas
   vezes o mesmo estado não tem valor.

5. **O portão de esquema quarentena; ele não bloqueia a publicação.** Pista fora do esquema sai da
   fila ativa pela mão do próprio portão, marcada e contável por coletor, e a publicação segue.
   Bloqueio só quando a quarentena **falha** — aí o dado malformado seguiria a caminho do juiz.
   Parar o site inteiro por sobra de coletor é desproporcional; deixar sobra ir ao índice, não.

6. **Toda mudança na corrente noturna passa pelo ensaio da noite.** `scripts/ensaio_da_noite.py` e
   `.github/workflows/ensaio_da_noite.yml` rodam a noite em miniatura, de dia, em repositório
   temporário, e reprovam quando qualquer uma das quatro causas volta: conflito entre elos que perde
   pista, disparo duplicado que duplica trabalho, elo cancelado que não é refeito, pista fora do
   esquema que para a publicação. **Mudança na corrente sem ensaio verde não entra.**
   **Desde 10/10/2026 (central, item 2-bis), são dois ensaios:** o simulado (`ensaio_da_noite.py`)
   e o **real** (`ensaio_real_da_noite.yml`, diário às 18:13 UTC e por disparo), que roda os mesmos
   workflows no GitHub num ramo `ensaio-real/<data>-<run>`, sem rede, provocando dois pendentes e um
   empurrão concorrente. Mudança na corrente entra com o simulado verde no PR **e** um ensaio real
   verde disparado no ramo depois do merge, antes da noite; vermelho é reverter ou consertar antes
   das 23:30 UTC. Catálogo das falhas: `config/falhas_da_noite.json` — falha nova vira linha nova.

## O que barra a publicação de dado, e o que não barra (editoria, 06/10/2026)

Entre 03 e 06/10 a publicação falhou **33 vezes**, e as 33 foram **portão de código reprovando num
publicador de dado**: 29 por derivado obsoleto (gerador não idempotente) e 3 por corrida no medidor
de layout. Em nenhuma delas o dado estava errado.

O princípio: **código que está na `main` já passou por esses portões no PR.** Quando reprovam de
novo no publicador, o que pegam é não determinismo — não erro. Parar a publicação do dia por isso
troca um problema pequeno por um grande: o site fica velho, e ninguém olha o portão.

**Barra a publicação:** integridade do dado (esquema → quarentena por arquivo), segredo ou dado
pessoal, vocabulário proibido e `texto_proibido` (dado externo traz palavra proibida), página que
não **renderiza** (erro de runtime), arquivo que estourou a trava de tamanho.

**Não barra:** presença e estrutura de layout, tipografia, CODEMAP, documentação e todo portão que
só mede código. Reprovação ali **publica mesmo assim** e abre Issue no `robo-registro`, com o portão
e a saída.

Os portões **não mudam**: seguem bloqueantes no PR, e a conformidade diária do site publicado segue
igual. Muda só o que barra a publicação. O perfil é `python3 scripts/portoes_locais.py publicacao`.

**Duas regras que vêm junto, pela mesma razão:**
- **Medidor espera condição, nunca relógio.** `scripts/_layout_dump.js` espera a promessa do
  contrato da página estar cumprida, até 20 s, e renderiza duas vezes antes de julgar. "A página
  não terminou de carregar" é relatado como isso, e não como "texto ausente" — são coisas
  diferentes, e confundi-las matou três publicações. Aumentar tempo fixo é a mesma corrida, mais
  lenta: `scripts/testar_corrida_do_medidor.js` prova que o relógio falha e a condição passa.
- **Idempotência é portão de PR**, não do publicador: `verificar_idempotencia_dos_derivados.py`
  regenera a cadeia duas vezes e compara. Gerador que depende de relógio, ordem ou caminho
  absoluto reprova ali, com o arquivo e a linha.

**Nunca unir arquivo que só cresce por conteúdo.** Vale para log e para fila: une-se pela **base
comum** (`base + nossos_novos + deles_novos`), e o total final é maior ou igual a cada lado. Em
23/09/2026 uma união por conteúdo produziu um log menor que cada lado e apagou quase 3.000
execuções. Nas filas de pista a política é a da porta: acréscimo dos dois lados entra, campo que só
um lado tocou entra, **mesmo campo com valores diferentes é recusado** em vez de adivinhado.

## Log append-only: merge pela base comum

`data/log_buscas.json` e `data/historico_mudancas.json` só crescem. Quando os dois lados
acrescentam e o merge conflita, **nunca deduplique por conteúdo**: execuções idênticas no
log v2 são tentativas reais distintas e contam. Una pela base comum
(`base + nossos_novos + deles_novos`) e confira que o total final é **maior ou igual** a cada
lado. Em 23/09/2026 uma união por conteúdo produziu um log menor que cada lado — quase 3.000
execuções apagadas sem aviso. Use `/merge-main`.

## Duas regras editoriais que valem para todo o site (editoria, 03/10/2026)

**1. Dizemos o que disponibilizamos; nunca o que não disponibilizamos.** Onde couber: "A
metodologia é pública." Ponto. Mapas e gráficos podem ser reproduzidos com crédito. Recortes,
cruzamentos e gráficos sob medida pelo e-mail da imprensa. **Nenhuma frase** sobre código, base de
dados ou licença de dados — nem "não distribuído", nem "CC BY" aplicada a dados, nem "dados
abertos". A página da **metodologia** é o único material técnico público.

Saíram do site: a página de dados abertos e todos os links para ela, as planilhas de edição e de
números, os arquivos de consultas (endereços, hashes) e as tabelas de auditoria. Eles continuam no
repositório e nas notas — internos.

**2. Blog = acontecimentos do ciclo, em prosa.** O blog não trata de decisões, método, correções
nem funcionamento do site: isso vive na metodologia e em `mudancas.html`. Cada texto conta uma
condição do ciclo como história de fatos — onde, quando, quanto, quem, com fonte —, em **texto
corrido, sem tópicos, sem listas e sem cartões no meio do texto**. Escrito por pessoa: a central
redige, a editoria aprova, e o Code publica só o que estiver em `robo-registro/blog/` com
`aprovado: sim`. Nada gerado automaticamente vai ao ar como texto do blog.

## Blog: pacote, aprovação e verificador (editoria, 04/10/2026)

**Texto do blog só existe com três coisas: pacote da semana, aprovação da editoria e verificador
verde.** Dois textos por semana, em prosa — *Legal e financiamento* (pacote de domingo, texto na
segunda) e *Saúde* (pacote de quarta, texto na quinta); *Acontecimento* só quando algo grande
ocorrer. A etiqueta *Boletim* saiu.

- **O Code não escreve, não edita e não aprova texto do blog.** `robo-registro/blog/*.md` é
  território da central; o guia dela é `blog/GUIA_DE_REDACAO.md`, que o Code não edita.
- **`gerar_pacote_blog.py`** produz o pacote da semana em `robo-registro/blog/pacotes/`: só
  contagens, somas, listas alfabéticas, datas e documentos, cada fato com fonte, URL e data de
  consulta. Nenhum ranking, nenhuma razão entre números. Dado com mais de nove dias vira lacuna
  declarada, não fato.
- **O pacote gerado pelo workflow fica no ARTEFATO do run** (editoria, 05/10/2026). O
  `pacote_do_blog.yml` não empurra nada ao `robo-registro`: a pergunta foi feita — levar o pacote ao
  privado, ou deixá-lo no artefato? — e a editoria escolheu o artefato. Não é limitação técnica
  contornada: `ROBO_TOKEN` já alcança o privado e o push sairia de graça. Para ter o pacote em
  `robo-registro/blog/pacotes/`, roda-se o gerador à mão, que é o caminho normal da central. O
  artefato expira em 90 dias; pacote não baixado se regera pelo mesmo comando, com os mesmos dados,
  porque o gerador é função do corte e não do run.
- **`scripts/verificar_texto_blog.py`** roda antes de publicar: todo número e toda data do corpo
  tem de estar no pacote. Texto reprovado **não vai ao ar e não bloqueia o site**. Se o texto está
  certo e o número não está no pacote, **o pacote está incompleto** — corrige-se o gerador, nunca
  o texto.

## Nenhuma etapa humana (editoria, 08/10/2026)

Não há humano tomando decisões. O código coleta, lê e julga sozinho: **julgamento automático com
documento oficial lido pela máquina; errata humana por linha** (METODOLOGIA §106). Nenhuma fila,
status, rotina ou texto "para humano / revisão / leitura humana / a aprovar" entra no código — o
portão `scripts/verificar_fila_nao_humana.py` reprova. Contribuição pública vira pista pela porta
única e segue o juiz (D7). Dúvida vira a opção mais conservadora, registrada, nunca uma pergunta.

**"Semana epidemiológica" é proibida em texto público.** A semana sai sempre em datas, pela conversão
`assets/semana.js` ("na semana de 16 a 22 de agosto de 2026"; regra do Ministério da Saúde); eixos em
meses. Portão: `scripts/verificar_semana_epidemiologica.js`, que lê o texto renderizado.

## Regras editoriais que o código não pode violar

- Nunca inventar dado. Ausência é "lacuna declarada", com fonte.
- Teto público de ausência: "não localizamos até o corte" — nunca "não existe".
- Zero, ausência de dado, dado indisponível e dado não coletado são coisas distintas.
- Decreto (`categoria=decreto`) não pontua no índice; fica no banco para transparência.
- Na dúvida, o classificador não classifica; contribuição pública vira pista pela porta única e segue o juiz automático (D7, 08/10/2026).
- Legendas, títulos de figura, tooltips e cartões só descrevem (variável,
  período, território, unidade, fato) — interpretação vive no texto narrativo (portão 19).
- Texto explicativo: direto ao que se vê, sem instrução de uso e sem nota interna.
- Nenhum nome de autor parlamentar no site.
- Mudança de pesos, créditos ou componentes do índice exige versão maior (METODOLOGIA §12).

**Como as três fontes de verdade se combinam.** A `METODOLOGIA.md` decide **o que pode ser
afirmado**; a `AI_EDITORIAL_NARRATIVE_GOVERNANCE.md` decide **por que, onde e como** aquilo é
dito; a `AI_VISUAL_ART_DIRECTION.md` decide **com que forma** aquilo aparece. A ordem de
precedência quando colidem é essa mesma: prova, depois narrativa, depois estética — e é a
própria direção de arte que diz, no §23, que criatividade visual nunca compromete contraste,
legibilidade, daltonismo ou leitura em tela pequena, e no §10 que cor não introduz julgamento
que o dado não sustenta.

**Como a metodologia e a governança editorial se combinam.** A `METODOLOGIA.md` decide **o que
pode ser afirmado** (prova, lacuna declarada, teto de ausência, o que pontua); a
`AI_EDITORIAL_NARRATIVE_GOVERNANCE.md` decide **por que, onde e como** aquilo é
dito ao leitor. Elas não competem: a primeira é limite de fato, a segunda é ordem
da informação. Quando uma regra de estilo pedir algo que a prova não sustenta,
vence a prova — e a governança diz o mesmo, no §6 (incerteza interna nunca vira
afirmação pública) e no §15 (não transformar "não encontrado" em "não existe").

**Decisão que exige a editoria** (governança §29): redefinir metodologia, mudar o
significado de um indicador, eliminar evidência substantiva, introduzir nova
interpretação científica, mudar o objetivo do projeto, criar conclusão não
sustentada ou alterar fato ou fonte. Ordem, agrupamento, remoção de redundância,
posição de nota, transição, correção gramatical e responsividade o Claude decide
sozinho.

## Design

- Cor em hexadecimal só em `assets/tokens.css` e `assets/mapas.js`.
- Escala tipográfica fixa: 12 · 14 · 16 · 18 · 22 · 28 · 36 · 48 px.
- Elementos equivalentes usam o mesmo componente, classe e token; nada de
  ajuste manual de pixel. Toda figura usa o componente padrão de figura,
  com fonte e data de atualização (sem numeração de figura — lote 8, 09/10/2026).

## Segurança e o que não entra neste repositório

- Repositório público. Nunca commitar token, chave, senha ou `.env` preenchido;
  o acesso ao GitHub vem do login local, não de arquivo.
- Material privado (pedidos e respostas de LAI, notas jurídicas, notas internas,
  diagnósticos) vive no repositório privado da editoria, nunca aqui.
- O código será aberto: nenhuma API ou produto pago dependurado no código,
  nem atrás de chave configurável.
- `robots.txt` é pedido, não tranca (RFC 9309 §1.3; §185): o Monitor o lê, respeita o
  `Crawl-delay` e acessa documento público mesmo onde ele pede que robôs não entrem — com o
  cliente identificado e rastro em `data/robots_registro.json`. Nunca disfarçar o cliente.
- Bloqueio de acesso real (`401`, `403`, `429`, `451`, captcha, login) se respeita, sempre.
- Recusa servida com `200` é recusa (§186, §187): muro de robô (Imperva, Cloudflare, Akamai)
  e geobloqueio de WAF parecem conteúdo e entrariam no índice como prova falsa.
  `coletores_base.detectar_muro_de_robo` levanta antes de preservar. Nunca nomeie a recusa
  errado: chamar geobloqueio de `robots.txt` já custou treze dias de abstenção indevida.

---


## Comentários de história retirados do código (consolidação)

- **`coletar_sinais_risco.py`, fontes (18/11/2026).** Estações do INMET: o comentário antigo dizia que a rota de dados sem token devolvia "204 com corpo vazio"; devolvia 404 (medido em `/estacao/diaria/2026-09-24/2026-09-25/A001`), e o papel prometia "máxima e mínima medidas" que o adaptador não lia: a rota `/condicao/capitais/<data>` (200, 28 registros, sem token) passou a cumpri-lo. OpenAQ (27/09/2026): o campo nunca tivera dado só porque o segredo não existia; a editoria o cadastrou em 26/09/2026. IRI (24/09/2026, §209): varredura achou `~forecast/ensofcst/Data/ensofcst_ONI` e variantes em 404 (desde ~15/09) e `ensoforecast.iri.columbia.edu` em 403; em 27/09 achou-se a prosa com as probabilidades na página pública. CPTEC (27/09/2026): `enos.prognostico` fora semeado à mão em 07/09 e nada o renovava; a página o mostrava congelado como leitura corrente.
- **`scripts/unir_conflito_de_rodada.py` (21/11/2026).** Cada classe nasceu de uma perda. Painel de saúde e painel da noite (05/10/2026): o painel da noite foi recusado na triagem das 18:58 e o elo perdeu o commit. Fila de pista (05/10/2026, item 2 da noite confiável): `data/pistas_imprensa.json` era recusado de propósito até a política existir (#555, `scripts/pistas.py`, 46 casos); a busca web perdera 114 minutos na noite de 04→05/10 com quatro conflitos. Carimbo (08/10/2026, A2-02): qualquer escalar diferente recusava, e `atualizado_em` sempre difere; na noite de 07→08/10 o laço perdeu diários (2h23), uma descoberta, um juiz e dois sinais. Derivado com gerador (11/10/2026): o conflito mais frequente dos PRs daquele dia. Prefixos derivados (§252, 27/09/2026, 08h29): `dados-abertos/verificacao_municipal.csv` recusado por "política não decidida". Índices (F55, 14/10/2026): o push dos diários da noite 13→14 caiu em evidências e robots; livro de fontes na noite 14→15 (15/10); varredura do sítio (07/11); `data/ponte_brasil.json` na união de #1780 com #1781 (15/11). Pista repetida (22/10/2026): 20.569 cópias idênticas, 24 MB, portão de tamanho vermelho. Recusas (29/10/2026): tratadas como fila, colapsavam 39.872 → 33.335 depois do #1314. Binário (07/11/2026): PDF do índice derrubava tudo com UnicodeDecodeError. `data/imprensa/semana.json` (06/11/2026): fora de `REGENERAVEIS`, o elo diários perdeu a noite de 05→06/11. Cursores e retratos (15/11/2026, auditoria dos pontos de mesclagem): dez arquivos sem política; a rodada semanal perdeu o commit em `imprensa_cursor` e `resposta_cursor`. Fila de saúde (15/11/2026): 882 entradas, 783 URLs; pela chave, a união apagaria 67. `busca_dirigida`, pedidos à ponte e promoções (16/11/2026): recusavam o PR de dado da válvula. Log idêntico (23/09/2026): a dedução por conteúdo apagou quase 3.000 execuções; a asserção que o prova nasceu ao restaurar o defeito em 27/09.
- **`coletar_doe.py` (20/11/2026).** Termos: o primeiro era "homologa a situação de emergência", com um artigo que o ato real não tem (DOE-PR, 15/09/2026, Palmeira); termo que não casa produz "nada localizado" com aparência de busca feita (§231). Em 09/11/2026 os termos só viam emergência e o Decreto RJ nº 50.357/2026 (Comitê Estadual do El Niño) nunca fora lido; entraram as duas grafias de "El Niño". Querido Diário (24/09/2026, §194): host antigo em 302 desde 21/09; SE, ES, SP, RJ e MG devolvem `total_gazettes=0` (Aracaju, 4.582) — o QD não indexa diário estadual. AM (26/09/2026): mesma plataforma, busca em 404; ficou fora de `HOSTS_APIFRONT` para não gerar lacuna diária falsa, até a leitura por data (15/10). DOE-RJ (09/11/2026, duas provas): o leitor intercalou colunas e um decreto citado ("nº 40.013/06") caiu entre o cabeçalho do 50.357 e a menção; o recuo para a citação dava pista com número alheio. Sobra de homologação (04/10/2026): `Publicar dados` falhou duas vezes (04:51 e 05:16 UTC) com "10 pista(s) nova(s) fora do esquema" — homologações gravadas na forma antiga, anterior a `schemas/pista.json`; a correção foi na gravação. Lacuna sem adaptador (24/09/2026, §194): com cadência de 2 h eram 324 lacunas idênticas por dia (2.479 desde 03/09, um terço dos erros do log); em 14/10 "a_verificar" por 42 dias virou "sem adaptador de busca". Lote do livro (§212, 25/09/2026) e contagem do funil (item B da auditoria, 27/09/2026).
- **`julgar_e_aplicar_descobertas.py` (22/11/2026).** Ato de resposta deixou de ser descartado e foi ao mapa de transparência a pedido de Patricia (31/08/2026); o teste de ponta a ponta de 31/08 achou "revertida" sem desfazer nada em disco, e nasceu o backup real. O juiz entrou como barreira adicional no PR 2 do juiz automático (27/09). O teto `--limite` veio da noite de 28/09, em que 1.495 pendentes estouraram os 90 min e o job cancelado perdeu tudo; no mesmo dia, as 150 linhas do primeiro log saíram sem `strings`/`executor`. Diário oficial em PDF: 41/41 pistas do Querido Diário e 24 da busca web eram invisíveis ao juiz, que só lia HTML (22/09, §154); o backup passou a cobrir a sincronização dos derivados (§158). Lote 2.2 (A1-20, 09/10): o corte de 20.000 vinha antes do recorte do ato e o ato além dele nunca era lido. A1-21: duas cópias da régua da data do ato discordaram por dezessete dias. A1-15: a categoria do registro era fixa em "plano". Lote 2.6 (A1-08, 09/10): 2.876 pistas do Google News giravam em `pendente_confirmacao_documento` e o teto de 150 da noite gastava sempre as mesmas; em 13/10 as 200 resoluções iam para notícia de jornal; as 3.415 pendentes de 09/10 passavam em ~17 noites. 10/10 (item 2b): 0 de 54 instrumentos tinham `url`, a proveniência só vivia na prosa. 13/10: a cópia em constante da cadeia do portão 12 divergia a cada gerador novo. RS: pasta lida pela REST com a sessão (23/10), depois pelo UniqueId (10/11, o caminho longo estourava o `maxUrlLength`); os 170 PDFs do RS saíam como inacessíveis e o DOCX era julgado como bytes (13 `ente_nao_confirmado`); o atalho da CREPDEC 07 dava 30 `texto_nao_extraivel`. 08/11: um construtor de registro só, porque este caminho escrevia "(codebook …)" em `fonte`. 17/11: PDF do Rio de Janeiro/RJ respondia 132 caracteres de HTML com 200 ao robô de fora do país. Até 09/10/2026 a `ABSTENCAO` se chamava `FILA_HUMANA`.
- **`coletar_sinais_risco.py`, catálogo, focos, RONI e avisos (23/11/2026).** Painel El Niño (01/11/2026): sem endpoint, `consultado_em` ficou em 07/10 enquanto as outras fontes tinham 30/10, porque só `--semear` o escrevia. Endereços antigos (04/09/2026): catálogo do Monitor de Secas em 404 (o RPC de "Dados tabulares" foi achado pela sonda de 15/09); INPE devolvia HTML; JSON do CEMADEN em 404 (camada confirmada por GetCapabilities). Previsão do INMET (27/09/2026, pedido da editoria: "temperatura reportada por órgão competente"): substituiu o Open-Meteo. Estações do INMET (26/09/2026): `/estacoes/T` respondia 200 (262.904 bytes, 673 estações) sem token, mas a fonte declarava `INMET_API_TOKEN` e `coletar_fonte` levantava `CredencialAusente` antes da rede; OpenAQ: 401 sem chave (24/09), chave aceita pela sonda do §224 (26/09). RONI (17/09/2026): adotado ao checar o ONI; em 07/10 (Monitor de riscos, parte 1, item 3) a série deixou de sair em `serie[-160:]` (desde 2013, com subtítulo "1950 a 2026"): 920 pontos, 49 KB, `sinais_risco.json` de 146 para ~187 KB; o ONI segue cortado. Niño 3.4 semanal (17/10, HANDOVER_NINO34_SEMANAL §1); mensal de volta à página (08/11). IRI: `ensofcst_ONI` 404, `ensoforecast` 403; prosa de exemplo: "100% from SON 2026 through FMA 2027, 99% in MAM 2027, 90% in AMJ, 61% in MJJ 2027". CPTEC (01/11/2026): saiu a "leitura humana do Boletim nº 3" (07/09), etapa humana proibida desde 08/10. Discussão do CPC (27/09/2026, "construa coletores automáticos, pode até trocar a fonte"). Focos (§6a, 15–16/10/2026): 35.850 linhas no CSV, 569 do AQUA_M-T; em 16/11 o anual de 2026 deu 404 e a série ficou sem 29/06 a 16/09 nas 27 UFs, e o mensal completou a janela. Último CSV diário (09/11/2026): o do dia corrente nascera só com cabeçalho em 29/09. Avisos do INMET (24/09/2026): o detalhe por aviso vinha na resposta e era descartado na agregação.
- **`julgar_saude.py` (25/11/2026).** Grupo condutor (02/10/2026): faltava em `RE_COORDENACAO`, e a Portaria 764/2026 da PB (GC El Niño/PB) passava sem degrau. Sigla da SES (A5-02, 08/10): uma regex só, com `re.I`, casava "meses", "fases", "doses"; um comitê sem a saúde pontuava F2 = 100 por "a cada dois meses". Considerando (MT): a única menção à Defesa Civil estava num considerando sobre o S2iD e dava F2 = 100. Exceção de autoridade (editoria, 01/10/2026, 16h UTC): a régua do Legal recusara 14 dos 27 planos estaduais de saúde. Backspace (05/10/2026): dois bytes 0x08 no lugar de `\b`, vindos de heredoc em 01/10, deixaram "SES-XX" morta por quatro dias; achado pelo portão de escrita portável. Host (A5-01, causa e): contar partes recusava `mosquito.saude.es.gov.br`, `cvs.saude.sp.gov.br`, `antigo.saude.sc.gov.br`. Saúde/BA (08/10): sem a lista de serviço, `saude.es.gov.br` era lido como municipal. F1 (A5-03, 08/10): a Sala de Situação da Defesa Civil de MG saía F1 = 100 e o comitê climático de SP F1 = 45. Autoria (A5-03): recusava a Portaria 0666/2024 da SES, assinada "O SECRETÁRIO". Risco no título (01/10/2026): um plano de sarampo de 2019 da SES-MG foi promovido instrumento e coordenação de MG; exigir o risco em qualquer lugar casou "dengue" num diagnóstico diferencial em 77 mil caracteres. Data do cabeçalho (A5-37, 12/10): a Res. SESA 680/2008 do PR saía com 03/06/1987, data da lei citada; `data_do_cabecalho` só era chamada pelo autoteste. Trilha da estrutura (central, 25/10/2026, por delegação da editoria). Município (25/10): o plano de arboviroses de Itapemirim e o guia do CIEVS de Manaus viravam da SES. Plano como plano (01/11, PI/SESAPI): a etapa 2 tomava a Lei 9.071 e o Decreto 18.142/2019 por "o ato"; J1: o PDF de 200 mil caracteres do PI saía `resposta`. MA (15/11): notícia de capacitação de 2024 entrava como o plano; MA e SE caíam em `fora_do_objeto`. MS (16/11): plano de seca de 06/2025 subia como NOVO. Rede (F68, 16/10; 18/11): o atalho local de host mudo tratava muro como rede e saiu. PI (03/11): `portal.pi.gov.br` sem resposta em TCP 443.
- **`atualizar.py` (27/11/2026).** Cadência: a publicação passou de segunda para domingo, 0h de Brasília (editoria, 20/09/2026); a rodada de sábado 22h40 carimbava domingo porque `date.today()` é UTC no runner (§118), e a data passou a ser fixada no início, no fuso da redação. A guarda de duplicidade lia `meta.json`, que o publicador carimba todo dia, e encerrava a rodada de domingo em 90 s (22/10/2026: financiamento parado em 12/10). Teto por etapa (23/09/2026): a rodada ficou 45+ min num passo sem `timeout`, herdando as 6 h do GitHub, e segurou a fila o dia inteiro. Flush (21/09/2026, §124): os cabeçalhos de etapa saíam juntos no fim, e "[aviso] iri_plume" passou despercebido. Linha de saúde por etapa (30/09/2026): só o invólucro do `_coletor.yml` registrava, e financiamento e saúde não apareciam no painel. Sinais de risco saíram daqui para `noturno_sinais.yml` (F81, 08/11/2026: commit de 33 caminhos recusado); o derivado `monitor_saude.json` ficava até seis dias atrás do sinal (18/09/2026). `--simular-declarado-nacional` saiu em 21/09/2026 (camada declarada permanente). Diários consorciados entraram em 25/09/2026 (§217/§223). Saúde observada foi para `noturno_saude.yml` (F40, 11/10/2026). `coletar_espin` e `coletar_siconfi_182` existiam sem chamador até 26/09/2026 (§234). Querido Diário: a consulta em lote devolveu 8.165 zeros uniformes em 03/09/2026, suspensa em 06/09 e liberada em 28/09 com um território por chamada. Ordem: o carimbo depois dos portões parou a publicação duas vezes em 01/10/2026; o corte só avançava quando as transferências mudavam e ficou em 10/09 durante o período eleitoral (30/09/2026). Geradores de `gerado_em` rodavam antes do carimbo e ficavam um dia atrás (10/09/2026, portão 12). Fallback estático "—" sem JavaScript (16/09/2026, handover urgente).
- **`verificar_consistencia.py` (28/11/2026).** Caminhos relativos ao arquivo desde 26/08/2026 (o caminho absoluto do sandbox quebraria o portão na Action). `percentual_uf.json` passou a ser recalculado de `municipios.json` em 26/08/2026 (edição sem `recalcular_mare.py --write` passava); a contagem virou a do motor em 17/11/2026. Componentes renomeados em 30/09/2026 (`estado` e `antecipacao` saíram). Figuras: portão de 27/08/2026 (caso chartAreas/COBRADE), migrado para `defesa-civil.html` e `data/consist.json` em 31/08/2026; a tabela COBRADE de `saude.js` saiu em 25/10/2026. Selos, feeds, dados abertos e nomenclatura das faixas entraram em 31/08/2026 (quarta renomeação, METODOLOGIA e site divergiam sem alarme). Natureza dos instrumentos estaduais: revisão de 29/08/2026 (AC/PE, ato de resposta pontuado como ex-ante; MS e AM legítimos). Segredos: achado C10 do auditor, 30/08/2026. `mudancas.html` isenta das datas literais em 03/10/2026. Congelamento: a v3.1 mudou nove UFs de faixa com o hash verde (30/09/2026), e a fórmula entrou no hash; C26 (23/09/2026) exigiu errata encadeada; §202 barrou `efeito_por_uf` vazio por omissão. Conjuntos copiados (canais §222, decisões DOM §213, 86 execuções reprovadas) passaram a vir de quem produz em 25/09/2026. A checagem de `cobertura_qd` nunca disparava (11/10/2026, A3-15) e virou vocabulário fechado. `plano_nomeado` (08/10/2026, D1, §104): crédito 0 sem mudar `CRED_POP`.
- **`coletar_edicoes_doe.py` (30/11/2026).** Termos: a mesma lista do funil (`coletar_saude_estadual`) para que canal 1 e canal 2 não dessem dois resultados sobre o mesmo estado. Contexto de sigla (02/10/2026, PB): a extração partia "SOLUÇÕES" em "SOLU COES" e a sigla virava palavra solta em tabela de licitação; contexto de termo (02/10/2026, MS): "Plano de Contingência do Sistema E-TFD" e um "Comitê Intersetorial de Acompanhamento" alheio entraram como pista. Declaração de emergência em saúde (17/10/2026, HANDOVER_RESPOSTA_SANITARIA §1.3): o COE "de Emergência em Saúde Pública" é citado sem declarar nada. Termos do Legal (30/10/2026, central, PARA A A3): o canal 2 só procurava saúde e o El Niño em comitê, gabinete ou plano nunca chegava ao registro estadual. Padrões conferidos: PB pela central (02/10); MS na edição 12.270 de 03/09/2026, arquivo pelo número (por data dava 404, 02/10); PA (run 39019929474, 10/09 com 209 p.), RO (run 39022687465, 399 e 488 p.; lista também DOE-EXTRAORDINARIO e SUPLEMENTAR), RN (runs 39023131710 e 39023721853), RR (run 39024168986, 170 p.), todos em 17/10/2026; PE (06/11/2026): REST da CEPE em 401, armazenamento `cepebr-prod` conferido na edição de 08/07/2025 (nº 121), maio de 2026 abria lá e outubro/novembro não, as recentes abriam no portal (17/10, nº 192; 04/11); run 42262941313: 72 edições de 30/06 a 06/11, toda segunda ausente, edição de sábado em 23/05/2026 (nº 92). Régua de tamanho (02/10/2026, AP): 200 em 70 datas com o mesmo arquivo de 2.016 bytes e uma página; seriam 70 "consultado sem achado". Recusa como lacuna (A5-08, 10/10/2026). 404 como rota não descoberta (17/10/2026, HANDOVER_ROTAS_DOE §0.1): 17 diários sem recusa pareciam fechados. Recusa por endereço (06/11/2026, PE). Cobertura em vez de contagem (auditoria de 17/10). pypdf primeiro (17/10/2026): o pdfplumber primeiro não cabia no prazo do elo nas edições de 200 a 500 páginas (PA, RO). %%EOF (19/10/2026, RJ/IOERJ): bytes da assinatura depois do último %%EOF faziam a edição sair com 0 página. Âncora vizinha: da outra ordem, a janela de oito não alcançava dois meses de deriva; MG recusava parte das datas com 401 (17/10/2026). Caderno repetido (17/10/2026, CE, 08 e 09/07). Livro de fontes por DOE (14/10/2026, ciclo de 15 dias). Ordem da recuperação (23/11/2026): pela população o prazo cortava em PI, e MS, RO e RR ficaram sem edição desde 11–12/11 enquanto AL relia 167 edições. Contagem de casos do autoteste: o total era um literal e envelhecia.
- **`scripts/validar_workflows.py` (02/12/2026).** Chave duplicada: um `env` duplicado quebrou a rotina em 03/09/2026 (o pyyaml aceita, o GitHub recusa). Teto por job (23/09/2026): a rodada diária ficou 45+ min presa numa fonte sem resposta, herdando as 6 h do GitHub com `cancel-in-progress: false`; o teto é por job porque passo sem teto dentro de job com teto ainda termina. `bash -n` (30/09/2026): `if/else` com dois `else` passou pelo pyyaml e pelo GitHub e só quebrou no runner. `run` com `with` (04/10/2026, 20:30): o tique oportunista entrou no meio do `actions/setup-python`; `busca_web_cadencia.yml` e `auditoria_seguranca.yml` apareceram com o caminho no lugar do nome e cinco runs de zero jobs entre 13:40 e 14:29 BRT. `secrets` em `if` (04/10/2026): `pacote_do_blog.yml`, visto pelo painel dos temporizadores. Lista do commit (23/09/2026): o `git add` da rodada nomeava só `index.html` e `defesa-civil.html`; a Saúde serviu 31,8 em vez de 32,5 e "17 estados" em vez de 20 por duas rodadas. Assunto declarado (§237, 26/09/2026; defeito visto em §213, §222, §226): subconjunto escolhido a olho custou um ciclo de CI em 23/09. Grupo condicional (§259, 27/09/2026): reposição das 15h30 ficou `pending` atrás da rodada das 13h14. Minuto (§272, 28/09/2026): publicador e busca web no mesmo minuto, um lendo enquanto o outro commita. Cancelamento (05/10/2026): `diarios / coletar` cancelado às 01:14:09 UTC; a API não diz quem cancela, e a varredura de 05/10 não achou cancelamento automático. Expressão vazia (05/10/2026): o comentário que ilustrava a lição de 04/10 rejeitou o `_coletor.yml` e parou a corrente desde 09:10 UTC; a primeira versão da trava não escapava o `$`, e outra acusava `format`. Input não declarado (05/10/2026): `inputs.scripts` no `_coletor.yml` sumiu com o funil do verificador de imprensa. `| tee` (08/10/2026, A2-01/A2-16/A7-01/A7-09): a guarda da janela respondeu "pode coletar" de 06 a 08/10, 96 commits fora da janela; `consolidar_noite.yml` chamou script que só existia no ramo. F40 (11/10/2026): o passo `janela` foi ao job vizinho em 08/10 e `coletar_saude.py` parou em 26/09 sem vermelho. F42 (11/10/2026): "Unauthorized" do Netlify das 10:00 às 18:00 UTC com publicador verde. F67 (16/10/2026): OpenAQ três semanas em `aguardando_credencial` com a chave cadastrada. F86 (15/11/2026): envio de evidências de 2 GB falhou e o juiz foi pulado seis vezes numa noite.
- **`recalcular_mare.py` (03/12/2026).** `PESO_DOC` (§200, 24/09/2026): `plano_antigo` foi de 0,7 a 1,0 também aqui, porque o dicionário serve de peso em `teto_ativo` (analise_sensibilidade.py) e o 0,7 subestimava o teto e contradizia o §196. Correção B (26/08/2026): decreto saiu de `PESO_DOC` como regra estrutural, senão cada decreto novo da busca de segunda-feira voltaria a pontuar 0,4. §196 (24/09/2026): a régua deixa de perguntar quando o plano foi publicado e pergunta se existe e está vigente. §202 (24/09/2026): escada municipal nas proporções da estadual (NOVO 100 · READ 65 · VIG 45, §30); `plano` segue 1,00 porque ausência de verificação não é ausência de documento (v2.2.4, §2.1), `plano_antigo` segue 1,00 para não reverter o §196 por reinterpretação; consequência declarada: o índice tende a baixar conforme os documentos forem lidos. Estrutura (13/11/2026): a classificação passou ao dado porque o Decreto RR nº 41.444-E, de 31/08/2026, ficou dois meses sem chegar ao índice. v3.1 (30/09/2026): o tempo sai da nota (a lei exige plano existente e atualizado, não antecedência; corte de 30 dias e âncora nacional não sustentáveis, E5d; correlação 0,56 entre estadual e antecipação, E4); a estrutura, que desde 04/09 era metade do componente estadual, passa a valer por si; a escala foi escolhida entre três em 30/09; "atualizado" lido de `data/estados.json` em 30/09. D2 (A3-02, 08/10/2026): a subtração usava só `PESO_DOC` e creditava duas vezes `estrutura` e `coberto_estadual`. C5/§3.9: camada declarada ativada em 21/09/2026; A3-05 (08/10): a cópia que alimentava o PDF público divergia. §13 (29/08/2026): 12 pares de UFs a menos de 2 pontos, amplitude mediana p5–p95 de 7 posições (auditoria de 29/08, §6). Portão 17 (21/09/2026): `lin.mean()` dos valores crus deu 45.1 contra 45.2 da tabela pública quando a camada declarada (§137) mexeu na nota. A3-03 (08/10/2026): a fila de citação incompleta estava parada desde 02/09, 145 registros congelados (Rio Branco como `plano` quando era `nao_verificado`). Varredura do QD: §121 (20/09/2026) — a conta procurava "sem edições", string que nunca existiu, e a cortina afirmou 3.180 municípios com menção quando eram 153; §280 (28/09/2026) — a definição por exclusão pôs 87 `sem_edicao_no_periodo` (§194) nas menções, e o número caiu de 347 para 260 quando virou positiva; 29/09/2026 — vinte municípios sem diário indexado não tinham linha de log, o resumo contava 5.021 contra 5.041 e o portão de paridade (§256) reprovava a `main`; 30/09/2026 — log ilegível passou a ceder à cobertura. Definição do índice (16/10/2026, central). Selos (31/08/2026): sem regravá-los, o portão selo×índice revertia toda mudança legítima. Paralelo v3.2 (A3-12, 08/10/2026): a decisão de 05/10 estava no CHANGELOG sem cálculo que a sustentasse.
- **`juiz.py` (03/12/2026).** Versões do codebook: 1.1 (28/09/2026) — a Etapa 4 passou a exigir verbo e instrumento vizinhos: o verbo solto `institu[ií]` promoveu quatro registros falsos de cinco na primeira passada real (Salto/SP, Apucarana/PR no "Comitê Gestor do Programa Sandbox", Goiânia/GO com data de 21/08/1959, sem termo de plano nos 20.000 caracteres; Alagoinhas/BA num "Plano de Contingência / PGR" exigido de licenciado privado); o único verdadeiro, Serra/ES, tinha "Fica instituído o Plano Municipal de Proteção e Defesa Civil". 1.2 (03/10/2026, editoria) — plano publicado sem ato de aprovação conta no degrau que a leitura indicar, com três condições; a versão subiu para alcançar as recusas por `citacao_incompleta` e `autoridade_nao_confirmada`. 1.3 — duas das cinco promoções em sessenta pistas eram notícia institucional no domínio do ente: a URL tem de ser o documento. 1.4 (09/10/2026, lote 2) — atribuição pelo domínio do ente, fronteira de palavra, recorte no texto colapsado e corte de 20.000 depois do recorte (A1-16, A1-20: 185 das 197 recusas `ente_nao_confirmado` do 1.3 leram diário truncado; A1-03: o cabeçalho ancorado em `^…$` devolvia a edição inteira em 5.499 de 5.499 decisões, e a lei de rua do topo virava a citação do plano em Sobral/CE). 1.5 (14/10/2026) — nome do ente como palavra inteira com maiúscula e autoridade da esfera do ente ("Secretaria de Vigilância em Saúde" fez de uma nota técnica do MS o ato de Primavera/PA). 1.6 (15/10/2026) — plano sem ato só no domínio do próprio município (Cubatão/SP, relatório do BNDES) e plano de setor não é o do município (Toledo/PR, METODOLOGIA §222). 1.7 (24/10/2026) — repositório estadual declarado (ES, SE, RS). 1.8 (29/10/2026) — J1–J7, J10, J11 e J15 do rejulgamento de 26/10 viram o juiz (MARÉ Legal nacional 40,2 → 40,7 medido em 28/10); 30/10 — J14, J16, J19 e J20; J8 e J9 seguem em `propostas`. Sem subir a versão: J21 (15/11/2026, 39 documentos rejulgados por `--urls-de`) e a minuta lida só no cabeçalho (17/11/2026, 29 pistas por `--ids`; o Rio de Janeiro, 2025/2026, fora recusado por "permitindo sua consulta pública" no corpo). Etapa 5: refinamentos de 03 e 22/09/2026 (um teste com Salvador travou pela família da UF); A1-26 (09/10/2026): "secagem de grãos" virava seca, "fogo de artifício" fogo, "cheirava" cheia. LAI (04/10/2026): os quatro primeiros documentos, de AM e RO, chegaram por e-mail do órgão, sem endereço público. A1-09 (09/10/2026): "Bom Jesus" existe em seis estados e passava com uma nota. Fonte oficial fora de `.gov.br`: o Decreto RJ 50.357/2026 (ioerj.com.br, 10/11/2026) e o plano do Rio (`prefeitura.rio`, 17/11/2026) saíam `sem_documento_primario` sem ser baixados. Mogi Guaçu/SP (03/11/2026): lida inteira, cada etapa passava num ato diferente e o plano de frio virou plano de 2021.
- **`coletar_diarios_municipais.py` e `coletar_diarios_consorciados.py` (03/12/2026).** QD: o host antigo (queridodiario.ok.org.br/api) respondia 302 a cada chamada em 21/09/2026 (configuração de produção em okfn-brasil/querido-diario-deployment). §194 (24/09/2026): de três para nove frases, medidas contra os 134 planos do banco — "plano de ação" casava com zero (Teresina publica "Planos de ação"), ficavam de fora o "Plano Operacional de Enfrentamento à Estiagem" (Manaus), o "Plano Preventivo de Chuvas de Verão" (São Paulo) e PLANCON/PLAMCON/PLACON. §123 (21/09/2026): PI estava em `por_uf` (21,0) e fora da lista curada; com rank fixo 99 a ordem das ausentes era indefinida. §213: `sem_edicao_no_periodo` ficou de fora da lista do `log_busca` (matou a varredura) e da do `verificar_consistencia.py`. §212 (25/09/2026): o acerto em cache regravava `cobertura_qd.json` (418 kB) e `verificacao_municipal.json` (2 MB), cerca de 13 GB de E/S nos 3.428 municípios; sem lote, 2.965 municípios regravavam o log (20 MB) e o livro (12 MB), o mesmo arquivo corrompido em 21/09. Dedup (21/09/2026): Ouro Branco/AL, decreto 021/2026, duas pistas idênticas com dois dias de diferença. Consorciados: nove entidades lidas do `<select>` em 26/09/2026, calendário testado em 24 e 25/09 com token real; os dois slugs da Bahia chamados de "fonte fora do ar" em 25/09 tinham publicação encerrada, e saíam como "0 dia(s) com edição, 0 erro(s)" (MG, GO, CE, PR, RS e RN entregavam). A6-01 (08/10/2026): `find` do número atribuía o decreto ao município errado em 31% dos casos ("31" num CNPJ, "633" numa data). A3-08 (08/10/2026): trocar o significado de `data` duplicaria os 97 eventos gravados. 29/09/2026: a chave pelo nome do PDF ("CORACAO DE JESUS") nunca casava com o do IBGE e gerou 14 duplicatas na `main`. Gravar por fonte (25/09/2026): cerca de duas horas por fonte. §276 (28/09/2026): data fixa no YAML virou revarredura de meses e consumiu 87 dos 90 min do job, que foi cancelado.
