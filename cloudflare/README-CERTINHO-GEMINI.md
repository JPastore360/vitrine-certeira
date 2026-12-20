# Certinho com Gemini — Cloudflare Worker

O arquivo `certinho-gemini-worker.js` é a fonte versionada do Worker criado no painel Cloudflare como `certinho-gemini`.

## Segredo obrigatório

No Worker, mantenha o segredo de produção:

- Nome: `GEMINI_API_KEY`
- Tipo: Secret
- Valor: a chave gerada no Google AI Studio.

Nunca coloque a chave no site, no JavaScript público ou neste repositório.

## Proteções incluídas no código

- CORS limitado aos domínios oficiais da Vitrine Certeira.
- Somente requisições POST (além do preflight OPTIONS).
- Limite de 1.500 caracteres por mensagem e 20 KB por corpo.
- Até 8 produtos por chamada, sem enviar links de afiliado ao modelo.
- Nível de pensamento `low` no Gemini 3.8 Flash para reduzir latência de respostas de atendimento simples.
- Tempo máximo de 25 segundos para aguardar o Google.
- Limitação inicial local de 10 chamadas por IP a cada 60 segundos, com resposta HTTP 429 e Retry-After.

**Limitação importante:** o contador em memória é uma proteção inicial de melhor esforço. Workers podem executar em vários isolados e locais de Cloudflare, então esse contador não é um limite global ou rigoroso. CORS também não é autenticação; clientes fora do navegador podem falsificar o cabeçalho Origin.

## Proteção adicional recomendada para produção

Para aplicar uma regra de rate limiting na borda:

1. Confirme que `vitrinecerteira.com.br` é uma zona ativa na mesma conta Cloudflare.
2. No Worker `certinho-gemini`, acesse Domains (ou Settings > Domains & Routes) e avalie adicionar o subdomínio dedicado `api.vitrinecerteira.com.br` como Custom Domain. A Cloudflare só consegue criar isso se a zona estiver ativa e o hostname não tiver um CNAME conflitante.
3. Este Worker atende atualmente o endereço raiz do `workers.dev`, compatível com o teste HTTP do painel Cloudflare. Se posteriormente for configurado um domínio próprio para a API, faça a mudança de host e rota em `certinho-motion.js` e no Worker juntos, validando primeiro no painel.
4. Em Security > Security rules, crie uma Rate limiting rule para o caminho `/chat`, contando por IP. Em contas Free, a documentação informa limites de disponibilidade menores (uma regra, período de 10 segundos, contagem por IP); escolha a taxa e a duração compatíveis com o plano exibido na conta.
5. Teste o endpoint, a requisição OPTIONS e a chamada pelo site antes de retirar o endereço workers.dev.

Não apague nem substitua registros DNS existentes sem confirmar a função deles. A criação de Custom Domain pode falhar se já houver um CNAME nesse hostname.

## Testes

O workflow de pull request valida a sintaxe do JavaScript do site e deste Worker, além da suíte de testes Python e do quality gate de SEO.
