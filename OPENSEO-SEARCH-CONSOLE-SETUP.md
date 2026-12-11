# Google Search Console via OpenSEO

A integração recomendada para leitura e análise do Search Console é o OpenSEO. Ela evita manter credenciais OAuth próprias no repositório e usa acesso somente de leitura.

## Conectar a propriedade

1. Abra https://app.openseo.so e entre na conta conectada ao plugin OpenSEO do ChatGPT.
2. Crie ou abra o projeto **Vitrine Certeira**.
3. Entre em **Project settings → Integrations**.
4. No cartão **Google Search Console**, clique em **Connect**.
5. Escolha a conta Google que tem acesso à propriedade do site e autorize o acesso solicitado.
6. Volte ao OpenSEO, selecione a propriedade correta e clique em **Save property**.

Use a propriedade que existe no Search Console. Os formatos possíveis incluem a propriedade de prefixo `https://vitrinecerteira.com.br/` ou a propriedade de domínio `sc-domain:vitrinecerteira.com.br`.

A conexão com Google Analytics 4 é separada e não precisa ser refeita se já estiver ativa.

## Confirmar no ChatGPT

Depois de conectar a propriedade, abra uma conversa nova e selecione **OpenSEO** no menu de ferramentas. Envie primeiro esta verificação, sem pedir pesquisa paga ou alterações:

```text
Use OpenSEO to check my connection and list my projects.
Do not run SEO research or create anything.
```

Quando o projeto aparecer, peça uma leitura do Search Console para Vitrine Certeira: cliques, impressões, CTR, posição média, principais consultas, páginas e oportunidades com muitas impressões e poucos cliques.

## Observações

- O acesso do Search Console no OpenSEO é somente leitura.
- A integração Google Search Console/Analytics do OpenSEO é separada da conexão do plugin com o ChatGPT: a propriedade precisa ser selecionada e salva no projeto.
- Os dados do Search Console normalmente chegam com cerca de três dias de atraso.
- Não cole senhas, códigos de autenticação ou tokens neste repositório ou no chat.
- Não é necessário criar um projeto OAuth próprio no Google Cloud para a integração hospedada do OpenSEO.

Consulte também a documentação: https://www.openseo.so/docs/google-integrations e https://www.openseo.so/docs/chatgpt.
