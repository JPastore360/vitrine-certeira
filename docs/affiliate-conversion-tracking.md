# Conversões e comissões da Shopee — relatório privado

A Vitrine Certeira registra cliques de saída pelo GA4 (affiliate_click) e mantém o catálogo público separado dos dados financeiros da conta de afiliado.

## Baixar conversões da Shopee

O script scripts/sync_shopee_conversions.py consulta o conversionReport da Shopee Affiliate Open API e grava um JSON detalhado em data/private/. Essa pasta está no .gitignore: arquivos de pedidos, itens e comissões não devem ser enviados ao GitHub Pages nem ao repositório público.

No PowerShell, configure as credenciais localmente e execute:

```powershell
$env:SHOPEE_APP_ID = "SEU_APP_ID"
$env:SHOPEE_APP_SECRET = "SEU_APP_SECRET"
python scripts/sync_shopee_conversions.py --start 2026-12-01 --end 2026-12-27
```

No macOS/Linux:

```bash
export SHOPEE_APP_ID="SEU_APP_ID"
export SHOPEE_APP_SECRET="SEU_APP_SECRET"
python scripts/sync_shopee_conversions.py --start 2026-12-01 --end 2026-12-27
```

O intervalo considera dias completos no fuso America/Sao_Paulo. A paginação usa o scrollId retornado pela API e segue imediatamente para a página seguinte.

## Como interpretar o relatório

- conversions e orders são contagens distintas de conversões e IDs de pedido.
- estimated_commission_brl é uma estimativa retornada pelo Conversion Report, não receita confirmada.
- by_sub_id permite agrupar por etiqueta de campanha quando os links foram criados com SubIDs.
- by_product resume pedidos, unidades e comissão estimada por produto.
- A API de conversões não substitui o relatório de cliques do painel; compare fontes e períodos equivalentes.

## Privacidade e limites

Não envie arquivos de data/private/ para o repositório, GitHub Pages, relatórios públicos ou logs de CI. O teste automático no GitHub usa uma pasta temporária do runner, não publica nem guarda registros de pedidos.

O script não marca comissões como confirmadas. O validatedReport é outra consulta, dependente do validationId do billing; a integração desse demonstrativo final permanece separada. Enquanto isso, use os valores do Conversion Report apenas como estimativas e a confirmação do painel/billing para receita efetiva.

Os links afiliados atuais não necessariamente carregam SubIDs próprios para cada canal. Quando utmContent vier vazio, o relatório agrupa as vendas em “Sem SubID”; não atribua uma venda ao Instagram, Pinterest ou Telegram por suposição.