/**
 * Vitrine Certeira — Mercado Livre OAuth callback
 *
 * Deploy as a Cloudflare Worker with:
 *   KV binding: ML_OAUTH_KV
 *   Secret: ML_CLIENT_ID
 *   Secret: ML_CLIENT_SECRET
 *   Variable: ML_REDIRECT_URI=https://oauth.vitrinecerteira.com.br/callback
 *
 * Custom Domain: oauth.vitrinecerteira.com.br
 *
 * This worker is intentionally single-account: it authorizes the Vitrine Certeira
 * account only. It never returns access/refresh tokens to the browser.
 */

const COOKIE_NAME = "vc_ml_oauth_state";
const STATE_TTL_SECONDS = 600;
const TOKEN_KEY = "mercadolivre:tokens";

function html(title, message, status = 200) {
  return new Response(
    `<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${title}</title><body style="font:16px system-ui;max-width:640px;margin:12vh auto;padding:24px;color:#222"><h1>${title}</h1><p>${message}</p><p>Vitrine Certeira</p></body></html>`,
    { status, headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" } }
  );
}

function getCookie(request, name) {
  const raw = request.headers.get("Cookie") || "";
  for (const part of raw.split(";")) {
    const [key, ...rest] = part.trim().split("=");
    if (key === name) return rest.join("=");
  }
  return null;
}

function stateValue() {
  const bytes = new Uint8Array(32);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("");
}

function cookie(value, maxAge) {
  return `${COOKIE_NAME}=${value}; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=${maxAge}`;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (url.pathname === "/health" && request.method === "GET") {
      return Response.json({ ok: true, service: "vitrine-certeira-mercado-livre-oauth" }, {
        headers: { "cache-control": "no-store" }
      });
    }

    if (url.pathname === "/start" && request.method === "GET") {
      if (!env.ML_OAUTH_KV || !env.ML_CLIENT_ID || !env.ML_REDIRECT_URI) {
        return html("Configuração incompleta", "O serviço OAuth ainda não foi configurado no Cloudflare.", 503);
      }

      const state = stateValue();
      await env.ML_OAUTH_KV.put(`oauth_state:${state}`, "1", {
        expirationTtl: STATE_TTL_SECONDS
      });

      const authorize = new URL("https://auth.mercadolivre.com.br/authorization");
      authorize.searchParams.set("response_type", "code");
      authorize.searchParams.set("client_id", env.ML_CLIENT_ID);
      authorize.searchParams.set("redirect_uri", env.ML_REDIRECT_URI);
      authorize.searchParams.set("state", state);

      return new Response(null, {
        status: 302,
        headers: {
          "Location": authorize.toString(),
          "Set-Cookie": cookie(state, STATE_TTL_SECONDS),
          "Cache-Control": "no-store"
        }
      });
    }

    if (url.pathname === "/callback" && request.method === "GET") {
      const code = url.searchParams.get("code");
      const state = url.searchParams.get("state");
      const returnedState = getCookie(request, COOKIE_NAME);
      const oauthError = url.searchParams.get("error");

      if (oauthError) {
        return html("Autorização não concluída", "O Mercado Livre não autorizou a conexão. Você pode fechar esta página e tentar novamente.", 400);
      }

      if (!code || !state || !returnedState || state !== returnedState) {
        return html("Não foi possível validar a autorização", "A validação de segurança falhou ou a sessão expirou. Inicie a conexão novamente pelo endereço /start.", 400);
      }

      const stateKey = `oauth_state:${state}`;
      const validState = await env.ML_OAUTH_KV?.get(stateKey);
      if (validState !== "1") {
        return html("Sessão expirada", "O pedido de autorização expirou ou já foi utilizado. Inicie novamente pelo endereço /start.", 400);
      }
      await env.ML_OAUTH_KV.delete(stateKey);

      if (!env.ML_CLIENT_ID || !env.ML_CLIENT_SECRET || !env.ML_REDIRECT_URI || !env.ML_OAUTH_KV) {
        return html("Configuração incompleta", "Faltam variáveis ou segredos no Cloudflare Worker.", 503);
      }

      const body = new URLSearchParams({
        grant_type: "authorization_code",
        client_id: env.ML_CLIENT_ID,
        client_secret: env.ML_CLIENT_SECRET,
        code,
        redirect_uri: env.ML_REDIRECT_URI
      });

      let tokenResponse;
      try {
        const response = await fetch("https://api.mercadolibre.com/oauth/token", {
          method: "POST",
          headers: {
            "accept": "application/json",
            "content-type": "application/x-www-form-urlencoded"
          },
          body
        });
        tokenResponse = await response.json();
        if (!response.ok || !tokenResponse.access_token || !tokenResponse.refresh_token) {
          return html("Falha na autorização", "O Mercado Livre não concluiu a troca do código por tokens. Confira o Client ID, o Client Secret e a URL de redirecionamento cadastrada.", 502);
        }
      } catch {
        return html("Falha de comunicação", "Não foi possível concluir a comunicação segura com o Mercado Livre. Tente novamente mais tarde.", 502);
      }

      const stored = {
        access_token: tokenResponse.access_token,
        refresh_token: tokenResponse.refresh_token,
        token_type: tokenResponse.token_type || "Bearer",
        expires_at: Date.now() + (Number(tokenResponse.expires_in || 21600) * 1000),
        user_id: tokenResponse.user_id || null,
        scope: tokenResponse.scope || null,
        updated_at: new Date().toISOString()
      };

      await env.ML_OAUTH_KV.put(TOKEN_KEY, JSON.stringify(stored));

      return new Response(
        `<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Conexão concluída</title><body style="font:16px system-ui;max-width:640px;margin:12vh auto;padding:24px;color:#222"><h1>Mercado Livre conectado!</h1><p>A autorização da Vitrine Certeira foi concluída e as credenciais foram armazenadas com segurança.</p><p>Você já pode fechar esta página.</p><p>Vitrine Certeira</p></body></html>`,
        {
          status: 200,
          headers: {
            "content-type": "text/html; charset=utf-8",
            "cache-control": "no-store",
            "set-cookie": cookie("", 0)
          }
        }
      );
    }

    return html("Vitrine Certeira OAuth", "Para iniciar a autorização do Mercado Livre, acesse /start. Verificação do serviço: /health.", 404);
  }
};
