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
      .replace(/[\u0300-\u036f]/g, "");
  }

  const categoryRules = [
    { key: "games", terms: [["playstation", 7], ["ps5", 7], ["ps4", 7], ["xbox", 7], ["nintendo switch", 7], ["gamepad", 7], ["headset gamer", 7], ["mouse gamer", 7], ["teclado gamer", 7], ["gamer", 6], ["videogame", 6]] },
    { key: "fitness", terms: [["halter", 7], ["halteres", 7], ["anilha", 7], ["kettlebell", 7], ["musculacao", 7], ["academia", 3], ["fitness", 3], ["treino", 3], ["treinar em casa", 4], ["exercicio", 5], ["esteira", 6], ["bicicleta ergometrica", 7], ["bike spinning", 7], ["eliptico", 6], ["step fitness", 6], ["caneleira", 7], ["corda de pular", 7], ["colchonete", 6], ["yoga", 6], ["pilates", 6], ["creatina", 7], ["whey", 7], ["shaker", 6]] },
    { key: "auto", terms: [["automotivo", 7], ["automotiva", 7], ["carro", 6], ["moto", 6], ["motocicleta", 7], ["veicular", 7], ["pneu", 7], ["capacete", 7], ["scanner automotivo", 7], ["som automotivo", 7]] },
    { key: "agro", terms: [["agro", 6], ["rural", 6], ["fazenda", 6], ["sitio", 6], ["jardinagem", 7], ["irrigacao", 7], ["rocadeira", 7], ["motosserra", 7], ["horta", 6], ["pulverizador agricola", 7]] },
    { key: "tools", terms: [["ferramenta", 6], ["furadeira", 7], ["parafusadeira", 7], ["lixadeira", 7], ["esmerilhadeira", 7], ["chave de impacto", 7], ["broca", 6], ["trena", 6], ["solda eletrica", 7]] },
    { key: "beauty", terms: [["skincare", 7], ["protetor solar", 7], ["serum", 6], ["retinol", 7], ["niacinamida", 7], ["maquiagem", 6], ["batom", 7], ["hidratante facial", 7], ["esmalte", 7], ["beleza", 3]] },
    { key: "perfume", terms: [["perfume", 6], ["body splash", 7], ["parfum", 7], ["colonia", 6], ["fragrancia", 6]] },
    { key: "tech", terms: [["celular", 7], ["smartphone", 7], ["iphone", 7], ["tablet", 7], ["notebook", 7], ["smartwatch", 7], ["relogio inteligente", 7], ["fone", 5], ["headphone", 6], ["headset bluetooth", 6], ["earbuds", 6], ["power bank", 7], ["carregador", 5], ["cabo usb", 6], ["camera wifi", 7], ["webcam", 7], ["roteador", 7], ["ssd", 7], ["monitor", 6], ["tecnologia", 3], ["eletronico", 5]] },
    { key: "casa", terms: [["cozinha", 5], ["panela", 6], ["air fryer", 7], ["liquidificador", 7], ["marmita", 6], ["pote hermetico", 7], ["organizador", 5], ["limpeza domestica", 6], ["ventilador", 6], ["cama", 5], ["mesa", 4], ["casa", 3]] },
    { key: "util", terms: [["utilidades", 5], ["utilidade", 5], ["dia a dia", 3]] }
  ];

  const stopWords = new Set([
    "quero", "mostrar", "mostre", "encontre", "produto", "produtos", "para",
    "com", "uma", "uns", "das", "dos", "mais", "interessantes", "buscar",
    "pesquisar", "por", "favor", "me", "um", "de", "do", "da", "qual",
    "quais", "melhor", "melhores", "barato", "baratos", "barata", "achado",
    "achados", "ver", "mostra", "opcoes", "opcao", "oi", "ola", "bom",
    "boa", "dia", "tarde", "noite", "tudo", "bem", "obrigado", "obrigada",
    "fale", "sobre", "busco", "procuro", "ate", "menos", "abaixo", "no", "algo", "algum", "alguma", "coisa", "coisas", "oferta", "ofertas", "promocao", "promocoes", "vendidos", "popular", "populares", "recomendacao", "recomendacoes",
    "maximo", "por", "favor", "um", "uma", "em", "na", "no", "dos", "das"
  ]);

  const synonymGroups = [
    ["fone", "fones", "fone bluetooth", "headphone", "headphones", "earbud", "earbuds", "auricular"],
    ["halter", "halteres", "peso", "pesos", "anilha", "anilhas", "kettlebell"],
    ["smartwatch", "relogio inteligente", "relogio esportivo"],
    ["carregador", "fonte", "adaptador de energia"],
    ["organizador", "organizadores", "caixa organizadora", "cesto organizador"],
    ["furadeira", "parafusadeira", "furadeira parafusadeira"],
    ["controle gamer", "gamepad", "controle ps5", "controle xbox"]
  ];

  function detectCategory(query) {
    let best = null;
    let bestScore = 0;
    for (const rule of categoryRules) {
      let score = 0;
      for (const [term, weight] of rule.terms) {
        if (query.includes(normalize(term))) score = Math.max(score, weight);
      }
      if (score > bestScore) {
        best = rule.key;
        bestScore = score;
      }
    }
    return best;
  }

  function selectProducts(query) {
    const list = Array.isArray(products) ? products : [];
    const q = normalize(query);
    const category = detectCategory(q);
    const popularIntent = /\b(achado|achados|oferta|ofertas|promocao|promocoes|mais vendidos|populares|recomendacao|recomendacoes)\b/.test(q);
    const budgetMatch = q.match(/(?:ate|menos de|no maximo|maximo|por ate|abaixo de)\s*r?\$?\s*(\d{1,5}(?:[.,]\d{1,2})?)/i);
    const budget = budgetMatch ? Number(budgetMatch[1].replace(",", ".")) : null;
    const priceNumber = value => {
      const match = String(value || "").replace(/\s/g, "").match(/(?:R\$)?([\d.]+,\d{2}|\d+(?:\.\d{1,2})?)/i);
      if (!match) return null;
      const raw = match[1];
      return raw.includes(",") ? Number(raw.replace(/\./g, "").replace(",", ".")) : Number(raw);
    };

    const rawTerms = q.split(/\s+/).filter(word => word.length > 2 && !/^\\d+$/.test(word) && !stopWords.has(word));
    const categoryOnlyTerms = new Set([
      "tecnologia", "tech", "academia", "fitness", "treino", "treinar", "exercicio", "exercicios", "musculacao",
      "casa", "cozinha", "games", "gamer", "automotivo", "automotiva",
      "carro", "moto", "agro", "rural", "fazenda", "jardinagem",
      "ferramentas", "ferramenta", "beleza", "skincare", "perfume",
      "perfumes", "utilidade", "utilidades"
    ]);
    const queryTerms = rawTerms.filter(word => !categoryOnlyTerms.has(word));
    const expandedGroups = synonymGroups.filter(group =>
      group.some(term => q.includes(normalize(term)))
    );
    const expandedTerms = [...new Set([
      ...queryTerms,
      ...expandedGroups.flat().map(normalize)
    ])];

    // Category-only questions show that category; greetings never trigger random products.
    if (!category && !expandedTerms.length && !popularIntent) return [];

    return list
      .filter(product =>
        product && product.name && product.image && product.affiliateUrl &&
        /^https:\/\//i.test(product.image) &&
        /^https:\/\//i.test(product.affiliateUrl)
      )
      .map(product => {
        const name = normalize(product.name);
        const haystack = normalize([
          product.name, product.categoryName, product.description, product.category
        ].join(" "));
        let score = category && product.category === category ? 8 : 0;
        if (expandedTerms.length) {
          const uniqueGroups = expandedGroups.length ? expandedGroups : [];
          for (const term of expandedTerms) {
            if (name.includes(term)) score += 4;
            else if (haystack.includes(term)) score += 2;
          }
          // A synonym family counts as one concept, avoiding a fake score boost.
          for (const group of uniqueGroups) {
            if (group.some(term => name.includes(normalize(term)))) score += 3;
          }
        }
        return { product, score };
      })
      .filter(item => {
        if (category && item.product.category !== category) return false;
        if (expandedTerms.length && item.score <= (category ? 8 : 0)) return false;
        if (budget !== null) {
          const price = priceNumber(item.product.price);
          if (price === null || price > budget) return false;
        }
        return true;
      })
      .sort((a, b) =>
        b.score - a.score ||
        (Number(b.product.ratingStar) || 0) - (Number(a.product.ratingStar) || 0) ||
        (Number(b.product.sales) || 0) - (Number(a.product.sales) || 0)
      )
      .slice(0, 8)
      .map(item => item.product);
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

    for (const product of items) {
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
