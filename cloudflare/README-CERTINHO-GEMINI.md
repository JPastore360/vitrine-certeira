# Certinho com Gemini — Cloudflare Worker

O arquivo `certinho-gemini-worker.js` é a fonte versionada do Worker criado no painel Cloudflare como `certinho-gemini`. O chat usa o modelo `gemini-3.5-flash-lite` pela API `generateContent`, em resposta síncrona curta.

## Segredo obrigatório

No Worker, mantenha o segredo de produção:

- Nome: `GEMINI_API_KEY`
- Tipo: Secret
- Valor: a chave gerada no Google AI Studio.

Nunca coloque a chave no site, no JavaScript público ou neste repositório.

## Proteções incluídas no código

- CORS limitado aos domínios oficiais da Vitrine Certeira.
- Somente requisições POST (além do preflight OPTIONS); a raiz inicia uma interação e `/status` consulta o andamento.
- Limite de 1.500 caracteres por mensagem e 20 KB por corpo.
- Até 8 produtos por chamada, sem enviar links de afiliado ao modelo.
- Nível de pensamento `LOW` no Gemini 3.5 Flash-Lite para manter respostas de atendimento curtas e rápidas.
- O chat usa `gemini-3.5-flash-lite` pela API `generateContent` e devolve a resposta final na mesma chamada HTTP. Esse modelo é otimizado para tarefas de alto volume; não depende do modo de interação em segundo plano. A rota `/status` continua disponível apenas para compatibilidade com IDs de interações anteriores, mas não é usada pelo fluxo novo.
- O Worker repete automaticamente até duas vezes chamadas que retornem erros transitórios (408/5xx), com espera exponencial. Erros 429 de cota são retornados sem tentativas extras, pois repetir não libera a cota diária.
- O Worker limita cada chamada à API a 20 segundos. O navegador recebe a resposta final diretamente quando a geração termina.
- Limitação inicial local por IP: 8 inícios de conversa e 40 consultas de status por minuto, com resposta HTTP 429 e Retry-After.

**Limitação importante:** o contador em memória é uma proteção inicial de melhor esforço. Workers podem executar em vários isolados e locais de Cloudflare, então esse contador não é um limite global ou rigoroso. CORS também não é autenticação; clientes fora do navegador podem falsificar o cabeçalho Origin.

## Proteção adicional recomendada para produção

Para aplicar uma regra de rate limiting na borda:

1. Confirme que `vitrinecerteira.com.br` é uma zona ativa na mesma conta Cloudflare.
2. No Worker `certinho-gemini`, acesse Domains (ou Settings > Domains & Routes) e avalie adicionar o subdomínio dedicado `api.vitrinecerteira.com.br` como Custom Domain. A Cloudflare só consegue criar isso se a zona estiver ativa e o hostname não tiver um CNAME conflitante.
3. Este Worker atende à raiz do `workers.dev` para iniciar conversas e a `/status` para consultar uma interação iniciada em segundo plano. Se posteriormente for configurado um domínio próprio para a API, altere o host em `certinho-motion.js` e no Worker juntos.
4. Em Security > Security rules, crie uma Rate limiting rule para o caminho `/chat`, contando por IP. Em contas Free, a documentação informa limites de disponibilidade menores (uma regra, período de 10 segundos, contagem por IP); escolha a taxa e a duração compatíveis com o plano exibido na conta.
5. Teste o endpoint, a requisição OPTIONS e a chamada pelo site antes de retirar o endereço workers.dev.

Não apague nem substitua registros DNS existentes sem confirmar a função deles. A criação de Custom Domain pode falhar se já houver um CNAME nesse hostname.

## Testes

O workflow de pull request valida a sintaxe do JavaScript do site e deste Worker, além da suíte de testes Python e do quality gate de SEO.
