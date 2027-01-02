"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const source = fs.readFileSync(
  path.join(__dirname, "..", "certinho-motion.js"),
  "utf8"
);
const start = source.indexOf("  function normalize(value) {");
const end = source.indexOf("  function showProductCards(items) {", start);
assert.notEqual(start, -1, "normalize() deve existir no Certinho.");
assert.notEqual(end, -1, "showProductCards() deve existir após o mecanismo de busca.");

const products = [
  {
    name: "Smartphone Celular XYZ 128GB",
    category: "tech",
    categoryName: "Tecnologia",
    description: "Celular desbloqueado",
    price: "R$ 799,90",
    image: "https://images.example.com/phone-799.jpg",
    affiliateUrl: "https://s.shopee.com.br/phone-799",
    sales: 1200,
    ratingStar: 4.8
  },
  {
    name: "Smartphone Celular XYZ 256GB",
    category: "tech",
    categoryName: "Tecnologia",
    description: "Celular desbloqueado",
    price: "R$ 1.199,90",
    image: "https://images.example.com/phone-1199.jpg",
    affiliateUrl: "https://s.shopee.com.br/phone-1199",
    sales: 1500,
    ratingStar: 4.9
  },
  {
    name: "Fone Bluetooth Sem Fio",
    category: "tech",
    categoryName: "Tecnologia",
    description: "Fone de ouvido sem fio",
    price: "R$ 89,90",
    image: "https://images.example.com/headphone.jpg",
    affiliateUrl: "https://s.shopee.com.br/headphone",
    sales: 2500,
    ratingStar: 4.8
  },
  {
    name: "Kit Halteres para Musculação 20kg",
    category: "fitness",
    categoryName: "Academia & Fitness",
    description: "Treino em casa",
    price: "R$ 149,90",
    image: "https://images.example.com/weights.jpg",
    affiliateUrl: "https://s.shopee.com.br/weights",
    sales: 900,
    ratingStar: 4.7
  },
  {
    name: "Faixas Elásticas para Treino e Academia",
    category: "fitness",
    categoryName: "Academia & Fitness",
    description: "Acessórios para treino funcional",
    price: "R$ 39,90",
    image: "https://images.example.com/bands.jpg",
    affiliateUrl: "https://s.shopee.com.br/bands",
    sales: 1800,
    ratingStar: 4.9
  }
];

const searchLogic = source.slice(start, end);
const sandbox = {};
vm.runInNewContext(
  `const products = ${JSON.stringify(products)};\n${searchLogic}\nglobalThis.__api = { detectCategory, selectProducts };`,
  sandbox
);

const { detectCategory, selectProducts } = sandbox.__api;

// A specific product must win over its incidental usage context.
assert.equal(detectCategory("fone bluetooth para academia"), "tech");
assert.equal(detectCategory("suporte para celular no carro"), "auto");

// Generic terms must not become mandatory product-name keywords.
assert.equal(selectProducts("equipamento de musculação").length, 2);
assert.equal(selectProducts("acessório para academia").length, 2);
assert.equal(selectProducts("ofertas de academia").length, 2);
assert.equal(selectProducts("fone bluetooh para academai").length, 1);
assert.equal(selectProducts("halteres para treino").length, 1);
assert.equal(selectProducts("mais vendidos de tecnologia").length, 3);

// A Brazilian thousands separator must be parsed as one thousand reais.
const budgetResults = selectProducts("quero celular até R$ 1.000,00");
assert.equal(budgetResults.length, 1);
assert.equal(budgetResults[0].price, "R$ 799,90");

process.stdout.write("Certinho search tests passed.\n");
