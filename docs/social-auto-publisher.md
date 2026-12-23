# Publicação orgânica automática — Vitrine Certeira

## Arquitetura sem assinatura paga de agendamento

- Instagram: publicação direta pela Instagram Platform / Meta Graph API, usando API do Instagram com Login Unificado e token de usuário do sistema empresarial. A legenda direciona para o link clicável do perfil (bio), porque URLs comuns em legendas do feed não são links clicáveis.
- Pinterest: feed RSS 2.0 hospedado no domínio da Vitrine Certeira. A rotina começa com 40 novos Pins por dia e pode subir progressivamente para 80, 120 e 200 apenas após revisão dos indicadores, saúde do feed e ausência de erros/duplicações. O histórico de IDs impede republicações.
- Automação: GitHub Actions, três janelas diárias no fuso America/Sao_Paulo: 10h30, 15h30 e 19h00. Esses horários são janelas iniciais de teste, não uma promessa de vendas.
- Não usa a API paga do Metricool e não compra anúncios.

## O que a rotina faz

1. Lê data/shopee-products.json e exige lastValidatedAt com no máximo 36 horas.
2. Seleciona um produto por janela (manhã, tarde e noite) com link afiliado HTTPS, imagem HTTPS, preço válido, pelo menos 100 vendas, avaliação mínima 4,5 e comissão positiva.
3. Evita reutilizar o mesmo produto por 21 dias, inclusive entre as três janelas do mesmo dia, e preserva a seleção da janela em reexecuções.
4. Cria uma arte vertical JPEG 1080x1350 com identidade visual da Vitrine Certeira.
5. Atualiza `/vitrine/` com todas as ofertas selecionadas no dia; cada produto aparece com sua própria imagem e botão de compra.
6. Publica a imagem, a página da Vitrine e o arquivo pinterest-rss.xml no repositório principal; o GitHub Pages disponibiliza os arquivos no domínio.
7. Confirma que a imagem, a página da Vitrine e o RSS estão públicos antes de chamar a Meta.
8. Usa o token do usuário do sistema em /me/assigned_instagram_accounts para confirmar que META_IG_USER_ID corresponde ao ativo @juliopastoreoficial compartilhado com o app.
9. Cria um contêiner de mídia e publica no feed do Instagram pela Graph API.
10. Atualiza o RSS 2.0 para o Pinterest com título, descrição, imagem e link para uma página do domínio reivindicado.
11. Registra o estado por data e janela para evitar publicações duplicadas.

Se o catálogo estiver desatualizado, a imagem não puder ser baixada, campos obrigatórios estiverem ausentes, o arquivo público não estiver acessível ou a Meta não confirmar o contêiner, a publicação é bloqueada.

## GitHub Secrets necessários

No repositório JPastore360/vitrine-certeira, abra Settings → Secrets and variables → Actions → New repository secret e configure:

| Secret | Conteúdo |
|---|---|
| META_IG_ACCESS_TOKEN | Token de usuário do sistema empresarial gerado na configuração da API do Instagram com Login Unificado. Nunca compartilhe ou grave em arquivo. |
| META_IG_USER_ID | ID da conta profissional do Instagram associada ao portfólio JPastore. |

Os dois nomes são sensíveis a maiúsculas/minúsculas e precisam ser exatamente iguais aos mostrados acima. O valor de cada secret não pode ser consultado novamente pelo GitHub depois de salvo.

O código usa instagram_basic e instagram_content_publish para verificar o ativo atribuído pelo endpoint /me/assigned_instagram_accounts e publicar fotos no feed. Não usa permissões de anúncios, mensagens ou comentários, mesmo que apareçam na tela de configuração do app.

## Configuração manual necessária no Instagram (uma única vez)

Adicione este link externo no perfil profissional `@juliopastoreoficial` em Editar perfil → Links → Adicionar link externo:

- URL: `https://vitrinecerteira.com.br/vitrine/`
- Título: `Vitrine | Vitrine Certeira`

Mantenha esse endereço fixo na bio. A automação atualiza diariamente a página em `/vitrine/` com até três ofertas do dia, cada uma com seu botão de compra e link afiliado. A legenda do Instagram orienta o visitante a abrir a Vitrine pelo link do perfil. O link da bio precisa ser cadastrado manualmente uma única vez; a API de publicação não altera links do perfil.

## Configuração manual necessária no Pinterest (uma única vez)

A automação gera e atualiza este feed:

https://vitrinecerteira.com.br/pinterest-rss.xml

Para ativar a importação automática:

1. Use a conta Pinterest Business da Vitrine Certeira.
2. Reivindique o domínio vitrinecerteira.com.br em Configurações → Contas conectadas → Sites. O domínio pode ser reivindicado por tag HTML, arquivo HTML ou registro DNS TXT.
3. Depois que o Pinterest confirmar a reivindicação, abra Configurações → Criar Pins em massa → Publicar automaticamente → Conectar feed RSS.
4. Informe https://vitrinecerteira.com.br/pinterest-rss.xml e selecione o quadro de destino.
5. Salve.

O feed está no formato RSS 2.0. Cada item contém link dentro do domínio reivindicado, título, descrição e imagem JPEG em enclosure/media:content. O Pinterest pode importar cada atualização em até 24 horas; a conta Business deve manter o feed conectado ao quadro.

## Execução e monitoramento

- Workflow: .github/workflows/social-auto-publisher.yml
- Horários diários: 10h30 (manhã), 15h30 (tarde) e 19h00 (noite), no fuso America/Sao_Paulo. O workflow aceita `workflow_dispatch` com as opções `auto`, `morning`, `afternoon` e `evening`.
- Também pode ser executado manualmente em GitHub → Actions → Social - publicacao organica diaria → Run workflow. A opção `auto` identifica a janela pelo horário local.
- O resumo e os logs mostram a geração da arte, publicação Instagram, estado do RSS e falhas.
- Feed público: https://vitrinecerteira.com.br/pinterest-rss.xml
- Estado de publicações Instagram: data/social-publisher-state.json
- Estado dos itens RSS: data/pinterest-rss-state.json

## Limites deliberados

- Até três publicações estáticas por dia no feed do Instagram; não gera Reels ou Stories nesta versão. Os horários são hipóteses iniciais de engajamento e devem ser reavaliados com alcance, cliques no site e comissões por produto.
- Pinterest usa RSS nativo do Pinterest Business e não publica Pins via API nem via Metricool.
- O texto contém identificação de link afiliado e orienta a conferir preço e disponibilidade na loja.
- O preço usado na arte vem do último catálogo validado e não deve ser interpretado como garantia de preço atual.
- Em falha ambígua durante uma tentativa de publicação no Instagram, o estado fica em review_required. O sistema não repete automaticamente para evitar duplicações; conferir o Instagram antes de liberar nova tentativa.
- O token é usado somente como variável de ambiente do GitHub Actions e nunca é escrito no manifesto, logs ou repositório.
