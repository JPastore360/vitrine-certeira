import logging
import os
import re
import sqlite3
import xml.etree.ElementTree as ET
from html import escape
from urllib.parse import urlparse

import requests
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
CHANNEL_ID = os.getenv("CHANNEL_ID", "").strip()
ADMIN_USER_ID = os.getenv("ADMIN_USER_ID", "").strip()
RSS_URL = os.getenv("RSS_URL", "https://vitrinecerteira.com.br/pinterest-rss.xml").strip()
DATABASE_PATH = os.getenv("DATABASE_PATH", "radar.db")

CATEGORIES = {
    "tecnologia": ("📱 Tecnologia", ("fone", "celular", "smartphone", "notebook", "tablet", "computador", "gamer", "bluetooth", "ssd", "monitor")),
    "casa": ("🏠 Casa", ("cozinha", "casa", "organizador", "limpeza", "ventilador", "decoração", "decoracao", "utilidade", "luminária", "luminaria")),
    "beleza": ("✨ Beleza", ("beleza", "perfume", "maquiagem", "skincare", "cabelo", "creme", "unha")),
    "moda": ("👕 Moda", ("roupa", "camisa", "calça", "calca", "vestido", "tênis", "tenis", "bolsa", "sapato")),
    "esporte": ("🏃 Esporte", ("academia", "fitness", "treino", "esporte", "halter", "musculação", "musculacao", "bicicleta")),
    "outros": ("🔥 Outros achados", ()),
}

logging.basicConfig(format="%(asctime)s | %(levelname)s | %(message)s", level=logging.INFO)
log = logging.getLogger("radar-certeiro")


def db():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS preferences (user_id INTEGER PRIMARY KEY, categories TEXT NOT NULL DEFAULT '')")
    conn.execute("CREATE TABLE IF NOT EXISTS published (guid TEXT PRIMARY KEY, published_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    return conn


def classify(title):
    value = title.casefold()
    for key, (_, terms) in CATEGORIES.items():
        if key != "outros" and any(term in value for term in terms):
            return key
    return "outros"


def is_allowed_landing_url(value):
    try:
        parsed = urlparse(value)
        return (
            parsed.scheme == "https"
            and parsed.hostname is not None
            and parsed.hostname.lower() in {"vitrinecerteira.com.br", "www.vitrinecerteira.com.br"}
            and parsed.username is None
            and parsed.password is None
            and parsed.port in (None, 443)
        )
    except ValueError:
        return False


def read_offers():
    response = requests.get(RSS_URL, timeout=20, headers={"User-Agent": "RadarCerteiro/1.0"})
    response.raise_for_status()
    root = ET.fromstring(response.content)
    offers = []
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "Oferta da Vitrine Certeira").strip()
        link = (item.findtext("link") or "").strip()
        guid = (item.findtext("guid") or link or title).strip()
        description = (item.findtext("description") or "").strip()
        if not link:
            continue
        if not is_allowed_landing_url(link):
            log.warning("Oferta ignorada por URL fora do domínio permitido: %s", link)
            continue
        offers.append({"guid": guid, "title": title, "link": link, "description": re.sub(r"<[^>]+>", " ", description).strip(), "category": classify(title)})
    return offers


def category_keyboard(selected=None):
    selected = set(selected or [])
    rows = []
    for key, (label, _) in CATEGORIES.items():
        prefix = "✅ " if key in selected else ""
        rows.append([InlineKeyboardButton(prefix + label, callback_data=f"cat:{key}")])
    rows.append([InlineKeyboardButton("💾 Salvar preferências", callback_data="save")])
    return InlineKeyboardMarkup(rows)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    conn = db()
    row = conn.execute("SELECT categories FROM preferences WHERE user_id=?", (user.id,)).fetchone()
    conn.close()
    selected = set(row[0].split(",")) if row and row[0] else set()
    context.user_data["selected_categories"] = selected
    await update.message.reply_text("👋 Olá! Você chegou ao *Radar Certeiro* da Vitrine Certeira.\n\nEscolha os tipos de ofertas que deseja receber. Você pode marcar mais de uma categoria.", parse_mode=ParseMode.MARKDOWN, reply_markup=category_keyboard(selected))


async def categories(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    conn = db()
    row = conn.execute("SELECT categories FROM preferences WHERE user_id=?", (user.id,)).fetchone()
    conn.close()
    selected = set(row[0].split(",")) if row and row[0] else set()
    context.user_data["selected_categories"] = selected
    await update.message.reply_text("Escolha suas categorias e toque em *Salvar preferências*.", parse_mode=ParseMode.MARKDOWN, reply_markup=category_keyboard(selected))


async def category_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    selected = context.user_data.setdefault("selected_categories", set())
    if not query.data:
        return
    if query.data.startswith("cat:"):
        key = query.data.split(":", 1)[1]
        if key not in CATEGORIES:
            await query.answer("Categoria inválida.", show_alert=True)
            return
        if key in selected:
            selected.remove(key)
        else:
            selected.add(key)
        await query.edit_message_reply_markup(reply_markup=category_keyboard(selected))
        return
    if query.data == "save":
        if not selected:
            await query.answer("Escolha pelo menos uma categoria.", show_alert=True)
            return
        conn = db()
        conn.execute("INSERT INTO preferences(user_id,categories) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET categories=excluded.categories", (query.from_user.id, ",".join(sorted(selected))))
        conn.commit()
        conn.close()
        labels = ", ".join(CATEGORIES[key][0] for key in sorted(selected))
        await query.edit_message_text(f"✅ Preferências salvas!\n\nVocê receberá ofertas destas categorias: {labels}\n\nUse /ofertas quando quiser consultar os achados disponíveis.")


def offer_message(offer):
    title = escape(offer["title"])
    link = escape(offer["link"], quote=True)
    category = CATEGORIES[offer["category"]][0]
    return f'🔥 <b>{title}</b>\n{category}\n\n<a href="{link}">🛍️ Ver oferta na Vitrine Certeira</a>\n\n<i>Confira preço e disponibilidade na página do produto.</i>'


async def offers(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    conn = db()
    row = conn.execute("SELECT categories FROM preferences WHERE user_id=?", (user_id,)).fetchone()
    conn.close()
    if not row or not row[0]:
        await update.message.reply_text("Antes, escolha suas categorias usando /categorias.")
        return
    selected = set(row[0].split(","))
    try:
        items = [item for item in read_offers() if item["category"] in selected][:8]
    except Exception:
        log.exception("Falha ao consultar RSS")
        await update.message.reply_text("Não consegui consultar as ofertas agora. Tente novamente em alguns minutos.")
        return
    if not items:
        await update.message.reply_text("Ainda não encontrei ofertas nessas categorias. Tente novamente mais tarde.")
        return
    await update.message.reply_text(f"Encontrei {len(items)} oferta(s) para suas preferências:")
    for item in items:
        await update.message.reply_text(offer_message(item), parse_mode=ParseMode.HTML, disable_web_page_preview=False)


async def publish(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not ADMIN_USER_ID or str(update.effective_user.id) != ADMIN_USER_ID:
        await update.message.reply_text("Este comando é restrito à administração.")
        return
    if not CHANNEL_ID:
        await update.message.reply_text("Configure CHANNEL_ID antes de publicar.")
        return
    try:
        items = read_offers()
        conn = db()
        sent = 0
        for item in items:
            exists = conn.execute("SELECT 1 FROM published WHERE guid=?", (item["guid"],)).fetchone()
            if exists:
                continue
            await context.bot.send_message(chat_id=CHANNEL_ID, text=offer_message(item), parse_mode=ParseMode.HTML, disable_web_page_preview=False)
            conn.execute("INSERT OR IGNORE INTO published(guid) VALUES(?)", (item["guid"],))
            conn.commit()
            sent += 1
            if sent >= 5:
                break
        conn.close()
        await update.message.reply_text(f"Concluído: {sent} oferta(s) publicada(s) no canal.")
    except Exception:
        log.exception("Falha ao publicar no canal")
        await update.message.reply_text("Não consegui publicar. Confira se o bot é administrador do canal e se CHANNEL_ID está correto.")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("📡 *Radar Certeiro*\n\n/start — começar e escolher categorias\n/categorias — alterar preferências\n/ofertas — consultar ofertas para você\n/ajuda — mostrar esta ajuda", parse_mode=ParseMode.MARKDOWN)


def main():
    if not BOT_TOKEN:
        raise SystemExit("Configure BOT_TOKEN no ambiente antes de iniciar.")
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("categorias", categories))
    app.add_handler(CommandHandler("ofertas", offers))
    app.add_handler(CommandHandler("publicar", publish))
    app.add_handler(CommandHandler("ajuda", help_command))
    app.add_handler(CallbackQueryHandler(category_callback))
    log.info("Radar Certeiro iniciado.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
