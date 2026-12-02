# 📡 Radar de Leilões

> O radar vende **decisão**, não listagem: transforma editais dispersos em lotes comparáveis,
> já com desconto real, estado de conservação e risco jurídico avaliados.
> Recorte: imóveis e veículos em **ES, MG e BA**.

Este repositório tem o MVP descrito no *Plano estratégico e MVP* (24/11/2026). Ele cobre a
**Fase 1, "Base"** (esquema de dados, captura diária e primeira fonte no ar) e já traz a estrutura
das fases 2 e 3 (nota de conservação por IA, risco jurídico e resumo diário).

## O que já funciona

| Parte | Onde | Situação |
|---|---|---|
| Esquema de dados (campos comuns + imóvel + veículo + conservação + risco) | `radar/schema.sql` | ✅ |
| **Histórico append-only** de preço e status desde o 1º dia | tabela `lot_observations` | ✅ |
| **Caixa**: CSV oficial por UF, com cerca de 1.970 imóveis em ES/MG/BA | `radar/sources/caixa.py` | ✅ captando ao vivo |
| **Portal Zuk**: bancos (Itaú, Santander, Bradesco), securitizadoras e TJs, com ocupação e matrícula lidas no detalhe | `radar/sources/zuk.py` | ✅ ao vivo (1ª página por UF; o robots.txt proíbe o "carregar mais") |
| **Mega Leilões**: imóveis e veículos, judiciais e extrajudiciais, com avaliação e sinais da matrícula | `radar/sources/mega.py` | ✅ ao vivo |
| **Detran-BA**: editais e **cada veículo do Anexo I** (modelo, ano, cor, conservado/sucata, lance), sem placa/chassi/Renavam | `radar/sources/detran_ba.py` | ✅ ao vivo |
| **ES Leilões**: viaturas da Polícia Civil, bens de prefeituras do ES e lotes já arrematados com **lance vencedor** (preço realizado), sem o nome do arrematante | `radar/sources/esleiloes.py` | ✅ ao vivo |
| **Automóveis e motocicletas**: classificação moto / automóvel / caminhão | `radar/vehicles.py` | ✅ |
| **Relatório para clientes**: e-mail elegante com destaques, ranking por UF e agenda | `radar report`, `radar/templates/report.html` | ✅ |
| Captura diária: novos, alterados, **encerrados** (sumiram da fonte) | `radar/pipeline.py` | ✅ |
| Monitor de fontes: falha, zero lotes, **queda brusca de volume** | `radar health`, página `/fontes` | ✅ |
| Risco jurídico: sinais automáticos do edital + fila de revisão do advogado | `radar/risk.py`, `radar review` | ✅ (critérios iniciais, a calibrar) |
| Nota de conservação A–D por IA, com justificativa, evidências e "sem informação suficiente" | `radar/conservation.py` | ✅ (precisa de `ANTHROPIC_API_KEY`) |
| Painel web com filtros por desconto, preço, risco e conservação | `radar serve` → http://127.0.0.1:8000 | ✅ |
| Perfis de alerta + resumo diário por e-mail e texto para WhatsApp | `/perfis`, `radar digest` | ✅ (envio por SMTP opcional) |
| API JSON (embrião do feed B2B) | `GET /api/lotes` | ✅ (falta a chave de acesso) |

## Como rodar

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

radar capture                 # baixa a Caixa para ES, MG e BA
radar capture --uf ES --file tests/fixtures/caixa_ES.csv   # ou a partir de um arquivo local
export ANTHROPIC_API_KEY=...  # opcional: nota de conservação
radar grade --limit 20        # avalia primeiro os 20 lotes de maior desconto
radar serve                   # abre o painel
radar capture --source all    # todas as fontes
radar digest                  # gera o resumo diário em data/digests/ (ou envia por SMTP)
radar report --to cliente@exemplo.com   # relatório completo com fotos (SMTP)
radar daily                   # rotina completa, para o cron
pytest                        # testes
```

Cron sugerido (todo dia às 6h): `0 6 * * * cd /caminho && .venv/bin/radar daily >> data/daily.log 2>&1`

Variáveis de ambiente: `RADAR_DB` (padrão `data/radar.db`), `RADAR_MODEL`, `RADAR_CONTACT_EMAIL` (botão do relatório),
`ANTHROPIC_API_KEY`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` e `SMTP_FROM`.

## Três ferramentas independentes

| Radar | Fontes | Recorte | E-mail |
|---|---|---|---|
| **Radar Leilões Imóveis** | Caixa, Portal Zuk, Mega Leilões | ES inteiro + entorno de São Mateus (MG/BA) | próprio (`RADAR_EMAIL_IMOVEIS`) |
| **Radar Leilões Automóveis** | Detran-BA (veículo a veículo), ES Leilões, Mega Leilões | ES inteiro + entorno de São Mateus | próprio (`RADAR_EMAIL_VEICULOS`) |
| **Radar Leilões Eletrônicos** | Kwara, Mega Leilões (bens de consumo) | todo o Brasil; **novos**, **seminovos/reembalados** e **devoluções de alto risco** (mercado ≥ R$ 1.000 e desconto ≥ 70%) | próprio (`RADAR_EMAIL_ELETRONICOS`) |

A captura roda uma vez por dia para todas as fontes; cada radar gera o seu relatório, o seu PDF e o seu e-mail
(`data/relatorio/<radar>/`). Sem `RADAR_EMAIL_*`, todos vão para `RADAR_EMAIL`/`RADAR_CONTACT_EMAIL`.

**Regra "só novos" (eletrônicos, `radar/eletronicos.py`):** o lote precisa de evidência positiva (novo, lacrado,
na caixa, sem uso, queima de estoque) e nenhum sinal de uso (logística reversa, "no estado", seminovo, vitrine,
defeito, avaria, bloqueado...). Na dúvida, fica de fora.

## Rotina diária e envio automático

| Dia | Modo | O que faz | E-mail |
|---|---|---|---|
| Segunda | `completo` | Varredura completa de todas as fontes (detalhes, anexos dos editais) | Panorama + **PDF** |
| Terça a sexta | `atualizacao` | Captura e compara com o envio anterior | Só novidades: imóveis e veículos novos, quedas de preço, encerrados |
| Sábado | `semanal` | Compila a semana desde segunda 00h | Resumo semanal + **PDF** |
| Domingo | — | Não roda | — |

```bash
radar rotina                     # escolhe o modo pelo dia (horário de Brasília)
radar rotina --modo semanal      # força um modo
radar rotina --radar eletronicos # só um dos radares
scripts/rotina_agendada.sh       # versão da tarefa agendada: restaura e salva o histórico no branch radar-dados
```

A rotina grava `data/relatorio/manifest.json` com assunto, HTML, texto, fotos e PDF. O envio é feito pela
tarefa agendada no Claude (Gmail conectado) ou por SMTP (`radar rotina --to email@...` com `SMTP_*` configurado).
O histórico (≈400 KB compactado) fica no branch `radar-dados`, num único commit sobrescrito a cada dia.

## Parâmetro geográfico do cliente

O relatório cobre **todo o Espírito Santo** e, em **MG e BA, só os municípios a até 300 km de São Mateus**
(linha reta). Cada lote guarda `distance_km` e `in_area`; a distância é usada só no filtro e não aparece no relatório.
A captura continua completa: o filtro vale para o relatório e os destaques, então dá para mudar a região sem recapturar.

```bash
export RADAR_CIDADE_BASE="São Mateus" RADAR_UF_BASE=ES RADAR_RAIO_KM=300 RADAR_UFS_INTEIRAS=ES
radar regiao      # recalcula distância e área de todos os lotes
radar report      # e-mail + PDF (data/relatorio/)
```

Coordenadas dos municípios: IBGE, via conjunto aberto `kelvins/municipios-brasileiros` (MIT), em `radar/data/`.

## Relatório (e-mail + PDF)

- `radar/templates/report.html`: e-mail ônix e dourado, em tabelas com estilos inline (Gmail/Outlook/celular), com fotos inline.
- `radar/templates/report_pdf.html`: PDF A4 de 9 páginas (capa, radar da região, 8 destaques, ranking, agenda de veículos, método e contracapa).
  Fontes embutidas: Playfair Display e Inter (licença OFL, em `radar/assets/fonts/`).
- O PDF é renderizado pelo Chromium do Playwright (`radar/assets/render_pdf.js`), por isso precisa de Node.js com `playwright`.

## Para adicionar uma fonte

1. Crie `radar/sources/<nome>.py` com uma classe `Source` que implementa `fetch(scope)` e devolve objetos `Lot`.
2. Registre a classe em `radar/sources/__init__.py`.
3. Antes de ligar a fonte, confira o checklist em [`docs/fontes.md`](docs/fontes.md).

---

## Sugestões para aperfeiçoar o plano

Estas ideias surgiram enquanto eu transformava o plano em código. Estão em ordem de impacto.

### 1. Comece a guardar o "preço realizado" agora, mesmo antes de vender esse produto
Concordo com a sua aposta final, e por isso ela já está no esquema. A tabela `lot_observations` é
append-only: grava cada queda de preço, cada reabertura e o dia em que o lote **sumiu** da fonte.
Na Caixa, um lote que sai da lista quase sempre foi vendido. Um lote que volta com preço menor
indica que a praça anterior fracassou. Com 6 a 12 meses de histórico, o radar consegue responder:
*"imóveis em Vila Velha com desconto acima de 40% costumam ser vendidos em quantos dias?"*.
Hoje quase ninguém tem essa resposta. **Ligue o `radar daily` no cron o quanto antes**, porque
cada dia sem captura é um dia de histórico perdido.

### 2. Use a Caixa como fonte nº 1
O plano põe a Caixa na camada 1, com captura "média". Na prática ela é a fonte mais fácil:
publica um **CSV oficial por UF** com preço, avaliação, desconto, modalidade e link. Não precisa
raspar HTML nem enfrentar bloqueio de robô, e o risco de termos de uso é baixo. Com ela, o
**Portão 1 fica praticamente cumprido**. Prefira fontes assim (arquivo ou feed oficial) a portais
que bloqueiam robôs.

### 3. Trate risco jurídico em duas camadas
- **Automática (já feita):** sinais no texto, como *ocupado*, *penhora*, *usufruto*, *ação judicial* e dívidas acima de 10% do lance.
- **Humana:** todo lote de risco "alto" ou com lance a partir de R$ 300 mil cai numa fila de revisão. A revisão do advogado nunca é sobrescrita pela captura seguinte.

Também criei o nível **"sem informação"** para o risco, além de A–D/"sem info" na conservação.
Um imóvel da Caixa sem nenhuma menção a ocupação **não** é risco baixo, é risco desconhecido.
Mostrar isso com honestidade é o que diferencia o radar de um listão.

### 4. A nota por IA precisa ser barata e verificável
- Só reavalia quando o conteúdo do lote muda (`content_hash`) e começa pelos maiores descontos.
- Sempre devolve **justificativa e trechos literais** do edital como evidência.
- A descrição da Caixa no CSV é curta: área, quartos, vagas. Por isso, muitos lotes vão receber
  "sem informação suficiente", e isso está certo. O ganho real da IA vem quando o radar ler o
  **PDF do edital e as fotos** da página de detalhe. Esse deve ser o próximo passo da Fase 2.

### 5. Ajustes no produto e na monetização
- **Desconto real ≠ desconto anunciado.** Calcule também o "desconto líquido": lance mínimo + ITBI
  (cerca de 2–3%) + registro + dívidas de IPTU e condomínio + custo estimado de desocupação. É
  essa conta que o investidor faz de cabeça, e o radar pode fazê-la por ele.
- **Pré-venda antes de mais fontes (Portão 3):** use o próprio resumo diário como produto de teste.
  Mande grátis por 2 semanas para 30 investidores de ES/MG/BA e depois ofereça a assinatura.
- **Relatório de risco por lote** é o produto de maior margem e o que mais aproveita a sua
  vantagem jurídica. Vale testá-lo antes do B2B.
- Mantenha a regra do plano: **nunca** cobrar comissão sobre arremate nem intermediar lance. Isso
  já está no rodapé de todas as páginas e e-mails.

### 6. LGPD e confiança
- O esquema **não tem** campo para nome ou CPF do executado, e isso é de propósito.
- "Alertas por nome de executado" (um dos horizontes do plano) só deve existir para **clientes do
  escritório**, com base legal definida e fora do produto público.
- Cada lote guarda o link da fonte oficial e o selo "fonte verificada". Só entram fontes com
  leiloeiro identificado, o que protege o assinante contra sites falsos de leilão.

### 7. Ponto pessoal antes de constituir a empresa
O plano já lista o seu vínculo como servidor municipal. Confirme no estatuto do município se é
permitido participar como sócio ou administrador. Se houver restrição, uma saída comum é ser
sócio quotista sem administração, mas isso precisa ser checado no caso concreto.

## Próximos passos (alinhados aos portões)

- [ ] **Portão 1:** rodar `radar daily` num servidor (pode ser uma VPS barata) e acumular histórico.
- [ ] Ler a página de detalhe da Caixa: fotos, matrícula, se aceita financiamento e regras de despesas.
- [ ] Mais 4 fontes de imóveis em ES/MG (leiloeiros judiciais do TJES/TJMG e portais da camada 1).
- [ ] **Portão 2:** nota de conservação com fotos e PDF do edital.
- [ ] Cálculo do desconto líquido.
- [ ] Envio do resumo por WhatsApp (API oficial do WhatsApp Business).
- [ ] **Portão 3:** página de pré-venda e 10 pessoas dispostas a pagar.
- [ ] Veículos: Detran ES/MG/BA, Receita Federal e PRF.
