# Cloudflare Worker — OAuth do Mercado Livre

Este Worker implementa a autorização de uma única conta do Mercado Livre para a Vitrine Certeira. Não coloque Client ID, Client Secret, access token ou refresh token neste repositório.

## Endereços

- Site/demonstração: https://vitrinecerteira.com.br/
- Redirect URI fixo: https://oauth.vitrinecerteira.com.br/callback
- Início da autorização: https://oauth.vitrinecerteira.com.br/start
- Health check: https://oauth.vitrinecerteira.com.br/health

## Implantação pelo painel Cloudflare

1. Entre em https://dash.cloudflare.com/ e selecione a conta que administra vitrinecerteira.com.br.
2. Abra **Workers & Pages** e crie um Worker chamado `vitrine-certeira-mercado-livre-oauth`.
3. Abra **Edit code** e substitua o código de exemplo pelo conteúdo de `cloudflare/mercado-livre-oauth-worker.js` deste repositório. Salve e faça Deploy.
4. Em **Settings → Bindings**, adicione um binding do tipo **KV namespace**:
   - Variable name: `ML_OAUTH_KV`
   - Namespace: crie um namespace chamado `vitrine-certeira-oauth` e selecione-o.
5. Em **Settings → Variables and Secrets**, adicione:
   - Secret `ML_CLIENT_ID`: o APP ID da aplicação do Mercado Livre (depois que ela for criada/aprovada).
   - Secret `ML_CLIENT_SECRET`: a Secret Key da aplicação (depois que ela for criada/aprovada).
   - Text variable `ML_REDIRECT_URI`: `https://oauth.vitrinecerteira.com.br/callback`
   Salve e faça Deploy. Não compartilhe os valores dos Secrets em mensagens ou capturas de tela.
6. Em **Settings → Domains & Routes → Add → Custom Domain**, adicione `oauth.vitrinecerteira.com.br`. O Cloudflare provisiona o DNS e o certificado para o Worker. Não altere o DNS do domínio raiz nem o CNAME usado pelo site principal.
7. Teste `https://oauth.vitrinecerteira.com.br/health`. Deve responder JSON com `ok: true`.
8. Teste `https://oauth.vitrinecerteira.com.br/start` somente depois de inserir os Secrets. Ele inicia o consentimento do Mercado Livre e retorna para o callback.

## Formulário do Mercado Livre

- URL de redirecionamento do aplicativo: `https://oauth.vitrinecerteira.com.br/callback`
- Link de demonstração: `https://vitrinecerteira.com.br/`

A URL de redirecionamento deve ser cadastrada exatamente como acima e usada sem parâmetros variáveis. Não a altere depois da criação da aplicação sem atualizar todas as configurações.

## Segurança e operação

- O Worker valida o parâmetro `state` com cookie HttpOnly/Secure/SameSite e armazenamento temporário KV.
- O código de autorização é trocado por tokens no servidor.
- Tokens são gravados somente no KV e nunca devolvidos ao navegador.
- O refresh token do Mercado Livre é rotativo: a implementação de renovação deve salvar o novo refresh token a cada renovação antes de qualquer chamada de API dependente dele.
- Este Worker não implementa ainda endpoints públicos de consulta de produtos nem renovação automática. Não exponha os tokens nem crie endpoint que os devolva ao browser.
