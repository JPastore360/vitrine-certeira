# Publicação orgânica automática — Vitrine Certeira

## O que a rotina faz

- Executa diariamente às 10h30 (America/Sao_Paulo), depois da janela matinal de atualização do catálogo.
- Lê data/shopee-products.json e exige lastValidatedAt com no máximo 36 horas.
- Seleciona um produto por dia com link afiliado HTTPS, imagem HTTPS, preço válido, pelo menos 100 vendas e avaliação mínima de 4,5.
- Evita repetir o mesmo produto por 21 dias.
- Cria uma arte vertical com identidade visual da Vitrine Certeira.
- Publica a arte no repositório público para gerar URL estável.
- Agenda um post de feed no Instagram e um Pin no Pinterest via Metricool com autoPublish=true.
- Inclui aviso de link afiliado, direciona o Pin ao site e salva o estado de cada canal para reduzir duplicidade.

Se o catálogo estiver desatualizado, a imagem não puder ser baixada, os campos obrigatórios estiverem ausentes ou a mídia não for aceita pelo Metricool, a publicação é bloqueada.

## Requisitos da Metricool

A API da Metricool está disponível nos planos Advanced e Custom. Free e Starter não incluem acesso à API. Não faça upgrade sem comparar o custo com o benefício esperado.

A conta deve manter Instagram profissional e Pinterest Business conectados à marca no Metricool. A conexão visual na tela do app não substitui o token de API usado pelo workflow.

## GitHub Secrets necessários

No repositório JPastore360/vitrine-certeira, abra Settings → Secrets and variables → Actions → New repository secret e configure:

| Secret | Conteúdo |
|---|---|
| METRICOOL_API_TOKEN | Token de API da Metricool (nunca enviar no chat ou gravar em arquivo) |
| METRICOOL_USER_ID | ID numérico do usuário Metricool, obtido na URL da marca depois de userId= |
| METRICOOL_BLOG_ID | ID da marca Vitrine Certeira; o ID retornado pela integração nesta sessão foi 7097528, confirme na URL da marca |
| METRICOOL_PINTEREST_BOARD_ID | ID do quadro Pinterest de destino, como texto numérico |

Para obter o userId, abra a marca no Metricool no navegador e observe a URL, que contém blogId=...&userId=....

Para obter METRICOOL_PINTEREST_BOARD_ID, abra o quadro correto na conta Pinterest Business e copie o identificador numérico da URL/detalhes do quadro. Não use o nome de exibição do perfil como ID do quadro.

**Nunca cole o token de API em conversa, Issue, commit ou arquivo do repositório.** Use somente GitHub Secrets.

## Execução e monitoramento

- Workflow: .github/workflows/social-auto-publisher.yml
- Horário diário: 10h30 no fuso America/Sao_Paulo.
- Também pode ser executado manualmente em GitHub → Actions → Social - publicacao organica diaria → Run workflow.
- O resumo e os logs informam se foi possível gerar a arte, se faltam credenciais ou se algum canal falhou.
- O estado de publicações fica em data/social-publisher-state.json.

## Limites deliberados

- A versão inicial publica uma peça por dia em cada canal, não vários posts repetidos.
- Usa imagem estática de produto; não produz Reels ou vídeos.
- O texto declara a natureza afiliada e não apresenta a comissão como benefício do comprador.
- O preço é o valor recebido no feed e a legenda orienta a confirmar preço e disponibilidade na loja.
- Pinterest precisa de um quadro de destino. Sem seu ID, Instagram pode ser agendado, mas Pinterest é ignorado com aviso.
- Sem token/ID de usuário/ID da marca, o workflow apenas prepara a arte e não tenta publicar.
- A publicação automática depende de a Metricool e cada rede autorizarem o formato/conta. O autoPublish=true solicita publicação sem confirmação manual; a resposta do agendador ainda deve ser monitorada no Metricool.
