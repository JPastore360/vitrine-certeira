# Radar Certeiro — MVP

Bot de ofertas da Vitrine Certeira para Telegram. Este projeto fica isolado em radar-certeiro/ e não altera o site nem os workflows existentes.

## Recursos iniciais
- Boas-vindas e menu de categorias.
- Preferências individuais salvas em SQLite.
- Consulta de ofertas por categoria a partir do RSS público da Vitrine Certeira.
- Publicação manual de ofertas no canal por administrador.
- Deduplicação local para evitar republicações.
- Validação estrita dos links para aceitar apenas páginas HTTPS do domínio oficial.
- Testes automatizados de classificação, validação de URLs e formatação HTML.

## Configuração
1. Crie o bot com https://t.me/BotFather e copie o token.
2. Crie um canal público (ou privado) e adicione o bot como administrador com permissão para publicar mensagens.
3. Configure BOT_TOKEN, CHANNEL_ID, ADMIN_USER_ID, RSS_URL e DATABASE_PATH conforme o arquivo .env.example.
4. Instale dependências: pip install -r requirements.txt.
5. Inicie: python bot.py.

## Comandos
- /start: iniciar e escolher categorias.
- /categorias: alterar preferências.
- /ofertas: receber ofertas compatíveis com as preferências.
- /ajuda: instruções.
- /publicar: (somente administrador) publicar no canal até 5 ofertas ainda não publicadas.

## Segurança e operação
- Nunca coloque o token no código, README, commits ou mensagens.
- Use GitHub Actions Secrets ou variáveis protegidas do provedor de hospedagem.
- O bot usa polling e precisa de um processo Python ativo. GitHub Pages não executa bots. Para operação contínua, será necessário um serviço de hospedagem compatível ou migrar o webhook para Cloudflare Workers.
- O SQLite precisa de armazenamento persistente no ambiente de hospedagem.
- A primeira publicação é manual pelo administrador; não há disparo automático em massa nesta etapa.
- O workflow `Radar Certeiro tests` executa os testes automatizados nas alterações desta pasta.

## Próxima etapa
Após criar o bot e o canal, preencher as variáveis e testar /start, conectaremos a publicação programada e revisaremos a classificação com produtos reais.
