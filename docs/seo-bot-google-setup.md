# Configuração do Google Search Console — Vitrine Certeira SEO Bot

Esta integração consulta somente métricas agregadas de desempenho orgânico. Ela não envia solicitações artificiais de indexação, não altera páginas e não grava termos de pesquisa individuais.

## 1. Ativar a API do Google

1. Abra o [Google Cloud Console](https://console.cloud.google.com/).
2. Crie ou selecione um projeto.
3. Em APIs e serviços, ative **Google Search Console API**.
4. Crie uma conta de serviço e gere uma chave no formato JSON.
5. Guarde o arquivo JSON em local seguro. Não o envie ao GitHub como arquivo nem o publique no repositório.

## 2. Dar acesso somente de leitura à propriedade

1. Abra o [Google Search Console](https://search.google.com/search-console).
2. Selecione a propriedade verificada da Vitrine Certeira.
3. Abra **Configurações → Usuários e permissões**.
4. Adicione o e-mail da conta de serviço, que aparece no campo `client_email` do JSON.
5. Conceda permissão de leitura/restrita. A API usa o escopo OAuth `webmasters.readonly`; não precisa de permissão para alterar propriedade ou sitemap.

A conta de serviço só poderá consultar propriedades às quais tenha sido concedido acesso.

## 3. Configurar o GitHub

No repositório `JPastore360/vitrine-certeira`, abra **Settings → Secrets and variables → Actions**.

Crie:

### Secret

- Nome: `GSC_SERVICE_ACCOUNT_JSON`
- Valor: o conteúdo integral do arquivo JSON da conta de serviço.

### Variable

- Nome: `GSC_SITE_URL`
- Valor: identificador exato da propriedade no Search Console. Exemplos válidos:
  - `sc-domain:vitrinecerteira.com.br`
  - `https://vitrinecerteira.com.br/`

Use exatamente o identificador retornado pela API Sites: list. Não adivinhe o formato; confirme a propriedade na sua conta.

## 4. Execução e resultado

O workflow `.github/workflows/search-console-report.yml` foi preparado para:

- Rodar diariamente às 09h20 no horário de Brasília.
- Também permitir execução manual pelo GitHub Actions.
- Consultar apenas o tipo de pesquisa Web.
- Consultar métricas agregadas e série diária dos últimos 28 dias completos, com margem de três dias para evitar dados recentes incompletos.
- Salvar somente cliques, impressões, CTR, posição média e datas em `data/seo-metrics.json`.

O relatório não contém consultas de pesquisa individuais, URLs individuais de páginas nem dados de visitantes. A intenção é manter o repositório público sem publicar detalhes de desempenho por palavra-chave.

## 5. Teste manual na branch de desenvolvimento

Antes de integrar à `main`:

1. Abra **Actions → Vitrine Certeira - Google Search Console**.
2. Escolha a branch `feature/seo-bot-foundation`.
3. Clique em **Run workflow**.
4. Confira o resumo da execução e se `data/seo-metrics.json` foi atualizado somente nessa branch.

Se o Secret ou a Variable ainda não estiverem configurados, o workflow deve falhar com mensagem explicando qual configuração está faltando. Nenhuma credencial deve ser escrita em arquivos do repositório.

## Referências oficiais

- [Visão geral da Search Console API](https://developers.google.com/webmaster-tools/about)
- [Autorizar solicitações](https://developers.google.com/webmaster-tools/v1/how-tos/authorizing)
- [Search Analytics: query](https://developers.google.com/webmaster-tools/v1/searchanalytics/query)
- [Sites: list](https://developers.google.com/webmaster-tools/v1/sites/list)
- [Limites de uso](https://developers.google.com/webmaster-tools/limits)
