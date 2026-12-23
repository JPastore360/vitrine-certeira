# Lista de ofertas por e-mail — preparação Brevo

Status: **preparação concluída; integração externa pendente de conta e formulário**.

## Escolha técnica

Recomendação: Brevo no plano gratuito para começar. A documentação oficial consultada informa que o plano Free oferece formulários de assinatura, até 100.000 contatos armazenados e 300 envios de e-mail por dia. Os limites devem ser revistos no painel antes de iniciar campanhas.

- Planos: https://help.brevo.com/hc/pt/articles/208589409-Sobre-os-planos-pagos-da-Brevo
- Criar formulário e incorporar no site: https://help.brevo.com/hc/pt/articles/208771869-Criar-um-formul%C3%A1rio-de-assinatura-na-Brevo

## Configuração solicitada no painel Brevo

1. Criar a conta gratuita em https://www.brevo.com/.
2. Em Marketing → Formulários → Assinatura, criar um formulário do tipo Página inteira/incorporado.
3. Usar apenas o campo de e-mail como obrigatório. Nome é opcional.
4. Ativar o campo de opt-in e incluir o link para /politica-de-privacidade.html.
5. Ativar CAPTCHA e confirmação dupla (double opt-in). O contato só deve entrar na lista de marketing depois de confirmar o e-mail.
6. Usar uma lista exclusiva chamada Vitrine Certeira — Ofertas.
7. Na etapa de compartilhamento, copiar o código Iframe (preferido para o site estático) ou o HTML incorporado e enviar esse trecho para a implementação no repositório.

## Texto-base para o consentimento

> Quero receber por e-mail ofertas e novidades da Vitrine Certeira. Sei que posso cancelar a inscrição a qualquer momento. Consulte a Política de Privacidade para entender como meus dados serão utilizados.

O texto precisa ser revisado no próprio formulário e refletir a finalidade real do envio. Não adicionar contatos manualmente sem consentimento demonstrável.

## Regras de operação

- Não importar listas compradas, raspadas ou de pessoas que não solicitaram o cadastro.
- Não enviar campanhas para contatos que não concluíram a confirmação dupla.
- Incluir o mecanismo de descadastro fornecido pelo Brevo em todos os e-mails de marketing.
- Não armazenar e-mails de assinantes em arquivos públicos do GitHub.
- Não colocar a chave de API da Brevo no HTML, no JavaScript público ou no repositório.
- O formulário só será publicado no site depois de receber o código de incorporação e testar uma inscrição real com um endereço autorizado.

## O que falta para ativar

O responsável pelo projeto precisa criar a conta e enviar o código de incorporação do formulário. Não é necessário compartilhar senha ou chave de API para a integração por Iframe. Até lá, nenhum campo de cadastro é mostrado no site e nenhum endereço de e-mail é coletado.