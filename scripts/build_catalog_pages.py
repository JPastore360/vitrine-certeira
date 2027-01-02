#!/usr/bin/env python3
"""Build static, crawlable product grids and category landing pages for Vitrine Certeira."""
from __future__ import annotations

import html
import json
import math
import re
import unicodedata
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import urlparse

from product_taxonomy import classify_product_category
from analytics_tracking import analytics_tracking_script

ROOT = Path(__file__).resolve().parents[1]
FEED_FILE = ROOT / "data" / "shopee-products.json"
HOME_FILE = ROOT / "index.html"
SITEMAP_FILE = ROOT / "sitemap.xml"
BASE_URL = "https://vitrinecerteira.com.br"

CATEGORY_META = {
    "tech": {
        "slug": "tecnologia", "name": "Tecnologia", "emoji": "📱",
        "title": "Achados de tecnologia e acessórios | Vitrine Certeira",
        "description": "Seleção de acessórios, áudio, carregadores e gadgets. Compare compatibilidade, especificações, avaliações e preços antes de escolher.",
        "intro": "Reunimos acessórios e dispositivos de tecnologia encontrados na curadoria da Vitrine Certeira. A lista é atualizada quando novos itens passam pelos critérios de imagem, preço, link de afiliado e avaliação. Antes de comprar, confira a compatibilidade com seu aparelho e as especificações diretamente na loja.",
        "tips": ["Confirme compatibilidade com o modelo e a versão do seu aparelho.", "Compare conexões, potência, capacidade e recursos que você realmente vai usar.", "Leia avaliações recentes e confira a reputação do vendedor.", "Verifique garantia, prazo, frete e política de devolução na loja."],
        "guide": "tecnologia.html",
    },
    "fitness": {
        "slug": "academia-fitness", "name": "Academia & Fitness", "emoji": "🏋️",
        "title": "Achados de academia, musculação e fitness | Vitrine Certeira",
        "description": "Equipamentos, acessórios de musculação, treino em casa, yoga e fitness. Compare avaliações, medidas, materiais e segurança.",
        "intro": "Produtos para academia, musculação e exercícios em casa selecionados por vendas, avaliação, comissão, imagem e link de afiliado. Confira medidas, capacidade e instruções de uso de cada equipamento antes de comprar.",
        "tips": ["Confira as dimensões e a carga máxima suportada antes da compra.", "Prefira produtos com avaliações verificadas e descrição detalhada.", "Observe materiais, acabamento, estabilidade e garantia.", "Use acessórios e equipamentos conforme as orientações do fabricante."],
        "guide": "categorias.html",
    },

    "casa": {
        "slug": "casa-cozinha", "name": "Casa & Cozinha", "emoji": "🏠",
        "title": "Achados para casa e cozinha | Vitrine Certeira",
        "description": "Produtos para cozinha, organização e rotina doméstica. Compare medidas, materiais, facilidade de limpeza, voltagem e custo-benefício.",
        "intro": "Esta seleção reúne utilidades para cozinha e casa encontradas na curadoria da Vitrine Certeira. Os itens entram no catálogo quando apresentam informações básicas, imagem e link de afiliado válidos. Compare medidas e materiais com o espaço disponível e confira as condições atuais na loja.",
        "tips": ["Meça o espaço antes de escolher organizadores e utensílios.", "Confira material, capacidade, dimensões e facilidade de limpeza.", "Em aparelhos elétricos, confirme a voltagem e a potência.", "Compare o preço final com frete e condições de entrega."],
        "guide": "casa-utilidades.html",
    },
    "tools": {
        "slug": "ferramentas", "name": "Ferramentas", "emoji": "🧰",
        "title": "Achados de ferramentas e equipamentos | Vitrine Certeira",
        "description": "Ferramentas manuais e elétricas para manutenção e pequenos reparos. Compare potência, encaixes, acessórios e segurança.",
        "intro": "Nesta página você encontra ferramentas e acessórios selecionados para tarefas domésticas, manutenção e uso profissional leve. A ferramenta correta depende do serviço, da frequência de uso e dos materiais envolvidos; confira sempre as especificações e recomendações do fabricante.",
        "tips": ["Defina a tarefa antes de escolher o tipo e a potência da ferramenta.", "Confira encaixes, medidas, acessórios e disponibilidade de peças.", "Verifique tensão elétrica, bateria e compatibilidade dos componentes.", "Use os equipamentos de proteção indicados e siga o manual do fabricante."],
        "guide": "ferramentas.html",
    },
    "auto": {
        "slug": "automotivo", "name": "Automotivo", "emoji": "🚘",
        "title": "Achados automotivos para carro e moto | Vitrine Certeira",
        "description": "Acessórios e itens automotivos para carro e moto. Confira compatibilidade, instalação, segurança, materiais e custo-benefício.",
        "intro": "A curadoria automotiva reúne acessórios e utilidades para carro e moto. Antes de escolher, confira se o produto serve para o modelo, ano e versão do veículo. Itens relacionados à segurança e à instalação devem seguir as especificações do fabricante e as regras aplicáveis.",
        "tips": ["Confirme modelo, ano, versão e medidas de compatibilidade.", "Verifique se a instalação exige profissional especializado.", "Em itens elétricos, confira tensão, conectores e consumo.", "Não substitua peças de segurança por acessórios sem especificação adequada."],
        "guide": "automotivo.html",
    },
    "agro": {
        "slug": "agro-campo", "name": "Agro & Campo", "emoji": "🌱",
        "title": "Achados para agro, sítio e vida rural | Vitrine Certeira",
        "description": "Ferramentas, acessórios e utilidades para sítio e fazenda. Compare capacidade, resistência, manutenção e adequação ao trabalho.",
        "intro": "Esta seleção reúne itens úteis para o campo, jardinagem e rotina rural. Poeira, umidade, exposição ao sol, frequência de uso e disponibilidade de peças influenciam a durabilidade. Confira as especificações e a assistência disponível antes de comprar.",
        "tips": ["Considere poeira, umidade, sol e intensidade de uso no ambiente.", "Compare capacidade, autonomia, dimensões e materiais.", "Confira bateria, peças de reposição e facilidade de manutenção.", "Para produtos de aplicação, siga o rótulo e as orientações técnicas do fabricante."],
        "guide": "guia-produtos-rurais.html",
    },
    "perfume": {
        "slug": "perfumes-cuidados", "name": "Perfumes", "emoji": "🌸",
        "title": "Achados de perfumes | Vitrine Certeira",
        "description": "Perfumes e fragrâncias selecionados. Compare família olfativa, concentração, volume, procedência, vendedor e preço por mililitro.",
        "intro": "Esta seleção reúne fragrâncias para diferentes estilos e ocasiões. Compare família olfativa, concentração, volume e preço por mililitro. Confira fabricante, procedência, vendedor e condições atualizadas antes de comprar.",
        "tips": ["Compare família olfativa, notas e concentração descritas pelo fabricante.","Confira volume e compare o preço por mililitro entre apresentações.","Verifique procedência, lacre, vendedor e política de devolução.","Considere que a percepção e a duração da fragrância variam conforme pele, clima e uso."],
        "guide": "perfumes.html",
    },
    "beauty": {
        "slug": "beleza-skincare", "name": "Beleza & Skincare", "emoji": "🧴",
        "title": "Achados de beleza e skincare | Vitrine Certeira",
        "description": "Produtos de beleza e skincare selecionados. Compare composição, tipo de pele indicado, modo de uso, procedência, avaliação e condições da oferta.",
        "intro": "Esta seleção reúne produtos de cuidados com a pele, como séruns, hidratantes e protetores solares. Compare composição, ativos informados pelo fabricante, tipo de pele indicado e modo de uso. Confira procedência, vendedor, preço final e condições atualizadas na loja antes de comprar.",
        "tips": ["Confira a composição e os ativos informados pelo fabricante; não presuma resultados que o anúncio não comprove.","Verifique o tipo de pele indicado, o modo de uso e os alertas do fabricante.","Compare volume, quantidade por embalagem e preço por unidade ou mililitro.","Confira procedência, vendedor, avaliações recentes, frete e política de devolução."],
        "guide": "guia-compra.html",
    },
    "games": {
        "slug": "games", "name": "Games & Acessórios", "emoji": "🎮",
        "title": "Achados gamer, controles e acessórios | Vitrine Certeira",
        "description": "Controles, periféricos e acessórios gamer. Confira plataforma compatível, conexão, ergonomia e especificações.",
        "intro": "Aqui reunimos acessórios para jogos e equipamentos relacionados a PC, consoles e dispositivos móveis. A compatibilidade é essencial: confirme a plataforma, os sistemas suportados e os recursos que funcionam em cada aparelho antes de fechar o pedido.",
        "tips": ["Confirme compatibilidade com PC, PlayStation, Xbox, Switch ou celular.", "Compare conexão com fio, Bluetooth, receptor e latência anunciada.", "Considere ergonomia, peso, autonomia e conforto.", "Confira garantia e política de troca para periféricos."],
        "guide": "games.html",
    },
    "util": {
        "slug": "utilidades", "name": "Utilidades", "emoji": "✨",
        "title": "Achados e utilidades do dia a dia | Vitrine Certeira",
        "description": "Utilidades para a rotina e para casa. Compare função, tamanho, material e avaliações antes de escolher.",
        "intro": "Itens práticos podem facilitar tarefas do cotidiano, mas a escolha depende de medidas, material e frequência de uso. Confira os detalhes do anúncio e compare opções antes de comprar.",
        "tips": ["Confira dimensões e material.", "Compare a função anunciada com sua necessidade real.", "Leia avaliações e verifique fotos de compradores.", "Considere frete, prazo e facilidade de devolução."],
        "guide": "casa-utilidades.html",
    },
}


COMMERCIAL_GUIDES = [
    {
        "slug": "tira-manchas-e-limpeza",
        "title": "Tira-manchas para roupas: como comparar opções e escolher",
        "description": "Compare opções de tira-manchas, percarbonato e limpeza de lavadora. Veja critérios de escolha, avaliações e ofertas disponíveis.",
        "h1": "Tira-manchas e produtos de limpeza: compare antes de comprar",
        "eyebrow": "GUIA DE COMPRA • LIMPEZA",
        "intro": "A escolha de um produto para remover manchas depende do tecido, da sujeira e das instruções de uso. Reunimos opções do catálogo com dados de vendas, avaliação e comissão informados pela loja para facilitar a comparação — sem substituir o rótulo ou as orientações do fabricante.",
        "category": "casa",
        "match": r"percarbonato|tira manchas|limpa lavadora|pastilha.*lavadora|mop|limpador",
        "criteria": [
            "Identifique o tecido e confira se o produto é indicado para roupas brancas, coloridas ou para superfícies específicas.",
            "Leia a composição, a diluição e o tempo de ação indicados no rótulo; não misture produtos de limpeza.",
            "Compare quantidade e preço por unidade ou peso, não apenas o valor da embalagem.",
            "Confira avaliações recentes, vendedor, frete e política de devolução na página da loja."
        ],
        "faqs": [
            ("Percarbonato serve para qualquer tecido?", "Não presuma que serve para todos. Consulte o rótulo, verifique as restrições do fabricante e faça o teste recomendado em uma área discreta quando aplicável."),
            ("Posso misturar tira-manchas com outros produtos?", "Não misture produtos de limpeza. Siga a instrução de uso e os avisos de segurança de cada fabricante."),
            ("Como comparar embalagens de tamanhos diferentes?", "Compare o preço por grama ou por aplicação, considerando a dosagem indicada no rótulo e não apenas o preço total.")
        ],
        "empty": "A seleção será exibida quando houver produtos que atendam aos critérios de qualidade e tenham correspondência clara com este tema."
    },
    {
        "slug": "fones-bluetooth",
        "title": "Fones Bluetooth: o que comparar antes de escolher",
        "description": "Compare fones Bluetooth sem fio por compatibilidade, encaixe, microfone, autonomia e avaliações. Veja ofertas selecionadas do catálogo.",
        "h1": "Fones Bluetooth: compare recursos antes de comprar",
        "eyebrow": "GUIA DE COMPRA • ÁUDIO",
        "intro": "O melhor fone depende de como você pretende usar: chamadas, música, academia ou deslocamentos. Esta seleção reúne fones identificados no catálogo e prioriza dados de vendas, avaliação e comissão informados nas ofertas. Confira as especificações completas antes de decidir.",
        "category": "tech",
        "match": r"fone|fones|headphone|earbud|airdot|auricular",
        "criteria": [
            "Confirme se o fone é compatível com seu celular, computador ou console e verifique o tipo de conexão.",
            "Para chamadas, procure informações sobre microfone e redução de ruído; não confunda isso com cancelamento ativo de ruído para ouvir música.",
            "Compare autonomia anunciada do fone e do estojo, tempo de recarga e tipo de conector.",
            "Considere formato, ponteiras, conforto e resistência à água conforme o uso pretendido."
        ],
        "faqs": [
            ("Todo fone Bluetooth funciona em qualquer celular?", "A compatibilidade depende do aparelho, do sistema e dos recursos suportados. Confira os requisitos do anúncio e do fabricante."),
            ("O que devo olhar para usar em chamadas?", "Verifique se há microfone, como ele é descrito e se o anúncio informa redução de ruído nas chamadas. Procure avaliações que mencionem esse uso."),
            ("A autonomia anunciada é garantida?", "A duração real varia conforme volume, chamadas, codec, bateria e condições de uso. Use a especificação como referência, não como garantia.")
        ],
        "empty": "Novos fones serão incluídos quando houver dados suficientes de vendas, avaliação, preço e link de afiliado."
    },
    {
        "slug": "organizadores-para-casa",
        "title": "Organizadores para casa: compare medidas, materiais e uso",
        "description": "Veja organizadores para banheiro, cozinha, guarda-roupa e sapatos. Compare dimensões, instalação, capacidade e avaliações.",
        "h1": "Organizadores para casa: escolha pelo espaço e pela função",
        "eyebrow": "GUIA DE COMPRA • CASA",
        "intro": "Organizadores funcionam melhor quando correspondem ao espaço e ao tipo de objeto que precisam guardar. Reunimos opções do catálogo para banheiro, cozinha, armários e calçados. Antes da compra, compare dimensões, material e forma de instalação.",
        "category": "casa",
        "match": r"organizador|sapateira|prateleira|porta shampoo|dispenser|cesto|pote hermético|caixa.*armazenamento",
        "criteria": [
            "Meça largura, altura e profundidade do local e compare com as medidas externas do produto.",
            "Confira capacidade, peso suportado, material e instruções de limpeza.",
            "Em modelos adesivos ou sem furo, verifique o tipo de superfície indicado e o tempo de cura da fixação.",
            "Para cozinha e geladeira, confira se o material é adequado ao contato e à temperatura previstos pelo fabricante."
        ],
        "faqs": [
            ("Como escolher uma sapateira?", "Considere quantidade e tipo de calçados, espaço disponível, altura entre prateleiras, estabilidade e material da estrutura."),
            ("Organizador adesivo aguenta qualquer parede?", "Não. A fixação depende da superfície, umidade, preparação e peso. Siga os limites e as instruções do fabricante."),
            ("Vale escolher pelo número de andares?", "Compare também as dimensões de cada nicho, a capacidade total, a estabilidade e o espaço que o produto ocupa.")
        ],
        "empty": "A página mostrará opções assim que produtos de organização compatíveis passarem pela curadoria."
    },
    {
        "slug": "cuidados-automotivos",
        "title": "Cuidados automotivos: compare acessórios para carro e moto",
        "description": "Compare produtos de cuidado automotivo, limpeza, proteção e acessórios para carro e moto. Confira compatibilidade e instruções.",
        "h1": "Cuidados automotivos: o que conferir antes de comprar",
        "eyebrow": "GUIA DE COMPRA • AUTOMOTIVO",
        "intro": "Produtos automotivos atendem a necessidades diferentes: limpeza, acabamento, proteção e acessórios. A seleção abaixo considera itens classificados na categoria automotiva do catálogo. Confirme aplicação, compatibilidade com o veículo e instruções do fabricante antes de usar.",
        "category": "auto",
        "match": r".*",
        "criteria": [
            "Identifique se o produto é destinado à pintura, plástico, vidro, pneu, interior ou outra superfície específica.",
            "Confira compatibilidade com modelo, ano e versão do veículo quando se tratar de peça ou acessório.",
            "Leia as instruções de aplicação, cuidados, restrições e equipamentos de proteção indicados pelo fabricante.",
            "Compare quantidade, acessórios incluídos, reputação do vendedor, garantia e política de devolução."
        ],
        "faqs": [
            ("Cera automotiva serve para qualquer pintura?", "Confira a indicação do fabricante, o estado da superfície e as restrições de aplicação antes de usar."),
            ("Posso usar o mesmo limpador no interior e na pintura?", "Não presuma que sim. Produtos são formulados para superfícies diferentes; siga o rótulo e a indicação de uso."),
            ("Como verificar se um acessório serve no meu veículo?", "Compare modelo, ano, versão, medidas e conectores. Em caso de dúvida, confirme com o fabricante ou instalador qualificado.")
        ],
        "empty": "A seleção automotiva será atualizada conforme produtos relevantes passarem pelos critérios de qualidade."
    },
    {
        "slug": "ventiladores-para-casa",
        "title": "Ventiladores para casa: como comparar modelos de mesa e teto",
        "description": "Compare ventiladores de mesa, teto e portáteis por tamanho, potência, voltagem, instalação e recursos.",
        "h1": "Ventiladores para casa: compare tamanho, potência e instalação",
        "eyebrow": "GUIA DE COMPRA • CASA",
        "intro": "Antes de escolher um ventilador, considere o tamanho do ambiente, o local de instalação, a voltagem e o nível de ruído esperado. A seleção reúne modelos identificados no catálogo; confira os dados técnicos e as condições atualizadas na loja.",
        "category": "casa",
        "match": r"ventilador",
        "exclude": r"escova|limpador|espanador",
        "criteria": [
            "Escolha entre mesa, parede, teto ou portátil conforme o ambiente e a instalação disponível.",
            "Confira diâmetro, potência, número de velocidades, voltagem e consumo informado pelo fabricante.",
            "Considere ruído, facilidade de limpeza, estabilidade e disponibilidade de peças.",
            "Para modelos de teto, verifique peso, fixação e necessidade de instalação por profissional qualificado."
        ],
        "faqs": [
            ("Ventilador mais potente é sempre melhor?", "Não necessariamente. Considere o tamanho do ambiente, vazão de ar informada, ruído, consumo e finalidade."),
            ("Como escolher entre 127 V e 220 V?", "Confira a tensão disponível no local e escolha um modelo compatível. Não conecte o aparelho a uma tensão diferente da indicada."),
            ("O que observar em um ventilador de teto?", "Verifique dimensões, peso, tipo de fixação, tensão, controle e requisitos de instalação descritos pelo fabricante.")
        ],
        "empty": "A seleção será preenchida quando houver modelos que atendam aos critérios comerciais e tenham correspondência com este guia."
    }
,
    {
        "slug": "suportes-para-celular",
        "title": "Suporte para celular: compare modelos de mesa, carro e bicicleta",
        "description": "Compare suportes para celular e tablet por tipo de fixação, ajuste, compatibilidade e estabilidade. Veja ofertas selecionadas.",
        "h1": "Suportes para celular: escolha o modelo certo para cada uso",
        "eyebrow": "GUIA DE COMPRA • ACESSÓRIOS",
        "intro": "Um suporte de mesa atende a uma necessidade diferente de um suporte para carro ou bicicleta. Nesta seleção, reunimos modelos encontrados no catálogo e organizamos a comparação por tipo de uso. Antes de comprar, confira as medidas do aparelho, o sistema de fixação e as condições reais de utilização.",
        "category": "tech",
        "match": r"suporte\s*(para\s*)?(celular|smartphone|tablet)|suporte.*(carro|veicular|moto|bicicleta|bike)",
        "exclude": r"controle remoto|lente|ampliadora|patch|cordão",
        "criteria": [
            "Defina onde o suporte será usado: mesa, carro, moto, bicicleta, parede ou outra superfície.",
            "Confira a faixa de tamanho do aparelho, a largura da capa e o peso máximo suportado.",
            "Compare estabilidade, articulação, rotação, material e facilidade de ajuste.",
            "Em suportes veiculares, confira o tipo de fixação e se ele não prejudica a visibilidade nem interfere nos comandos do veículo."
        ],
        "faqs": [
            ("Qual suporte é melhor para usar na mesa?", "Compare a estabilidade da base, a regulagem de altura e inclinação, o espaço ocupado e a compatibilidade com o tamanho do aparelho."),
            ("Todo suporte de carro serve em qualquer veículo?", "Não. A fixação pode ser por painel, para-brisa, saída de ar ou outro ponto. Confira o formato e as instruções do fabricante."),
            ("O que observar em suporte para bicicleta ou moto?", "Verifique a faixa de tamanho do celular, a fixação compatível com o guidão e a segurança do conjunto para o tipo de percurso.")
        ],
        "empty": "Novos suportes serão exibidos quando os produtos correspondentes passarem pelos critérios comerciais da curadoria."
    },
    {
        "slug": "caixas-de-som-bluetooth",
        "title": "Caixa de som Bluetooth: como comparar modelos portáteis",
        "description": "Compare caixas de som Bluetooth por potência informada, autonomia, conexões, proteção e tamanho. Veja opções selecionadas.",
        "h1": "Caixas de som Bluetooth: o que comparar antes de escolher",
        "eyebrow": "GUIA DE COMPRA • ÁUDIO",
        "intro": "Uma caixa de som portátil pode ser usada em casa, viagens, encontros ou ambientes externos. O modelo adequado depende do volume necessário, da autonomia, do tamanho e das conexões. A seleção abaixo reúne ofertas identificadas no catálogo; confirme os dados técnicos na página da loja.",
        "category": "tech",
        "match": r"caixa.*som|speaker.*bluetooth",
        "criteria": [
            "Compare a potência em watts RMS quando informada e procure avaliações que descrevam o volume e a distorção em uso real.",
            "Confira a autonomia anunciada, o tempo de recarga e o tipo de conector de energia.",
            "Verifique Bluetooth, entradas USB, cartão de memória, rádio, microfone e pareamento estéreo apenas se forem recursos importantes para você.",
            "Para uso externo, confira a classificação de resistência à água e poeira; não confunda termos promocionais com certificação técnica."
        ],
        "faqs": [
            ("Quanto maior a potência, melhor o som?", "Potência sozinha não determina qualidade. Considere também projeto acústico, tamanho, distorção, bateria e avaliações de uso."),
            ("Posso usar qualquer caixa Bluetooth na piscina?", "Não. Confira a classificação de proteção contra água e as restrições do fabricante. Resistência a respingos não significa que o produto pode ser submerso."),
            ("O que significa TWS?", "Em alguns modelos, TWS permite parear duas caixas compatíveis para reprodução conjunta. Confirme se os modelos e versões suportam esse recurso.")
        ],
        "empty": "A seleção será preenchida quando caixas de som com dados comerciais suficientes estiverem disponíveis no catálogo."
    },
    {
        "slug": "iluminacao-led-e-solar",
        "title": "Luminárias LED e solares: compare opções para cada ambiente",
        "description": "Compare luminárias LED, solares e de emergência por instalação, autonomia, potência, voltagem e uso indicado.",
        "h1": "Iluminação LED e solar: como escolher a luminária adequada",
        "eyebrow": "GUIA DE COMPRA • ILUMINAÇÃO",
        "intro": "A iluminação correta depende do ambiente, da instalação e da finalidade: luz geral, apoio, jardim ou emergência. Reunimos produtos de iluminação encontrados no catálogo para facilitar a comparação. Confira fluxo luminoso, potência, temperatura de cor, proteção e requisitos de instalação na descrição do fabricante.",
        "category": "casa",
        "match": r"lumin[aá]ria solar|lumin[aá]ria.*mesa|plafon|luz de emerg[eê]ncia|refletor.*led|l[aâ]mpada.*led",
        "exclude": r"ventilador|unhas|natal|casamento|festa|cortina|bluetooth|caixa de som",
        "criteria": [
            "Defina se a luminária será usada em ambiente interno, externo, jardim, corredor ou como iluminação de emergência.",
            "Compare lúmens para avaliar a quantidade de luz; watts indicam consumo elétrico, não brilho por si só.",
            "Confira voltagem, tipo de soquete, forma de instalação e temperatura de cor.",
            "Em modelos solares, verifique autonomia anunciada, tempo de carga, posição do painel e classificação de proteção contra água e poeira."
        ],
        "faqs": [
            ("Lâmpada com mais watts ilumina mais?", "Não necessariamente. Para comparar brilho, observe os lúmens. A potência em watts informa principalmente o consumo elétrico."),
            ("Luminária solar funciona em local sombreado?", "A carga depende da exposição do painel à luz solar. Confira as orientações de posicionamento e a autonomia declarada pelo fabricante."),
            ("Qual temperatura de cor escolher?", "Luz quente costuma ser usada em ambientes de descanso; luz neutra ou fria pode atender melhor tarefas e áreas de serviço. A preferência e o ambiente devem orientar a escolha.")
        ],
        "empty": "A seleção de iluminação será atualizada quando houver produtos relevantes que cumpram os critérios de qualidade."
    },
    {
        "slug": "panelas-e-utensilios-de-cozinha",
        "title": "Panelas e utensílios de cozinha: compare materiais e conjuntos",
        "description": "Compare panelas e utensílios por material, revestimento, compatibilidade com fogão, tamanho e facilidade de limpeza.",
        "h1": "Panelas e utensílios: o que conferir antes de comprar",
        "eyebrow": "GUIA DE COMPRA • COZINHA",
        "intro": "Um conjunto de panelas precisa combinar com o tipo de fogão, a rotina e o espaço disponível. Já os utensílios devem ser adequados ao revestimento e à forma de preparo. A seleção reúne opções identificadas no catálogo; confirme composição, medidas e instruções de uso na página do fabricante ou da loja.",
        "category": "casa",
        "match": r"panela|frigideira|jogo.*panelas|utens[ií]lios.*cozinha|kit.*utens[ií]lios",
        "exclude": r"escova|dispenser|organizador|suporte|ovo|misturador|batedor|gancho|limpeza",
        "criteria": [
            "Confira quais peças acompanham o conjunto, o diâmetro, a capacidade e o peso de cada panela.",
            "Verifique a compatibilidade com fogão a gás, elétrico, vitrocerâmico ou indução; nem todo fundo funciona em indução.",
            "Leia as instruções de uso e limpeza do revestimento e evite utensílios que possam danificá-lo.",
            "Compare espessura, material dos cabos, tampas, garantia, preço por peça e custo de frete."
        ],
        "faqs": [
            ("Toda panela antiaderente serve para indução?", "Não. A compatibilidade com indução depende da construção do fundo. Procure a indicação explícita do fabricante."),
            ("Como cuidar de um revestimento antiaderente?", "Siga as instruções do fabricante, evite utensílios abrasivos e não aqueça a panela vazia se isso for desaconselhado."),
            ("Vale mais comprar um conjunto grande?", "Depende do espaço, da frequência de preparo e das peças que você realmente usa. Compare o conteúdo e o preço por peça, não apenas a quantidade.")
        ],
        "empty": "Novas panelas e utensílios serão exibidos quando as ofertas correspondentes atenderem aos critérios comerciais."
    }]


NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def esc(value: object) -> str:
    return html.escape(str(value or ""), quote=True)


def valid_https(value: object) -> bool:
    try:
        parsed = urlparse(str(value or "").strip())
        return parsed.scheme == "https" and bool(parsed.netloc)
    except Exception:
        return False


def product_detail_url(product: dict, root: Path = ROOT) -> str:
    """Return a first-party detail URL only when its generated page exists."""
    def slug_part(value: object) -> str:
        normalized = unicodedata.normalize("NFKD", str(value or ""))
        ascii_value = normalized.encode("ascii", "ignore").decode("ascii")
        slug = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_value.lower()).strip("-")
        return slug[:72].strip("-") or "produto"

    name = str(product.get("name") or "").strip()
    identifier = str(product.get("itemId") or product.get("id") or "").strip()
    slug = slug_part(name) + "-" + slug_part(identifier)[-18:]
    page = root / "produtos" / slug / "index.html"
    return f"/produtos/{slug}/" if page.is_file() else ""


def normal_name(value: object) -> str:
    text = re.sub(r"[^a-z0-9]+", " ", str(value or "").lower())
    return re.sub(r"\s+", " ", text).strip()


def meets_commercial_rules(item: dict) -> bool:
    """Only expose products with real sales proof, strong rating and affiliate commission."""
    try:
        sales = float(item.get("sales") or 0)
        rating = float(item.get("ratingStar") or 0)
        commission = float(item.get("commissionRate") or 0)
    except (TypeError, ValueError):
        return False
    name = str(item.get("name") or "").strip()
    price = str(item.get("price") or "").strip()
    image = str(item.get("image") or "").strip()
    affiliate = str(item.get("affiliateUrl") or "").strip()
    if not name or not price or "consulte na loja" in price.lower():
        return False
    return (
        sales >= 100
        and rating >= 4.5
        and commission > 0
        and valid_https(image)
        and valid_https(affiliate)
    )


def read_static_products(home: str) -> list[dict]:
    start = home.find("const products = [")
    if start < 0:
        return []
    start = home.find("[", start)
    end = home.find("\n];", start)
    if end < 0:
        return []
    array_text = home[start + 1:end]
    products = []
    for match in re.finditer(r"\{([^{}]*)\}", array_text, re.S):
        block = match.group(1)
        item = {}
        for key in ("name", "category", "categoryName", "description", "price",
                    "image", "affiliateUrl", "tag", "icon"):
            field = re.search(
                r"""["']?""" + re.escape(key) + r"""["']?\s*:\s*("(?:\\.|[^"\\])*")""",
                block,
            )
            if field:
                try:
                    item[key] = json.loads(field.group(1))
                except json.JSONDecodeError:
                    pass
        if item.get("name") and valid_https(item.get("image")) and valid_https(item.get("affiliateUrl")):
            item.setdefault("store", "Parceiro")
            products.append(item)
    return products


def prepare_products(feed_products: list[dict], static_products: list[dict]) -> list[dict]:
    output = []
    seen_links = set()
    seen_ids = set()
    seen_names: dict[tuple[str, int], list[str]] = {}
    # Prefer official current feed data to older inline listings.
    for source in (feed_products, static_products):
        for raw in source:
            item = dict(raw)
            if not meets_commercial_rules(item):
                continue
            name = str(item.get("name") or "").strip()
            image = str(item.get("image") or "").strip()
            link = str(item.get("affiliateUrl") or "").strip()
            if not name or not valid_https(image) or not valid_https(link):
                continue
            link_key = link.rstrip("/")
            item_id = str(item.get("itemId") or "")
            normalized = normal_name(name)
            if link_key in seen_links or (item_id and item_id in seen_ids):
                continue
            # Compare only near-identical title buckets to avoid quadratic work on large catalogs.
            # Products with the same item ID or affiliate URL are still deduplicated exactly above.
            name_bucket = (normalized[:10], len(normalized) // 20)
            candidates = []
            for length_bucket in (name_bucket[1] - 1, name_bucket[1], name_bucket[1] + 1):
                candidates.extend(seen_names.get((name_bucket[0], length_bucket), []))
            if any(SequenceMatcher(None, normalized, prior).ratio() >= 0.97 for prior in candidates):
                continue
            item["name"] = name
            item["image"] = image
            item["affiliateUrl"] = link
            current_category = str(item.get("category") or "util")
            item["category"] = classify_product_category(name, current_category)
            item["categoryName"] = CATEGORY_META.get(item["category"], {}).get("name", "Achados")
            item["description"] = str(item.get("description") or "Consulte as especificações e condições diretamente na loja.")
            item["price"] = str(item.get("price") or "Consulte na loja")
            item["tag"] = str(item.get("tag") or "ACHADO SELECIONADO")
            output.append(item)
            seen_links.add(link_key)
            if item_id:
                seen_ids.add(item_id)
            seen_names.setdefault(name_bucket, []).append(normalized)

    # Put the strongest commercial offers first on the homepage and category pages.
    max_sales = max((max(0.0, float(p.get("sales") or 0)) for p in output), default=0.0)
    max_commission = max((max(0.0, float(p.get("commissionRate") or 0)) for p in output), default=0.0)

    def commercial_score(item: dict) -> float:
        sales = max(0.0, float(item.get("sales") or 0))
        rating = min(5.0, max(0.0, float(item.get("ratingStar") or 0)))
        commission = max(0.0, float(item.get("commissionRate") or 0))
        sales_score = 100.0 * math.log1p(sales) / math.log1p(max_sales) if max_sales > 0 else 0.0
        rating_score = rating * 20.0
        commission_score = min(100.0, 100.0 * commission / max_commission) if max_commission > 0 else 0.0
        return round(0.55 * sales_score + 0.30 * rating_score + 0.15 * commission_score, 2)

    for item in output:
        item["growthScore"] = commercial_score(item)
    output.sort(
        key=lambda item: (
            float(item.get("growthScore") or 0),
            float(item.get("sales") or 0),
            float(item.get("ratingStar") or 0),
        ),
        reverse=True,
    )
    return output


def product_detail_url(p: dict, root: Path = ROOT) -> str:
    """Return a first-party detail URL only when its generated page exists."""
    name = unicodedata.normalize("NFKD", str(p.get("name") or "")).encode("ascii", "ignore").decode()
    name_slug = re.sub(r"[^a-zA-Z0-9]+", "-", name.lower()).strip("-")[:72].strip("-") or "produto"
    raw_id = str(p.get("itemId") or p.get("id") or "")
    id_slug = unicodedata.normalize("NFKD", raw_id).encode("ascii", "ignore").decode()
    id_slug = re.sub(r"[^a-zA-Z0-9]+", "-", id_slug.lower()).strip("-")[-18:]
    slug = f"{name_slug}-{id_slug}" if id_slug else name_slug
    page = root / "produtos" / slug / "index.html"
    return f"/produtos/{slug}/" if page.is_file() else ""


def card_html(p: dict, compact: bool = False, root: Path = ROOT) -> str:
    rating = float(p.get("ratingStar") or 0)
    sales = int(float(p.get("sales") or 0))
    parts = []
    parts.append(
        f'<span class="proof-rating">★ {rating:.1f}/5</span>'
        if rating > 0 else '<span class="proof-rating">★ Sem nota informada</span>'
    )
    parts.append(
        f'<span>{sales:,} vendas</span>'.replace(",", ".")
        if sales > 0 else '<span>Vendas não informadas</span>'
    )
    proof = '<div class="card-proof">' + "".join(parts) + "</div>"
    detail_url = product_detail_url(p, root=root)
    photo_url = detail_url or str(p["affiliateUrl"])
    photo_target = "" if detail_url else ' target="_blank" rel="nofollow sponsored noopener"'
    photo_label = "Ver análise e detalhes de" if detail_url else "Ver na loja"
    detail_link = (
        f'<a class="product-details-link" href="{esc(detail_url)}">Ver análise e detalhes do produto</a>'
        if detail_url else ""
    )
    return f"""
<article class="product-card" data-vc-product-id="{esc(p.get('itemId') or p.get('id'))}" data-vc-product-category="{esc(p.get('category'))}" data-vc-product-name="{esc(p['name'])}" data-vc-product-sales="{sales}" data-vc-product-rating="{rating:.1f}">
  <a class="product-photo" href="{esc(photo_url)}"{photo_target} aria-label="{photo_label} {esc(p['name'])}">
    <img src="{esc(p['image'])}" alt="{esc(p['name'])}" loading="lazy" decoding="async">
    <span class="product-tag">{esc(p.get('tag') or 'ACHADO SELECIONADO')}</span>
  </a>
  <div class="product-body">
    <p class="product-category">{esc(p.get('categoryName'))}</p>
    <h2>{esc(p['name'])}</h2>
    <p class="product-description">{esc(p.get('description'))}</p>
    {proof}
    <p class="product-price">{esc(p.get('price'))}</p>
    {detail_link}
    <a class="product-button" href="{esc(p['affiliateUrl'])}" target="_blank" rel="nofollow sponsored noopener">Conferir oferta na loja ↗</a>
  </div>
</article>"""


def commercial_guide_page(meta: dict, products: list[dict], updated: str) -> str:
    canonical = f"{BASE_URL}/guias/{meta['slug']}/"
    cards = "\n".join(card_html(p) for p in products)
    criteria = "\n".join(f"<li>{esc(item)}</li>" for item in meta["criteria"])
    faqs = "\n".join(
        f"<article class='faq-item'><h3>{esc(question)}</h3><p>{esc(answer)}</p></article>"
        for question, answer in meta["faqs"]
    )
    structured = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": meta["title"],
        "description": meta["description"],
        "url": canonical,
        "dateModified": updated,
        "isPartOf": {"@type": "WebSite", "name": "Vitrine Certeira", "url": BASE_URL + "/"},
        "breadcrumb": {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Início", "item": BASE_URL + "/"},
                {"@type": "ListItem", "position": 2, "name": "Guias de compra", "item": BASE_URL + "/#guias-comparativos"},
                {"@type": "ListItem", "position": 3, "name": meta["h1"], "item": canonical},
            ],
        },
    }
    structured_json = json.dumps(structured, ensure_ascii=False).replace("<", "\\u003c")
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="index,follow,max-image-preview:large">
<meta name="description" content="{esc(meta['description'])}">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="Vitrine Certeira">
<meta property="og:title" content="{esc(meta['title'])}">
<meta property="og:description" content="{esc(meta['description'])}">
<meta property="og:url" content="{esc(canonical)}">
<title>{esc(meta['title'])}</title>
<script type="application/ld+json">{structured_json}</script>
<style>
:root{{--bg:#0d0d0f;--panel:#19191d;--text:#f5f5f6;--muted:#b8b8c0;--accent:#ff921f;--border:#303037}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--text);font:16px/1.65 Inter,system-ui,-apple-system,"Segoe UI",Arial,sans-serif}}
a{{color:inherit;text-decoration:none}}.wrap{{width:min(1180px,100% - 36px);margin:auto}}
header{{border-bottom:1px solid var(--border);background:#101012}}.nav{{min-height:66px;display:flex;align-items:center;justify-content:space-between;gap:14px}}.brand{{font-weight:900;letter-spacing:.4px}}.brand b{{color:var(--accent)}}.navlinks{{display:flex;gap:18px;flex-wrap:wrap;color:#ddd;font-size:14px}}
.breadcrumbs{{padding:18px 0;color:var(--muted);font-size:13px}}.hero{{padding:26px 0 24px;max-width:900px}}.eyebrow{{color:var(--accent);font-size:12px;font-weight:800;letter-spacing:1.4px}}h1{{font-size:clamp(34px,5vw,54px);line-height:1.08;letter-spacing:-1.5px;margin:12px 0}}h2{{line-height:1.2}}.intro{{color:var(--muted);font-size:18px;max-width:850px}}
.panel{{background:var(--panel);border:1px solid var(--border);border-radius:16px;padding:22px;margin:18px 0 30px}}.panel h2{{margin:0 0 10px;font-size:22px}}.panel ul{{margin:0;padding-left:22px;color:#ddd}}.panel li{{margin:8px 0}}
.products{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px}}.product-card{{background:var(--panel);border:1px solid var(--border);border-radius:16px;overflow:hidden;display:flex;flex-direction:column;min-width:0}}.product-photo{{height:220px;background:#fff;position:relative;display:grid;place-items:center;padding:12px}}.product-photo img{{width:100%;height:100%;object-fit:contain}}.product-tag{{position:absolute;left:10px;top:10px;border-radius:30px;background:#21170e;color:#ffc17d;padding:5px 9px;font-size:10px;font-weight:800}}.product-body{{padding:15px;display:flex;flex-direction:column;flex:1}}.product-category{{color:var(--accent);font-size:11px;font-weight:800;text-transform:uppercase;margin:0 0 5px}}.product-body h2{{font-size:16px;line-height:1.35;margin:0 0 8px}}.product-description{{color:var(--muted);font-size:13px;margin:0 0 8px}}.card-proof{{display:flex;gap:7px;flex-wrap:wrap;margin:2px 0 8px}}.card-proof span{{font-size:11px;color:#ccc;background:#25252a;padding:4px 7px;border-radius:20px}}.proof-rating{{color:#ffd18b!important}}.product-price{{font-size:17px;font-weight:850;margin:auto 0 12px;padding-top:8px}}.product-button{{display:block;text-align:center;padding:11px;background:var(--accent);color:#171717;font-weight:850;border-radius:10px;font-size:13px}}.product-details-link{{display:block;text-align:center;color:#ffb45c;text-decoration:underline;font-size:12px;font-weight:750;margin:0 0 10px}}
.faq{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin:18px 0}}.faq-item{{background:var(--panel);border:1px solid var(--border);border-radius:14px;padding:18px}}.faq-item h3{{font-size:16px;margin:0 0 8px}}.faq-item p{{color:var(--muted);margin:0;font-size:14px}}.note{{color:var(--muted);font-size:13px}}.links{{display:flex;gap:14px;flex-wrap:wrap;margin:26px 0}}.links a{{color:#ffb45c;text-decoration:underline}}.disclosure{{color:#92929a;font-size:12px;border-top:1px solid var(--border);padding:22px 0;margin-top:30px}}
@media(max-width:820px){{.products{{grid-template-columns:repeat(2,minmax(0,1fr))}}.product-photo{{height:190px}}}}
@media(max-width:500px){{.wrap{{width:min(100% - 24px,1180px)}}.nav{{align-items:flex-start;flex-direction:column;padding:13px 0}}.navlinks{{gap:12px;font-size:13px}}.products{{gap:10px}}.product-photo{{height:145px;padding:7px}}.product-body{{padding:11px}}.product-body h2{{font-size:14px}}.product-description{{font-size:12px}}.product-price{{font-size:15px}}.product-button{{font-size:11px;padding:9px}}.faq{{grid-template-columns:1fr}}}}
</style>
{analytics_tracking_script("guide")}
</head>
<body>
<header><div class="wrap nav"><a class="brand" href="/">VITRINE <b>CERTEIRA</b></a><nav class="navlinks"><a href="/">Início</a><a href="/categorias.html">Categorias</a><a href="/#guias-comparativos">Guias de compra</a><a href="/#achados">Ofertas</a></nav></div></header>
<main class="wrap">
<nav class="breadcrumbs" aria-label="Navegação estrutural"><a href="/">Início</a> › <a href="/#guias-comparativos">Guias de compra</a> › {esc(meta['h1'])}</nav>
<section class="hero"><span class="eyebrow">{esc(meta['eyebrow'])}</span><h1>{esc(meta['h1'])}</h1><p class="intro">{esc(meta['intro'])}</p></section>
<section class="panel"><h2>O que comparar antes de comprar</h2><ul>{criteria}</ul></section>
<section><div style="display:flex;justify-content:space-between;align-items:end;gap:12px;flex-wrap:wrap;margin:28px 0 14px"><h2 style="margin:0">Produtos selecionados para comparar</h2><span class="note">{len(products)} opções com dados comerciais e link de afiliado</span></div>
{('<div class="products">' + cards + '</div>') if products else ('<p class="note">' + esc(meta['empty']) + '</p>')}
<p class="note">Os dados de vendas e avaliação são os informados nas ofertas e podem mudar. A Vitrine Certeira não afirma ter testado fisicamente os produtos. Preços, estoque, frete e condições devem ser confirmados na loja.</p>
</section>
<section style="margin-top:38px"><h2>Perguntas frequentes</h2><div class="faq">{faqs}</div></section>
<nav class="links" aria-label="Navegação relacionada"><a href="/">Voltar à vitrine</a><a href="/categorias.html">Explorar categorias</a><a href="/guia-compra.html">Como comprar com mais segurança</a></nav>
<p class="disclosure">Alguns links desta página são links de afiliado. Se você comprar por eles, a Vitrine Certeira poderá receber uma comissão, sem custo adicional para você. A venda, o pagamento, o estoque, a entrega e o atendimento são de responsabilidade da loja parceira.</p>
</main>
</body>
</html>"""


def category_page(key: str, meta: dict, products: list[dict], updated: str) -> str:
    canonical = f"{BASE_URL}/achados/{meta['slug']}/"
    product_cards = "\n".join(card_html(p, compact=True) for p in products)
    tips = "\n".join(f"<li>{esc(tip)}</li>" for tip in meta["tips"])
    guide_url = f"/{meta['guide']}"
    related = []
    for other_key, other_meta in CATEGORY_META.items():
        if other_key != key and other_key in products_by_category:
            related.append(f'<a href="/achados/{other_meta["slug"]}/">{esc(other_meta["name"])}</a>')
    related_html = " · ".join(related[:6])
    structured = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": meta["title"],
        "description": meta["description"],
        "url": canonical,
        "dateModified": updated,
        "isPartOf": {"@type": "WebSite", "name": "Vitrine Certeira", "url": BASE_URL + "/"},
        "breadcrumb": {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Início", "item": BASE_URL + "/"},
                {"@type": "ListItem", "position": 2, "name": "Categorias", "item": BASE_URL + "/categorias.html"},
                {"@type": "ListItem", "position": 3, "name": meta["name"], "item": canonical},
            ],
        },
    }
    structured_json = json.dumps(structured, ensure_ascii=False).replace("<", "\\u003c")
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="index,follow,max-image-preview:large">
<meta name="description" content="{esc(meta['description'])}">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Vitrine Certeira">
<meta property="og:title" content="{esc(meta['title'])}">
<meta property="og:description" content="{esc(meta['description'])}">
<meta property="og:url" content="{esc(canonical)}">
<title>{esc(meta['title'])}</title>
<script type="application/ld+json">{structured_json}</script>
<style>
:root{{--bg:#0d0d0f;--panel:#19191d;--text:#f5f5f6;--muted:#b8b8c0;--accent:#ff921f;--border:#303037}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--text);font:16px/1.6 Inter,system-ui,-apple-system,"Segoe UI",Arial,sans-serif}}
a{{color:inherit;text-decoration:none}}.wrap{{width:min(1180px,100% - 36px);margin:auto}}
header{{border-bottom:1px solid var(--border);background:#101012}}.nav{{min-height:66px;display:flex;align-items:center;justify-content:space-between;gap:14px}}.brand{{font-weight:900;letter-spacing:.4px}}.brand b{{color:var(--accent)}}.navlinks{{display:flex;gap:18px;flex-wrap:wrap;color:#ddd;font-size:14px}}.navlinks a:hover,.breadcrumbs a:hover{{color:var(--accent)}}
.breadcrumbs{{padding:18px 0;color:var(--muted);font-size:13px}}.hero{{padding:20px 0 30px;max-width:850px}}.eyebrow{{color:var(--accent);font-size:12px;font-weight:800;letter-spacing:1.4px}}h1{{font-size:clamp(34px,5vw,54px);line-height:1.08;letter-spacing:-1.5px;margin:12px 0}}.intro{{color:var(--muted);font-size:17px;max-width:780px}}
.tips{{background:var(--panel);border:1px solid var(--border);border-radius:16px;padding:22px;margin:12px 0 34px}}.tips h2{{margin:0 0 10px;font-size:20px}}.tips ul{{margin:0;padding-left:22px;color:#d5d5da}}.tips li{{margin:7px 0}}
.countline{{display:flex;justify-content:space-between;gap:12px;align-items:end;margin:24px 0 14px}}.countline h2{{margin:0;font-size:25px}}.countline p{{margin:0;color:var(--muted);font-size:13px}}
.products{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px}}.product-card{{background:var(--panel);border:1px solid var(--border);border-radius:16px;overflow:hidden;display:flex;flex-direction:column;min-width:0}}.product-photo{{height:220px;background:#fff;position:relative;display:grid;place-items:center;padding:12px}}.product-photo img{{width:100%;height:100%;object-fit:contain}}.product-tag{{position:absolute;left:10px;top:10px;border-radius:30px;background:#21170e;color:#ffc17d;padding:5px 9px;font-size:10px;font-weight:800}}.product-body{{padding:15px;display:flex;flex-direction:column;flex:1}}.product-category{{color:var(--accent);font-size:11px;font-weight:800;text-transform:uppercase;margin:0 0 5px}}.product-body h2{{font-size:16px;line-height:1.35;margin:0 0 8px}}.product-description{{color:var(--muted);font-size:13px;margin:0 0 8px}}.card-proof{{display:flex;gap:7px;flex-wrap:wrap;margin:2px 0 8px}}.card-proof span{{font-size:11px;color:#ccc;background:#25252a;padding:4px 7px;border-radius:20px}}.proof-rating{{color:#ffd18b!important}}.product-price{{font-size:17px;font-weight:850;margin:auto 0 12px;padding-top:8px}}.product-button{{display:block;text-align:center;padding:11px;background:var(--accent);color:#171717;font-weight:850;border-radius:10px;font-size:13px}}.product-details-link{{display:block;text-align:center;color:#ffb45c;text-decoration:underline;font-size:12px;font-weight:750;margin:0 0 10px}}
.related{{margin:36px 0;padding:20px;border-top:1px solid var(--border);color:var(--muted)}}.related a{{color:#ffb45c;text-decoration:underline;margin-right:9px}}.disclosure{{color:#92929a;font-size:12px;border-top:1px solid var(--border);padding:22px 0;margin-top:30px}}
@media(max-width:820px){{.products{{grid-template-columns:repeat(2,minmax(0,1fr))}}.product-photo{{height:190px}}}}
@media(max-width:500px){{.wrap{{width:min(100% - 24px,1180px)}}.nav{{align-items:flex-start;flex-direction:column;padding:13px 0}}.navlinks{{gap:12px;font-size:13px}}.products{{gap:10px}}.product-photo{{height:145px;padding:7px}}.product-body{{padding:11px}}.product-body h2{{font-size:14px}}.product-description{{font-size:12px}}.product-price{{font-size:15px}}.product-button{{font-size:11px;padding:9px}}.countline{{align-items:flex-start;flex-direction:column}}}}
</style>
{analytics_tracking_script("category")}
</head>
<body>
<header><div class="wrap nav"><a class="brand" href="/">VITRINE <b>CERTEIRA</b></a><nav class="navlinks"><a href="/">Início</a><a href="/categorias.html">Categorias</a><a href="/guia-compra.html">Guias de compra</a><a href="/#achados">Todas as ofertas</a></nav></div></header>
<main class="wrap">
<nav class="breadcrumbs" aria-label="Navegação estrutural"><a href="/">Início</a> › <a href="/categorias.html">Categorias</a> › {esc(meta['name'])}</nav>
<section class="hero"><span class="eyebrow">{meta['emoji']} SELEÇÃO DE PRODUTOS</span><h1>{esc(meta['name'])}: ofertas e produtos selecionados</h1><p class="intro">{esc(meta['intro'])}</p></section>
<section class="tips"><h2>Como escolher melhor nesta categoria</h2><ul>{tips}</ul><p>Consulte sempre a descrição completa, o vendedor, o preço final, o frete e as condições atualizadas na loja parceira.</p><a href="{guide_url}" style="color:#ffb45c;text-decoration:underline">Leia também nosso guia de compra desta categoria →</a></section>
<section><div class="countline"><h2>Produtos disponíveis</h2><p>{len(products)} itens com imagem e link de oferta</p></div><div class="products">{product_cards}</div></section>
<nav class="related" aria-label="Mais categorias"><strong>Explore outras categorias:</strong> {related_html}</nav>
<p class="disclosure">Alguns links desta página são links de afiliado. A Vitrine Certeira pode receber uma comissão se você comprar por eles, sem custo adicional para você. Os produtos são vendidos e entregues pelas lojas parceiras; preços, estoque, frete e condições podem mudar.</p>
</main>
</body>
</html>
"""


def main() -> None:
    feed = json.loads(FEED_FILE.read_text(encoding="utf-8"))
    feed_products = feed.get("products") or []
    reclassified = 0
    for product in feed_products:
        current = str(product.get("category") or "util")
        corrected = classify_product_category(product.get("name") or "", current)
        if corrected != current:
            product["category"] = corrected
            product["categoryName"] = CATEGORY_META[corrected]["name"]
            reclassified += 1
    if reclassified:
        FEED_FILE.write_text(json.dumps(feed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Taxonomia corrigida automaticamente: {reclassified} produtos (sem alterar ofertas ou links).")
    home = HOME_FILE.read_text(encoding="utf-8")
    # Keep the methodology and privacy policy linked in the homepage after every catalog rebuild.
    about_copy = '<p>A Vitrine Certeira garimpa produtos interessantes em diferentes categorias. A ideia é destacar achados que merecem sua atenção — com praticidade, transparência e sem enrolação.</p>'
    about_link = '<p>Veja <a href="/metodologia-de-curadoria.html">como selecionamos os produtos</a>, quais dados usamos e quais são os limites desses indicadores.</p>'
    if about_copy in home and about_link not in home:
        home = home.replace(about_copy, about_copy + about_link, 1)
    creator_credit = '<div class="wrap creator-credit">Powered by <strong>J.PASTORE</strong> <span aria-hidden="true">✦</span></div>'
    legal_links = '<div class="wrap" style="display:flex;gap:14px;flex-wrap:wrap;padding-top:10px;font-size:13px"><a href="/metodologia-de-curadoria.html">Como selecionamos</a><a href="/politica-de-privacidade.html">Política de privacidade</a></div>'
    if creator_credit in home and legal_links not in home:
        home = home.replace(creator_credit, creator_credit + legal_links, 1)
    static_products = read_static_products(home)
    all_products = prepare_products(feed_products, static_products)

    global products_by_category
    products_by_category = defaultdict(list)
    for product in all_products:
        key = str(product.get("category") or "util")
        if key in CATEGORY_META:
            products_by_category[key].append(product)

    # Generate indexable category landing pages with real products in the initial HTML.
    update_candidates = [str(p.get("addedAt") or "") for p in feed_products if p.get("addedAt")]
    validated_date = str(feed.get("lastValidatedAt") or "")[:10]
    if re.fullmatch(r"\\d{4}-\\d{2}-\\d{2}", validated_date):
        update_candidates.append(validated_date)
    updated = max(update_candidates, default=str(date.today().isoformat()))
    generated_paths = []
    for key, products in products_by_category.items():
        if not products:
            continue
        meta = CATEGORY_META[key]
        page_dir = ROOT / "achados" / meta["slug"]
        page_dir.mkdir(parents=True, exist_ok=True)
        page_path = page_dir / "index.html"
        category_updated = max(
            [str(p.get("addedAt") or "") for p in products if p.get("addedAt")],
            default=updated,
        )
        content = category_page(key, meta, products, category_updated)
        page_path.write_text(content, encoding="utf-8")
        generated_paths.append((key, page_path, meta, products))

    # Generate commercial-intent buying guides from eligible products in the current catalog.
    generated_guide_paths = []
    guide_cards = []
    for guide in COMMERCIAL_GUIDES:
        category_products = products_by_category.get(guide["category"], [])
        matcher = re.compile(guide["match"], re.I)
        exclude = re.compile(guide.get("exclude", r"(?!)"), re.I)
        selected = [
            p for p in category_products
            if matcher.search(str(p.get("name") or "")) and not exclude.search(str(p.get("name") or ""))
        ]
        selected.sort(
            key=lambda p: (
                float(p.get("growthScore") or 0),
                float(p.get("sales") or 0),
                float(p.get("ratingStar") or 0),
            ),
            reverse=True,
        )
        selected = selected[:12]
        guide_dir = ROOT / "guias" / guide["slug"]
        guide_dir.mkdir(parents=True, exist_ok=True)
        guide_path = guide_dir / "index.html"
        guide_path.write_text(commercial_guide_page(guide, selected, updated), encoding="utf-8")
        generated_guide_paths.append((guide, guide_path, selected))
        guide_cards.append(
            f'<article class="product-card" style="padding:20px"><span class="stepnum">{esc(guide["eyebrow"])}</span>'
            f'<h3>{esc(guide["h1"])}</h3><p>{esc(guide["description"])}</p>'
            f'<a class="btn primary" href="/guias/{guide["slug"]}/">Comparar opções ↗</a></article>'
        )

    # Refresh the homepage's internal links to all generated buying guides.
    guide_section = (
        '<section class="wrap section" id="guias-comparativos">'
        '<div class="sectionhead"><div><h2>Guias de comparação e compra</h2>'
        '<p>Critérios práticos e produtos selecionados para ajudar na decisão de compra.</p></div></div>'
        '<div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:16px">'
        + "".join(guide_cards) + '</div></section>'
    )
    guide_start = home.find('<!-- VC:COMMERCIAL_GUIDES_START -->')
    guide_end = home.find('<!-- VC:COMMERCIAL_GUIDES_END -->')
    if guide_start >= 0 and guide_end > guide_start:
        guide_end += len('<!-- VC:COMMERCIAL_GUIDES_END -->')
        home = home[:guide_start] + '<!-- VC:COMMERCIAL_GUIDES_START -->\n' + guide_section + '\n<!-- VC:COMMERCIAL_GUIDES_END -->' + home[guide_end:]
    else:
        about_marker = '<section class="wrap section" id="sobre">'
        if about_marker not in home:
            raise RuntimeError("Não encontrei a seção 'sobre' para inserir os links dos guias comerciais.")
        home = home.replace(about_marker, '<!-- VC:COMMERCIAL_GUIDES_START -->\n' + guide_section + '\n<!-- VC:COMMERCIAL_GUIDES_END -->\n' + about_marker, 1)

    # Server-render product cards in the homepage HTML, before any JavaScript runs.
    cards = "\n".join(card_html(p) for p in all_products)
    grid_open = re.search(r'<div\b[^>]*\bid="productGrid"[^>]*>', home)
    if not grid_open:
        raise RuntimeError("Não foi possível localizar o productGrid da página inicial.")
    div_tags = re.compile(r'</?div\b[^>]*>', re.I)
    depth = 1
    grid_close = None
    for tag in div_tags.finditer(home, grid_open.end()):
        if tag.group(0).lower().startswith("</div"):
            depth -= 1
        else:
            depth += 1
        if depth == 0:
            grid_close = tag.start()
            break
    if grid_close is None:
        raise RuntimeError("O bloco productGrid não possui fechamento HTML correspondente.")

    # Remove orphaned cards left behind by the earlier non-balanced HTML replacement.
    grid_close_end = grid_close + len("</div>")
    editorial_start = home.find('<section class="wrap editorial"', grid_close_end)
    if editorial_start >= 0:
        stale_tail = home[grid_close_end:editorial_start]
        if 'class="product-card"' in stale_tail or "VC:PRERENDERED_PRODUCTS_END" in stale_tail:
            home = home[:grid_close_end] + "\n</section>\n" + home[editorial_start:]

    grid_content = "\n<!-- VC:PRERENDERED_PRODUCTS_START -->\n" + cards + "\n<!-- VC:PRERENDERED_PRODUCTS_END -->\n"
    home = home[:grid_open.end()] + grid_content + home[grid_close:]

    # Embed the same feed in the initial document so the existing filters/search work immediately.
    eligible_feed_products = prepare_products(feed_products, [])
    safe_feed_json = json.dumps({"products": eligible_feed_products}, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    feed_script = '<script id="vc-prerendered-feed" type="application/json">' + safe_feed_json + "</script>\n"
    home = re.sub(r'<script id="vc-prerendered-feed" type="application/json">[\s\S]*?</script>\s*', "", home)
    if "</head>" not in home:
        raise RuntimeError("Não encontrei o fechamento do head em index.html.")
    home = home.replace("</head>", feed_script + "</head>", 1)

    bootstrap = r"""
// VC:PRELOADED_FEED_START
(function(){
  const node=document.getElementById('vc-prerendered-feed');
  if(!node)return;
  try{
    const qualifies=p=>Number(p.sales||0)>=100&&Number(p.ratingStar||0)>=4.5&&Number(p.commissionRate||0)>0&&String(p.price||'').trim()!==''&&!/consulte na loja/i.test(String(p.price||''))&&String(p.affiliateUrl||'').startsWith('https://')&&String(p.image||'').startsWith('https://')&&Boolean(String(p.name||'').trim());
    // Remove legacy static items that do not meet the same commercial rules as new products.
    for(let i=products.length-1;i>=0;i--){if(!qualifies(products[i]))products.splice(i,1);}
    const feed=JSON.parse(node.textContent||'{}');
    const existing=new Set(products.map(p=>p.affiliateUrl).filter(Boolean));
    (Array.isArray(feed.products)?feed.products:[]).forEach(p=>{
      const affiliateUrl=String(p.affiliateUrl||'');
      const image=String(p.image||'');
      if(!qualifies(p)||!affiliateUrl.startsWith('https://')||!image.startsWith('https://')||!p.name||existing.has(affiliateUrl))return;
      products.push({
        name:String(p.name),category:String(p.category||'util'),
        categoryName:String(p.categoryName||'Achados'),
        description:String(p.description||''),price:String(p.price||'Consulte na loja'),
        image,affiliateUrl,tag:String(p.tag||'SHOPEE • OFERTA AFILIADA'),
        icon:String(p.icon||'🛍️'),commissionRate:Number(p.commissionRate)||0,
        ratingStar:Number(p.ratingStar)||0,sales:Number(p.sales)||0,store:'Shopee'
      });
      existing.add(affiliateUrl);
    });
  }catch(error){console.warn('Feed pré-renderizado indisponível:',error);}
})();
// VC:PRELOADED_FEED_END
"""
    marker_start = "// VC:PRELOADED_FEED_START"
    marker_end = "// VC:PRELOADED_FEED_END"
    if marker_start in home and marker_end in home:
        start = home.index(marker_start)
        end = home.index(marker_end, start) + len(marker_end)
        home = home[:start] + bootstrap.strip() + home[end:]
    else:
        array_start = home.find("const products = [")
        array_end = home.find("\n];", array_start)
        if array_start < 0 or array_end < 0:
            raise RuntimeError("Não encontrei o fechamento do array products em index.html.")
        insert_at = array_end + len("\n];")
        home = home[:insert_at] + "\n" + bootstrap + home[insert_at:]

    # Turn the category tiles into ordinary crawlable HTML links.
    def link_category(match: re.Match) -> str:
        key = match.group(1)
        body = match.group(2)
        meta = CATEGORY_META.get(key)
        if not meta:
            return match.group(0)
        if key in products_by_category and products_by_category[key]:
            href = f"./achados/{meta['slug']}/"
        else:
            href = f"./{meta['guide']}"
        return f'<a class="catbox" data-target="{esc(key)}" href="{esc(href)}">{body}</a>'

    home, _ = re.subn(
        r'<div class="catbox" data-target="([a-z]+)">([\s\S]*?)</div>',
        link_category,
        home,
    )
    old_handler = """document.querySelectorAll('.catbox').forEach(box=>box.addEventListener('click',()=>{const cat=box.dataset.target;const filter=document.querySelector('.filter[data-cat="'+cat+'"]');if(filter){filter.click();document.getElementById('achados').scrollIntoView({behavior:'smooth'})}}));"""
    new_handler = """document.querySelectorAll('.catbox[data-target]').forEach(box=>box.addEventListener('click',()=>{if(box.tagName==='A')return;const cat=box.dataset.target;const filter=document.querySelector('.filter[data-cat="'+cat+'"]');if(filter){filter.click();document.getElementById('achados').scrollIntoView({behavior:'smooth'})}}));"""
    home = home.replace(old_handler, new_handler)

    # Measure affiliate clicks in GA4 from both server-rendered and hydrated product cards.
    tracking_start = "// VC:AFFILIATE_TRACKING_START"
    tracking_end = "// VC:AFFILIATE_TRACKING_END"
    if tracking_start in home and tracking_end in home:
        start = home.index(tracking_start)
        end = home.index(tracking_end, start) + len(tracking_end)
        home = home[:start] + home[end:]
    # Remove the legacy homepage listener so only the richer tracked listener is active.
    legacy_start = home.find("// GA4: rastreamento unificado de cliques afiliados.")
    legacy_end = home.find("// Clique em categoria", legacy_start)
    if legacy_start >= 0 and legacy_end > legacy_start:
        home = home[:legacy_start] + home[legacy_end:]
    tracking = r"""// VC:AFFILIATE_TRACKING_START
if(!window.__vcAffiliateTrackingBound){
  window.__vcAffiliateTrackingBound=true;
  document.addEventListener('click',function(event){
    const link=event.target.closest('a[href][rel~="sponsored"]');
    if(!link || link.dataset.vcTracked==='1' || typeof gtag!=='function')return;
    link.dataset.vcTracked='1';
    const card=link.closest('.product-card,.card,.ai-result');
    const title=card?.dataset?.vcProductName || card?.querySelector('h2,h3,strong')?.textContent?.trim() || link.getAttribute('aria-label') || link.textContent.trim() || 'Produto';
    const category=card?.dataset?.vcProductCategory || card?.querySelector('.product-category,.catlabel')?.textContent?.trim() || 'Não informada';
    const host=new URL(link.href,location.href).hostname.toLowerCase();
    const marketplace=/shopee/.test(host)?'Shopee':/(mercadolivre|mercadolibre|meli\.la)/.test(host)?'Mercado Livre':/amazon/.test(host)?'Amazon':'Outro';
    const fallbackId=title.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'');
    const productId=card?.dataset?.vcProductId || fallbackId;
    const sales=Number(card?.dataset?.vcProductSales);
    const rating=Number(card?.dataset?.vcProductRating);
    const placement=card?.classList.contains('ai-result')?'certinho_recommendation':link.classList.contains('product-photo')||link.classList.contains('product-image')?'product_image':link.classList.contains('product-button')||link.classList.contains('offer')?'product_button':'other';
    const position=card?.parentElement?Array.from(card.parentElement.children).filter(el=>el.matches('.product-card,.card,.ai-result')).indexOf(card)+1:0;
    gtag('event','affiliate_click',{
      affiliate_network:marketplace,marketplace:marketplace,
      product_id:productId,product_name:title,product_category:category,
      product_sales:Number.isFinite(sales)&&sales>0?sales:undefined,
      product_rating:Number.isFinite(rating)&&rating>0?rating:undefined,
      link_placement:placement,product_position:position>0?position:undefined,
      link_url:link.href,link_domain:host,link_text:link.textContent.trim(),
      page_path:location.pathname,page_title:document.title,
      event_source:card?.classList.contains('ai-result')?'certinho':'vitrine',
      outbound:true,transport_type:'beacon'
    });
  });
}
// VC:AFFILIATE_TRACKING_END"""
    close_script = home.rfind("\n});\n</script>")
    if close_script < home.find("const products = ["):
        raise RuntimeError("Não encontrei o fechamento do script principal para instalar o rastreamento GA4.")
    home = home[:close_script] + "\n" + tracking + home[close_script:]

    HOME_FILE.write_text(home, encoding="utf-8")

    # Update an accurate sitemap: only generated category URLs are added; existing pages are preserved.
    tree = ET.parse(SITEMAP_FILE)
    root = tree.getroot()
    existing = {
        loc.text: url for url in root.findall("sm:url", NS)
        if (loc := url.find("sm:loc", NS)) is not None and loc.text
    }
    today = updated
    home_url = BASE_URL + "/"
    if home_url in existing:
        lastmod = existing[home_url].find("sm:lastmod", NS)
        if lastmod is None:
            lastmod = ET.SubElement(existing[home_url], f"{{{NS['sm']}}}lastmod")
        lastmod.text = today
    else:
        url = ET.SubElement(root, f"{{{NS['sm']}}}url")
        ET.SubElement(url, f"{{{NS['sm']}}}loc").text = home_url
        ET.SubElement(url, f"{{{NS['sm']}}}lastmod").text = today
        ET.SubElement(url, f"{{{NS['sm']}}}priority").text = "1.0"

    for key, page_path, meta, products in generated_paths:
        page_url = f"{BASE_URL}/achados/{meta['slug']}/"
        if page_url in existing:
            url = existing[page_url]
        else:
            url = ET.SubElement(root, f"{{{NS['sm']}}}url")
            ET.SubElement(url, f"{{{NS['sm']}}}loc").text = page_url
            ET.SubElement(url, f"{{{NS['sm']}}}priority").text = "0.8"
        lastmod = url.find("sm:lastmod", NS)
        if lastmod is None:
            lastmod = ET.SubElement(url, f"{{{NS['sm']}}}lastmod")
        lastmod.text = max((str(p.get("addedAt") or today) for p in products), default=today)

    for guide, guide_path, guide_products in generated_guide_paths:
        guide_url = f"{BASE_URL}/guias/{guide['slug']}/"
        if guide_url in existing:
            url = existing[guide_url]
        else:
            url = ET.SubElement(root, f"{{{NS['sm']}}}url")
            ET.SubElement(url, f"{{{NS['sm']}}}loc").text = guide_url
            ET.SubElement(url, f"{{{NS['sm']}}}priority").text = "0.85"
            existing[guide_url] = url
        lastmod = url.find("sm:lastmod", NS)
        if lastmod is None:
            lastmod = ET.SubElement(url, f"{{{NS['sm']}}}lastmod")
        lastmod.text = today
        changefreq = url.find("sm:changefreq", NS)
        if changefreq is None:
            changefreq = ET.SubElement(url, f"{{{NS['sm']}}}changefreq")
        changefreq.text = "weekly"

    # Keep the trust and transparency pages indexable and discoverable.
    for static_path, priority in (
        ("metodologia-de-curadoria.html", "0.75"),
        ("politica-de-privacidade.html", "0.40"),
    ):
        static_url = f"{BASE_URL}/{static_path}"
        if static_url in existing:
            url = existing[static_url]
        else:
            url = ET.SubElement(root, f"{{{NS['sm']}}}url")
            ET.SubElement(url, f"{{{NS['sm']}}}loc").text = static_url
            ET.SubElement(url, f"{{{NS['sm']}}}priority").text = priority
            existing[static_url] = url
        lastmod = url.find("sm:lastmod", NS)
        if lastmod is None:
            lastmod = ET.SubElement(url, f"{{{NS['sm']}}}lastmod")
        lastmod.text = today

    ET.indent(tree, space="  ")
    ET.register_namespace("", NS["sm"])
    tree.write(SITEMAP_FILE, encoding="utf-8", xml_declaration=True)

    summary = {CATEGORY_META[key]["name"]: len(products) for key, products in products_by_category.items() if products}
    excluded_feed = len(feed_products) - len(eligible_feed_products)
    print(f"HTML inicial: {len(all_products)} produtos elegíveis (vendas >=100, nota >=4,5 e comissão positiva).")
    print(f"Feed: {len(feed_products)} registros; {excluded_feed} excluídos dos cards pelos critérios comerciais.")
    print(f"Páginas de categoria geradas: {len(generated_paths)}")
    print(f"Guias comerciais gerados: {len(generated_guide_paths)}; produtos selecionados: {sum(len(items) for _, _, items in generated_guide_paths)}")
    print("Distribuição: " + ", ".join(f"{name}={count}" for name, count in summary.items()))
    print(f"Sitemap atualizado: {len(root.findall('sm:url', NS))} URLs.")


products_by_category: dict[str, list[dict]] = defaultdict(list)

if __name__ == "__main__":
    main()
