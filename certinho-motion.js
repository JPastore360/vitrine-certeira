/* Certinho: microinteractions + integração segura com Gemini via Cloudflare Worker */
(() => {
  const panel = document.getElementById("aiPanel");
  const launch = document.getElementById("aiLaunch");
  const input = document.getElementById("aiInput");
  const form = document.getElementById("aiForm");
  const messages = document.getElementById("aiMessages");
  if (!panel || !launch || !input || !form || !messages) return;

  const WORKER_URL = "https://certinho-gemini.juliocrpastore.workers.dev/";
  const setMood = (mood) => {
    panel.dataset.mood = mood;
    launch.dataset.mood = mood;
  };

  launch.addEventListener("click", () => {
    setMood("hello");
    setTimeout(() => setMood("idle"), 1800);
  });
  input.addEventListener("focus", () => setMood("listening"));
  input.addEventListener("input", () => setMood(input.value ? "thinking" : "listening"));
  document.getElementById("aiClose")?.addEventListener("click", () => setMood("idle"));

  const observer = new MutationObserver(() => {
    setMood("discover");
    setTimeout(() => setMood("idle"), 2400);
  });
  observer.observe(messages, { childList: true });

  const history = [];
  let sending = false;

  function addMessage(text, type = "bot") {
    const element = document.createElement("div");
    element.className = "ai-msg " + type;
    element.textContent = text;
    messages.appendChild(element);
    messages.scrollTop = messages.scrollHeight;
    return element;
  }

  function normalize(value) {
    return String(value || "")
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/[^a-z0-9]+/g, " ")
      .trim()
      .replace(/\s+/g, " ");
  }

  // Corrige erros de digitação frequentes sem alterar o texto enviado ao Gemini.
  function normalizeQuery(value) {
    const aliases = {
      academai: "academia", acdemia: "academia", fittness: "fitness",
      bluetooh: "bluetooth", bluetoth: "bluetooth", carregdor: "carregador",
      furadiera: "furadeira", parafusadera: "parafusadeira",
      liquidifcador: "liquidificador", perfme: "perfume",
      smartwhatch: "smartwatch", mangera: "mangueira"
    };
    return normalize(value).split(" ").map(word => aliases[word] || word).join(" ");
  }

  // Categorias são identificadas por expressões específicas, evitando que
  // palavras genéricas ("suporte", "equipamento", "fitness") desviem a busca.
  const categoryMap = [
    ["games", ["playstation", "ps5", "ps4", "xbox", "nintendo", "switch", "gamepad", "controle gamer", "headset gamer", "mouse gamer", "teclado gamer", "games", "jogos"]],
    ["auto", ["automotivo", "automotiva", "acessorios para carro", "acessorios automotivos", "carro", "moto", "motocicleta", "capacete", "pneu", "suporte para celular de moto", "suporte celular moto", "som automotivo"]],
    ["fitness", ["academia", "fitness", "musculacao", "halter", "halteres", "anilha", "kettlebell", "faixa elastica de treino", "elastico para treino", "colchonete", "tapete yoga", "yoga", "pilates", "corda de pular", "banco supino", "barra fixa", "luva de academia", "equipamento de treino", "treino", "exercicio", "exercicios", "corrida", "correr", "malhar"]],
    ["agro", ["agro", "agricultura", "agricola", "campo", "rural", "fazenda", "jardinagem", "irrigacao", "rocadeira", "motosserra", "pulverizador agricola", "ferramenta de jardim", "poda"]],
    ["tools", ["ferramentas", "furadeira", "parafusadeira", "lixadeira", "esmerilhadeira", "chave de impacto", "alicate", "broca", "serra eletrica", "pistola de pintura", "ferramentas eletricas"]],
    ["beauty", ["beleza", "skincare", "skin care", "protetor solar", "serum", "hidratante facial", "creme facial", "retinol", "niacinamida", "maquiagem", "batom", "manicure", "pedicure", "esmalte"]],
    ["perfume", ["perfume", "perfumes", "fragrancia", "colonia", "body splash", "eau de parfum"]],
    ["tech", ["tecnologia", "eletronicos", "eletronico", "celular", "celulares", "smartphone", "smartphones", "iphone", "tablet", "tablets", "notebook", "notebooks", "fone", "fones", "fone bluetooth", "fone de ouvido", "headphone", "smartwatch", "relogio inteligente", "power bank", "carregador", "cabo usb", "hub usb", "webcam", "camera wifi", "monitor", "ssd", "mouse", "teclado", "projetor", "roteador", "suporte para celular", "tripé"]],
    ["casa", ["casa", "cozinha", "panela", "air fryer", "liquidificador", "cafeteira", "marmita", "potes", "organizacao domestica", "organizadores para casa", "organizadores de casa", "organizacao de casa", "limpeza domestica", "ventilador", "luminaria", "cortina", "tapete", "mesa", "cadeira", "sofa"]],
    ["util", ["utilidade", "utilidades", "dia a dia", "organizacao", "organizadores", "viagem", "necessaire", "garrafa", "squeeze", "papelaria"]]
  ];

  const stopWords = new Set([
    "quero", "mostrar", "mostre", "encontre", "produto", "produtos", "para",
    "com", "uma", "uns", "das", "dos", "mais", "interessantes", "buscar",
    "pesquisar", "por", "favor", "me", "um", "de", "do", "da", "qual",
    "quais", "melhor", "melhores", "barato", "baratos", "barata", "ver",
    "mostra", "opcoes", "opcao", "oi", "ola", "bom", "boa", "dia",
    "tarde", "noite", "tudo", "bem", "obrigado", "obrigada", "sobre",
    "busco", "procuro", "tem", "algum", "alguma", "ate", "reais", "algo", "coisa", "itens",
    "acessorio", "acessorios", "equipamento", "equipamentos", "aparelho", "aparelhos",
    "achado", "achados", "oferta", "ofertas", "promocao", "promocoes", "popular", "populares",
    "recomendacao", "recomendacoes", "vendido", "vendidos", "venda", "vendas",
    "meu", "minha", "meus", "minhas", "pra", "que", "eu", "gostaria", "preciso", "quero"
  ]);

  const synonyms = {
    celular: ["smartphone", "telefone"],
    celulares: ["celular", "smartphones", "telefone"],
    smartphone: ["celular", "telefone"],
    fone: ["fone de ouvido", "headphone", "audio"],
    fones: ["fone", "fone de ouvido", "headphone"],
    halter: ["halteres", "peso", "musculacao"],
    halteres: ["halter", "peso", "musculacao"],
    carregadores: ["carregador", "cabo usb"],
    treino: ["academia", "exercicio", "fitness"],
    tenis: ["calcado esportivo"],
    maquiagem: ["beleza", "cosmetico"],
    furadeira: ["parafusadeira", "ferramenta"],
    moto: ["motocicleta", "veicular"],
    carro: ["automotivo", "veicular"],
    cozinha: ["panela", "utensilio", "liquidificador"],
    limpar: ["limpeza", "limpador", "limpa"],
    lavar: ["lavagem", "limpeza", "limpador"],
    proteger: ["protecao", "protetor", "capa"],
    protecao: ["protetor", "capa", "proteger"],
    organizar: ["organizacao", "organizador"],
    decorar: ["decoracao", "decorativo"],
    malhar: ["academia", "treino", "fitness"],
    correr: ["corrida", "fitness", "esportivo"],
    exercitar: ["exercicio", "treino", "fitness"]
  };

  function detectCategory(query) {
    const normalized = normalize(query);
    const q = " " + normalized + " ";
    // First resolve the product being requested; usage context (e.g. "fone
    // para academia") must not override the actual product category.
    if (/\b(?:suporte|porta).{0,30}(?:celular|telefone).{0,25}(?:moto|motocicleta|carro|veicular)|(?:moto|motocicleta|carro).{0,25}(?:suporte|porta).{0,30}(?:celular|telefone)\b/.test(normalized)) return "auto";
    if (/\b(?:carregador|adaptador|tomada).{0,35}(?:carro|moto|veicular|automotivo)\b/.test(normalized)) return "auto";
    if (/\b(?:fone|headset|intercomunicador).{0,35}(?:moto|motocicleta|capacete)\b/.test(normalized)) return "auto";
    const specific = [
      ["games", /\b(?:playstation|ps[45]|xbox|nintendo|switch|gamepad|gamer|free fire|controle gamer)\b/],
      ["beauty", /\b(?:skincare|serum|protetor solar|hidratante facial|maquiagem|batom|manicure|pedicure|esmalte|retinol|niacinamida)\b/],
      ["perfume", /\b(?:perfume|body splash|parfum|colonia|fragrancia)\b/],
      ["agro", /\b(?:rocadeira|motosserra|mangueira de jardim|irrigacao|jardinagem|pulverizador agricola|horta|poda)\b/],
      ["tools", /\b(?:furadeira|parafusadeira|lixadeira|esmerilhadeira|chave de impacto|alicate|broca|serra eletrica|pistola de pintura)\b/],
      ["fitness", /\b(?:halter|halteres|anilha|kettlebell|colchonete|tapete yoga|pilates|corda de pular|banco supino|barra fixa|bolsa fitness|treino funcional)\b/],
      ["tech", /\b(?:celular|celulares|smartphone|smartphones|iphone|tablet|tablets|notebook|notebooks|fone|fones|headphone|smartwatch|smartwatches|power bank|carregador|carregadores|cabo usb|webcam|camera wifi|monitor|ssd|mouse|teclado|projetor|roteador)\b/],
      ["auto", /\b(?:automotivo|automotiva|veicular|acessorios para carro|acessorios automotivos|capacete|pneu|retrovisor|scanner automotivo|carregador veicular|som automotivo)\b/],
      ["casa", /\b(?:panela|air fryer|liquidificador|cafeteira|marmita|potes|ventilador|cortina|tapete|mesa de cabeceira|sofa|escorredor de louca|suporte shampoo|organizacao domestica)\b/]
    ];
    for (const [category, pattern] of specific) {
      if (pattern.test(normalized)) return category;
    }

    const matches = [];
    for (const [category, terms] of categoryMap) {
      const found = terms
        .map(term => normalize(term))
        .filter(term => term && q.includes(" " + term + " "))
        .sort((x, y) => y.length - x.length);
      if (found.length) matches.push({ category, length: found[0].length });
    }
    if (!matches.length) return null;
    matches.sort((x, y) => y.length - x.length);
    return matches[0].category;
  }

  function selectProducts(query) {
    const list = Array.isArray(products) ? products : [];
    const rawQuery = String(query || "");
    const q = normalizeQuery(rawQuery);
    const category = detectCategory(q);
    // Parse from the original text so Brazilian thousands separators
    // (e.g. "R$ 1.000,00") survive query normalization.
    const budgetMatch = rawQuery.match(/(?:até|ate|menos de|no máximo|no maximo|maximo|abaixo de)\s*(?:r\$\s*)?(\d{1,3}(?:\.\d{3})*(?:,\d{1,2})?|\d+(?:,\d{1,2})?)/i);
    const budget = budgetMatch
      ? Number(budgetMatch[1].replace(/\./g, "").replace(",", "."))
      : null;
    const priceNumber = value => {
      const match = String(value || "").replace(/\s/g, "").match(/(?:R\$)?([\d.]+,\d{2}|\d+(?:\.\d{1,2})?)/i);
      if (!match) return null;
      const raw = match[1];
      const normalized = raw.includes(",")
        ? raw.replace(/\./g, "").replace(",", ".")
        : raw;
      const number = Number(normalized);
      return Number.isFinite(number) ? number : null;
    };

    const categoryIntentWords = new Set(["academia", "fitness", "musculacao", "treino", "exercicio", "exercicios", "tecnologia", "tech", "games", "jogos", "automotivo", "automotiva", "carro", "moto", "motocicleta", "agro", "agricultura", "jardinagem", "ferramentas", "beleza", "casa", "cozinha", "utilidade", "utilidades", "organizacao", "organizadores", "organizacao de casa"]);
    const words = q.split(" ").filter(word =>
      word.length > 2 && !stopWords.has(word) && !categoryIntentWords.has(word) && !/^\d+$/.test(word)
    );
    const expandedWords = new Set(words);
    for (const word of words) {
      for (const synonym of synonyms[word] || []) {
        for (const part of normalize(synonym).split(" ")) {
          if (part.length > 2) expandedWords.add(part);
        }
      }
    }
    const searchWords = [...expandedWords];
    const popularIntent = /\b(achado|achados|oferta|ofertas|promocao|promocoes|mais vendidos|populares|recomendacao|recomendacoes)\b/.test(q);

    // Conversa geral não deve devolver produtos aleatórios.
    if (!category && !searchWords.length && !popularIntent) return [];

    const candidates = list
      .filter(product =>
        product && product.name && product.image && product.affiliateUrl &&
        /^https:\/\//i.test(product.image) &&
        /^https:\/\//i.test(product.affiliateUrl)
      )
      .map(product => {
        const name = normalize(product.name);
        const description = normalize(product.description);
        const haystack = name + " " + description;
        let score = 0;
        if (category && product.category === category) score += 30;
        let matched = 0;
        for (const word of searchWords) {
          if ((" " + name + " ").includes(" " + word + " ")) {
            score += 8;
            matched++;
          } else if ((" " + description + " ").includes(" " + word + " ")) {
            score += 3;
            matched++;
          }
        }
        return { product, score, matched };
      })
      .filter(item => {
        if (category && item.product.category !== category) return false;
        if (searchWords.length && item.matched === 0) return false;
        if (budget !== null) {
          const price = priceNumber(item.product.price);
          if (price === null || price > budget) return false;
        }
        return true;
      })
      .sort((a, b) =>
        b.score - a.score ||
        (Number(b.product.sales) || 0) - (Number(a.product.sales) || 0) ||
        (Number(b.product.ratingStar) || 0) - (Number(a.product.ratingStar) || 0)
      )
      .slice(0, 12)
      .map(item => item.product);

    return candidates;
  }

  function showProductCards(items) {
    if (!items.length) {
      addMessage("Não encontrei uma opção que corresponda exatamente ao pedido no catálogo atual. Você pode tentar outra categoria ou ampliar a faixa de preço.");
      return;
    }

    const heading = document.createElement("div");
    heading.className = "ai-msg bot";
    heading.textContent = "Algumas opções do catálogo que podem ajudar:";
    messages.appendChild(heading);

    const results = document.createElement("div");
    results.className = "ai-results";

    for (const product of items.slice(0, 8)) {
      const card = document.createElement("article");
      card.className = "ai-result";

      const imageBox = document.createElement("div");
      imageBox.className = "ai-result-image";

      const image = document.createElement("img");
      image.src = product.image;
      image.alt = product.name;
      image.loading = "lazy";
      image.decoding = "async";
      imageBox.appendChild(image);

      const info = document.createElement("div");
      info.className = "ai-result-info";

      const name = document.createElement("strong");
      name.textContent = product.name;

      const details = document.createElement("small");
      const rating = Number(product.ratingStar) > 0
        ? " • ★ " + Number(product.ratingStar).toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })
        : "";
      const sales = Number(product.sales) > 0
        ? " • " + Number(product.sales).toLocaleString("pt-BR") + " vendas"
        : "";
      details.textContent = (product.price || "Consulte na loja") +
        " • " + (product.categoryName || "Achado") + rating + sales;

      const link = document.createElement("a");
      link.className = "ai-result-link";
      link.href = product.affiliateUrl;
      link.target = "_blank";
      link.rel = "nofollow sponsored noopener";
      link.textContent = "VER NA LOJA ↗";

      info.append(name, details, link);
      card.append(imageBox, info);
      results.appendChild(card);
    }

    messages.appendChild(results);
    messages.scrollTop = messages.scrollHeight;
  }

  function setBusy(busy) {
    sending = busy;
    input.disabled = busy;
    const submitButton = form.querySelector('button[type="submit"], button:not([type])');
    if (submitButton) {
      submitButton.disabled = busy;
      submitButton.textContent = busy ? "Enviando..." : "Enviar";
    }
    form.setAttribute("aria-busy", String(busy));
  }

  async function sendMessage(rawMessage) {
    const message = String(rawMessage || "").trim();
    if (!message || sending) return;

    if (message.length > 1500) {
      addMessage("Sua mensagem é muito longa. Escreva até 1.500 caracteres.");
      return;
    }

    addMessage(message, "user");
    input.value = "";
    setMood("thinking");
    setBusy(true);

    const selected = selectProducts(message);
    const context = [
      ...history.slice(-4),
      { role: "visitante", text: message }
    ].map(item => item.role + ": " + item.text).join("\n").slice(-1450);

    const loading = addMessage("Estou iniciando a resposta do Certinho...");

    let requestPhase = "iniciar a conversa";
    try {
      const startResponse = await fetch(WORKER_URL, {
        method: "POST",
        headers: { "Content-Type": "text/plain;charset=UTF-8" },
        body: JSON.stringify({
          message: context,
          products: selected.map(product => ({
            name: product.name,
            category: product.category,
            description: product.description,
            price: product.price,
            rating: product.ratingStar ?? null,
            sales: product.sales ?? null
          }))
        })
      });

      const startData = await startResponse.json().catch(() => ({}));

      if (!startResponse.ok || !startData.success) {
        loading.remove();
        console.error("Certinho Worker:", startResponse.status, startData);
        addMessage(startData.error || "Não consegui iniciar a resposta. Tente novamente.");
        return;
      }

      let finalData = startData;

      // Background interactions return an ID quickly. Poll the Worker for completion.
      if (startData.pending && startData.interaction_id) {
        loading.textContent = "O Certinho está pensando. Já volto com a resposta...";
        const statusUrl = WORKER_URL.replace(/\/$/, "") + "/status";
        const maxAttempts = 36;
        let completed = false;

        requestPhase = "consultar a resposta do Gemini";
        for (let attempt = 0; attempt < maxAttempts; attempt++) {
          await new Promise(resolve => setTimeout(resolve, 2500));

          const statusController = new AbortController();
          const statusTimeout = setTimeout(() => statusController.abort(), 12000);

          try {
            const statusResponse = await fetch(
              statusUrl + "?id=" + encodeURIComponent(startData.interaction_id) + "&attempt=" + attempt,
              {
                method: "GET",
                signal: statusController.signal
              }
            );

            const statusData = await statusResponse.json().catch(() => ({}));

            if (!statusResponse.ok || !statusData.success) {
              throw new Error(statusData.error || "Falha ao consultar a resposta.");
            }

            if (statusData.status === "completed" && typeof statusData.reply === "string") {
              finalData = statusData;
              completed = true;
              break;
            }

            if (statusData.status === "failed" || statusData.status === "cancelled") {
              throw new Error(statusData.error || "O Gemini não conseguiu concluir a resposta.");
            }

            loading.textContent = "O Certinho está preparando a resposta...";
          } finally {
            clearTimeout(statusTimeout);
          }
        }

        if (!completed) {
          throw new Error("A resposta ainda está sendo processada. Envie uma nova mensagem em instantes.");
        }
      }

      loading.remove();

      if (typeof finalData.reply !== "string") {
        addMessage("O Certinho não retornou uma resposta. Tente novamente.");
        return;
      }

      addMessage(finalData.reply);
      history.push(
        { role: "visitante", text: message },
        { role: "Certinho", text: finalData.reply.slice(0, 700) }
      );
      if (history.length > 8) history.splice(0, history.length - 8);

      showProductCards(selected);
    } catch (error) {
      loading.remove();
      console.error("Falha ao conversar com o Certinho:", error);
      addMessage(error instanceof TypeError && error.message === "Failed to fetch"
        ? "A conexão falhou ao " + requestPhase + ". A configuração da conversa foi iniciada, mas não consegui concluir a comunicação. Tente novamente."
        : (error.message || "Não consegui acessar o assistente. Verifique sua conexão e tente novamente."));
    } finally {
      setBusy(false);
      input.focus();
      setMood("idle");
    }
  }

  // Captura o envio antes do antigo comportamento local do beta.
  form.addEventListener("submit", event => {
    event.preventDefault();
    event.stopImmediatePropagation();
    sendMessage(input.value);
  }, true);

  // Captura os atalhos de categoria antes dos antigos listeners do beta.
  document.addEventListener("click", event => {
    const button = event.target.closest(".ai-suggestions button[data-ask]");
    if (!button) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    sendMessage(button.dataset.ask);
  }, true);

  const note = panel.querySelector(".ai-note");
  if (note) note.textContent = "CERTINHO · CURADORIA E CATÁLOGO VITRINE CERTEIRA";
})();
