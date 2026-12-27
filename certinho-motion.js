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

  // Categorias são identificadas por expressões específicas, evitando que
  // palavras genéricas ("suporte", "equipamento", "fitness") desviem a busca.
  const categoryMap = [
    ["games", ["playstation", "ps5", "ps4", "xbox", "nintendo", "switch", "gamepad", "controle gamer", "headset gamer", "mouse gamer", "teclado gamer", "games", "jogos"]],
    ["auto", ["automotivo", "automotiva", "acessorios para carro", "acessorios automotivos", "carro", "moto", "motocicleta", "capacete", "pneu", "suporte para celular de moto", "suporte celular moto", "som automotivo"]],
    ["fitness", ["academia", "fitness", "musculacao", "halter", "halteres", "anilha", "kettlebell", "faixa elastica de treino", "elastico para treino", "colchonete", "tapete yoga", "yoga", "pilates", "corda de pular", "banco supino", "barra fixa", "luva de academia", "equipamento de treino"]],
    ["agro", ["agro", "agricultura", "agricola", "campo", "rural", "fazenda", "jardinagem", "irrigacao", "rocadeira", "motosserra", "pulverizador agricola", "ferramenta de jardim", "poda"]],
    ["tools", ["ferramentas", "furadeira", "parafusadeira", "lixadeira", "esmerilhadeira", "chave de impacto", "alicate", "broca", "serra eletrica", "pistola de pintura", "ferramentas eletricas"]],
    ["beauty", ["beleza", "skincare", "skin care", "protetor solar", "serum", "hidratante facial", "creme facial", "retinol", "niacinamida", "maquiagem", "batom", "manicure", "pedicure", "esmalte"]],
    ["perfume", ["perfume", "perfumes", "fragrancia", "colonia", "body splash", "eau de parfum"]],
    ["tech", ["tecnologia", "eletronicos", "eletronico", "celular", "smartphone", "iphone", "tablet", "notebook", "fone", "fone bluetooth", "fone de ouvido", "headphone", "smartwatch", "relogio inteligente", "power bank", "carregador", "cabo usb", "hub usb", "webcam", "camera wifi", "monitor", "ssd", "mouse", "teclado", "projetor", "roteador", "suporte para celular", "tripé"]],
    ["casa", ["casa", "cozinha", "panela", "air fryer", "liquidificador", "cafeteira", "marmita", "potes", "organizacao domestica", "organizadores para casa", "limpeza domestica", "ventilador", "luminaria", "cortina", "tapete", "mesa", "cadeira", "sofa"]],
    ["util", ["utilidade", "utilidades", "dia a dia", "organizacao", "organizadores", "viagem", "necessaire", "garrafa", "squeeze", "papelaria"]]
  ];

  const stopWords = new Set([
    "quero", "mostrar", "mostre", "encontre", "produto", "produtos", "para",
    "com", "uma", "uns", "das", "dos", "mais", "interessantes", "buscar",
    "pesquisar", "por", "favor", "me", "um", "de", "do", "da", "qual",
    "quais", "melhor", "melhores", "barato", "baratos", "barata", "ver",
    "mostra", "opcoes", "opcao", "oi", "ola", "bom", "boa", "dia",
    "tarde", "noite", "tudo", "bem", "obrigado", "obrigada", "sobre",
    "busco", "procuro", "tem", "algum", "alguma", "ate", "reais", "algo", "bom", "bons", "boa", "boas", "treinar", "academia", "fitness", "musculacao", "treino", "exercicio", "exercicios", "carro", "moto", "automotivo", "automotiva", "tecnologia", "tech", "casa", "cozinha", "games", "gamer", "agro", "rural", "fazenda", "jardinagem", "ferramentas", "ferramenta", "beleza", "skincare", "perfume", "perfumes", "utilidade", "utilidades", "vendido", "vendidos", "oferta", "ofertas", "promocao", "promocoes", "popular", "populares", "recomendacao", "recomendacoes", "categoria", "categorias", "pesquisa", "busca", "algo", "coisa", "itens"
  ]);

  const synonyms = {
    celular: ["smartphone", "telefone"],
    smartphone: ["celular", "telefone"],
    fone: ["fone de ouvido", "headphone", "audio"],
    halter: ["halteres", "peso", "musculacao"],
    halteres: ["halter", "peso", "musculacao"],
    treino: ["academia", "exercicio", "fitness"],
    tenis: ["calcado esportivo"],
    maquiagem: ["beleza", "cosmetico"],
    furadeira: ["parafusadeira", "ferramenta"],
    moto: ["motocicleta", "veicular"],
    carro: ["automotivo", "veicular"],
    cozinha: ["panela", "utensilio", "liquidificador"]
  };

  const categoryWeights = {
    games: [["playstation", 9], ["ps5", 9], ["ps4", 9], ["xbox", 9], ["nintendo", 9], ["switch", 9], ["gamepad", 9], ["controle gamer", 9], ["headset gamer", 9], ["mouse gamer", 9], ["teclado gamer", 9], ["fone de ouvido gamer", 9], ["gamer", 7], ["games", 4], ["jogos", 4]],
    auto: [["automotivo", 9], ["automotiva", 9], ["veicular", 9], ["motocicleta", 9], ["capacete", 9], ["pneu", 9], ["retrovisor", 9], ["carro", 7], ["moto", 7], ["scanner automotivo", 9], ["som automotivo", 9], ["suporte para celular de moto", 9]],
    fitness: [["halter", 9], ["halteres", 9], ["anilha", 9], ["kettlebell", 9], ["musculacao", 7], ["caneleira", 8], ["corda de pular", 8], ["banco supino", 9], ["barra fixa", 8], ["colchonete", 8], ["tapete yoga", 8], ["yoga", 6], ["pilates", 6], ["esteira eletrica", 9], ["esteira ergometrica", 9], ["bicicleta ergometrica", 9], ["bike spinning", 9], ["eliptico", 8], ["step fitness", 8], ["creatina", 9], ["whey", 9], ["shaker", 7], ["academia", 3], ["fitness", 3], ["treino", 3], ["treinar em casa", 5], ["exercicio", 5]],
    agro: [["jardinagem", 9], ["irrigacao", 9], ["rocadeira", 9], ["motosserra", 9], ["mangueira de jardim", 9], ["pulverizador agricola", 9], ["ferramenta de jardim", 8], ["poda", 8], ["horta", 8], ["fazenda", 7], ["agricola", 7], ["rural", 6], ["agro", 6]],
    tools: [["furadeira", 9], ["parafusadeira", 9], ["lixadeira", 9], ["esmerilhadeira", 9], ["chave de impacto", 9], ["pistola de pintura", 9], ["ferramentas eletricas", 8], ["ferramentas", 7], ["ferramenta", 7], ["broca", 8], ["alicate", 7], ["serra eletrica", 8]],
    beauty: [["skincare", 9], ["skin care", 9], ["protetor solar", 9], ["serum", 8], ["retinol", 9], ["niacinamida", 9], ["maquiagem", 7], ["batom", 8], ["manicure", 8], ["pedicure", 8], ["esmalte", 8], ["beleza", 3]],
    perfume: [["body splash", 9], ["eau de parfum", 9], ["perfume", 7], ["fragrancia", 7], ["colonia", 7], ["parfum", 8]],
    tech: [["smartphone", 9], ["celular", 9], ["iphone", 9], ["tablet", 9], ["notebook", 9], ["smartwatch", 9], ["relogio inteligente", 9], ["fone bluetooth", 7], ["fone de ouvido", 7], ["fone", 6], ["headphone", 7], ["earbuds", 7], ["power bank", 9], ["carregador", 6], ["cabo usb", 7], ["hub usb", 8], ["camera wifi", 9], ["webcam", 9], ["ssd", 8], ["monitor", 7], ["projetor", 8], ["roteador", 8], ["tecnologia", 3], ["eletronico", 5]],
    casa: [["liquidificador", 9], ["air fryer", 9], ["panela", 8], ["cafeteira", 9], ["marmita", 8], ["pote hermetico", 9], ["potes", 7], ["cozinha", 6], ["organizador", 6], ["ventilador", 8], ["mesa de cabeceira", 9], ["sofa", 8], ["esteira para sofa", 9], ["casa", 3], ["limpeza domestica", 7]],
    util: [["utilidades", 5], ["utilidade", 5], ["dia a dia", 3], ["necessaire", 4], ["viagem", 4], ["garrafa", 4], ["squeeze", 4]]
  };

  function detectCategory(query) {
    const q = " " + normalize(query) + " ";
    let bestCategory = null;
    let bestScore = 0;
    for (const [category, terms] of Object.entries(categoryWeights)) {
      let score = 0;
      for (const [term, weight] of terms) {
        if (q.includes(" " + normalize(term) + " ")) score = Math.max(score, weight);
      }
      if (score > bestScore) {
        bestCategory = category;
        bestScore = score;
      }
    }
    return bestCategory;
  }

  function selectProducts(query) {
    const list = Array.isArray(products) ? products : [];
    const q = normalize(query);
    const category = detectCategory(q);
    const budgetSource = String(query || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    const budgetMatch = budgetSource.match(/(?:ate|menos de|no maximo|maximo|abaixo de)\s*r?\$?\s*(\d{1,5}(?:[.,]\d{1,2})?)/i);
    const budget = budgetMatch ? Number(budgetMatch[1].replace(",", ".")) : null;
    const priceNumber = value => {
      const raw = String(value || "").replace(/[^0-9,.]/g, "");
      if (!raw) return null;
      const normalized = raw.includes(",")
        ? raw.replace(/\./g, "").replace(",", ".")
        : raw;
      const number = Number(normalized);
      return Number.isFinite(number) ? number : null;
    };

    const words = q.split(" ").filter(word =>
      word.length > 2 && !stopWords.has(word) && !/^\d+$/.test(word)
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
        (Number(b.product.ratingStar) || 0) - (Number(a.product.ratingStar) || 0) ||
        (Number(b.product.sales) || 0) - (Number(a.product.sales) || 0)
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
