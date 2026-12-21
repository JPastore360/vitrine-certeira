# Vitrine Certeira — conversões, comissões e autopromoção

## Objetivo

A decisão de promoção deve ser orientada por pedidos e comissões, não apenas por visitas. O site continua público e estático; números de vendas, comissões e relatórios individuais permanecem fora do site e fora do GitHub Pages.

## O que já está ativo

- O GA4 da Vitrine registra o evento personalizado \`affiliate_click\` para cliques em links de afiliado.
- O catálogo automático da Shopee seleciona até 10 produtos novos por dia e aplica filtros de vendas, avaliação, comissão positiva, imagem, preço, link e duplicidade.
- O workflow executa validação SEO antes de publicar as páginas e o sitemap.
- O painel local abaixo foi adicionado para consolidar pedidos, vendas e comissões dos relatórios dos marketplaces.

**Limite de atribuição:** o GA4 mede a saída do visitante da Vitrine para o marketplace. Ele não confirma que a pessoa comprou lá. Não envie um evento \`purchase\` fictício ao GA4. A confirmação deve vir dos relatórios oficiais de afiliados.

## Fontes de conversão

### Shopee

No Portal do Afiliado, use:
- **Relatório > Relatório de Vendas** para pedidos e status.
- **Relatório > Relatório de Cliques** para cliques, filtros e Sub_id; o portal permite exportar esses dados para Excel.

A Shopee diferencia pedidos não pagos, pendentes, concluídos e cancelados. Trate comissão estimada como provisória; dê maior peso à comissão validada/concluída.

Central de ajuda oficial:
- https://help.shopee.com.br/portal/10/article/127648
- https://help.shopee.com.br/portal/10/article/163052
- https://help.shopee.com.br/portal/10/article/127718

### Mercado Livre

Crie etiquetas no Portal do Afiliado para separar origens/campanhas. A documentação oficial informa que as etiquetas permitem comparar cliques, produtos vendidos e ganhos. Use nomes consistentes, por exemplo \`VC_SITE\`, \`VC_TECH\`, \`VC_CASA\` e \`VC_AGRO\`; associe a etiqueta no momento de gerar cada link.

Referências oficiais:
- https://www.mercadolivre.com.br/l/afiliados-conheca-seu-publico
- https://www.mercadolivre.com.br/l/afiliados-crie-etiquetas

Não altere automaticamente links existentes: gere links etiquetados no portal e substitua apenas depois de validar que continuam abrindo a oferta correta e preservam a atribuição.

### Amazon Associados

Use o relatório de Pedidos, Ganhos e Resumo por Tracking ID. Crie IDs distintos para separar o site e, quando fizer sentido, cada campanha/canal. Compare itens enviados e comissões, não apenas itens pedidos.

Referências oficiais:
- https://affiliate-program.amazon.com/welcome/topic/reports
- https://affiliate-program.amazon.com/help/node/topic/GK5TZZ4AWML2QSLA

## Painel privado de conversões

1. Copie \`templates/affiliate-performance-template.csv\` para \`data/private/affiliate-performance.csv\`.
2. Preencha o CSV com dados exportados dos programas de afiliados, mantendo cliques e pedidos no mesmo intervalo e na mesma granularidade.
3. Para importar mais de um arquivo normalizado, passe cada arquivo com \`--input\`.
4. Execute:

\`\`\`bash
python scripts/analyze_affiliate_performance.py
\`\`\`

O relatório é criado em \`reports/private/\`:
- \`affiliate-performance.html\`: painel visual local.
- \`affiliate-performance.json\`: dados e recomendações para automação futura.
- \`affiliate-recommendations.csv\`: classificação de produtos/campanhas.

Para abrir outro arquivo:

\`\`\`bash
python scripts/analyze_affiliate_performance.py --input caminho/relatorio-normalizado.csv
\`\`\`

A pasta \`data/private/\` e \`reports/private/\` estão ignoradas pelo Git. **Nunca remova essas regras nem envie exportações de vendas ou comissões ao repositório público.**

### Colunas do modelo

O cabeçalho está em português. Use uma linha por produto/campanha e período. Quando o relatório de cliques e o relatório de pedidos forem separados, alinhe os registros usando o mesmo produto, Sub_id, etiqueta ou Tracking ID. Se a plataforma só fornecer dados agregados por campanha, deixe o produto vazio e preencha campanha/canal.

Não misture linhas de total geral com linhas detalhadas do mesmo relatório, pois isso duplicaria os resultados.

## Como o motor recomenda

- **Amostra insuficiente:** menos de 20 cliques; ainda não toma decisão.
- **Priorizar divulgação:** comissão confirmada com volume de cliques suficiente.
- **Acompanhar validação:** há pedidos ou comissão estimada, mas a comissão ainda não está confirmada.
- **Investigar cancelamentos/devoluções:** a taxa de cancelamento chega a 20%.
- **Revisar oferta, preço, imagem e chamada:** houve volume de cliques, mas nenhum pedido/ganho.

O sistema não apaga produtos por poucos cliques e não confunde comissão estimada com dinheiro confirmado. A classificação coloca primeiro produtos com comissão confirmada; estimativas ficam em uma faixa provisória e nunca superam ganhos confirmados apenas por terem valor bruto maior. Produtos com cancelamentos relevantes ficam no fim da fila.

## Autopromoção nas redes sociais

A publicação automática depende de pelo menos uma conta social conectada ao Metricool. No momento da verificação, a marca da Vitrine Certeira não tinha nenhuma rede social conectada. Depois de conectar Instagram, Facebook, TikTok ou outra rede disponível, será possível montar uma fila de posts com links etiquetados e medir os resultados no portal de afiliados.

Até que isso seja conectado, não existe autorização técnica para publicar em nome da Vitrine Certeira. O bot não deve criar postagens públicas nem simular que as publicou.

## Limites conhecidos

- A métrica \`affiliate_click\` do GA4 representa cliques de saída do site.
- Pedidos, vendas e comissões vêm dos relatórios dos marketplaces.
- A consolidação inicial é por importação de CSV normalizado; não presume que as credenciais atuais da API de catálogo da Shopee autorizem endpoints de conversão.
- O ranking por conversão e comissão é atualizado quando novos relatórios oficiais são importados. O workflow diário de catálogo não consegue ler arquivos privados ignorados pelo Git; portanto, não existe ainda atualização automática do ranking com vendas reais sem um canal seguro de importação.
- O fluxo do Mercado Livre usa etiquetas do portal; não presume liberação de API de afiliados.
- Este painel é local/privado e não é incorporado ao site público.


## Shopee Sub_id — implantação gradual na Vitrine Certeira

A Shopee confirma que Sub_id deve ser preenchido no momento em que o link de afiliado é convertido, pelo app (Conta → Link de Conversão) ou pelo Portal do Afiliado (Oferta → Link personalizado). O relatório de cliques permite filtrar e exportar por Sub_id.

**Não acrescente parâmetros manualmente aos links curtos existentes.** Gere o link novamente pela ferramenta oficial e teste se ele abre o produto correto antes de substituir o link no catálogo.

### Padrão inicial recomendado

- `VC_SITE` — origem geral: tráfego que sai da Vitrine Certeira.
- Para campanhas externas, use etiquetas separadas, como `VC_INSTAGRAM` ou `VC_WHATSAPP`, apenas nos links gerados especificamente para esses canais.

A Shopee informa que os Sub_ids preenchidos em uma conversão são aplicados a todos os links convertidos naquela mesma operação. Converta em lotes homogêneos e use `VC_SITE` nos links que serão publicados no site.

### Implantação sem risco

1. Não regenere em massa os 1.888 links atuais.
2. Comece pelos produtos que já tiveram pedidos, depois de identificar os respectivos produtos/IDs exatos no catálogo.
3. Gere os links desses produtos no Portal do Afiliado com o Sub_id `VC_SITE`.
4. Teste cada link novo e substitua somente o link correspondente no feed oficial.
5. Depois de validar a atribuição, avance em lotes pequenos para os demais produtos.

O evento GA4 `affiliate_click` complementa esse controle: mede cliques de saída e identifica produto, categoria, posição e local do clique no site (imagem, botão ou recomendação do Certinho). Como o mesmo link pode aparecer em várias áreas do site, o GA4 é a fonte para comparar esses posicionamentos; o Sub_id `VC_SITE` identifica a origem geral do tráfego na Shopee.

**Limite:** GA4 não confirma compras. A confirmação de pedidos e comissões continua sendo feita no Portal do Afiliado.
