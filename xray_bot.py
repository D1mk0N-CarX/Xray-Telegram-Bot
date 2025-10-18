#!/usr/bin/env python3
import subprocess
import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
import qrcode
import io
import os
import re

VLESS_RE = re.compile(r'(vless://[^\s]+)', re.IGNORECASE)

# === Settings ===
BOT_TOKEN = "" # Your Telegram bot Token (ex. BOT_TOKEN = "qwerty123")
ADMIN_ID =  # Your Telegram ID (ex. ADMIN_ID = 123456)
XRAY_BIN_DIR = "/usr/local/bin"

# === LOGS ===
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)

# === HELPERS ===

def run_command(command):
    """Выполнить команду в shell и вернуть результат"""
    try:
        result = subprocess.run(command, shell=True, text=True, capture_output=True)
        return result.stdout.strip() if result.returncode == 0 else result.stderr.strip()
    except Exception as e:
        return f"Ошибка выполнения команды: {e}"

def is_admin(user_id):
    """Проверка ID"""
    return user_id == ADMIN_ID

async def send_qr(update: Update, link: str, caption: str = None):
    """Создать и отправить QR-код по ссылке"""
    qr = qrcode.make(link)
    bio = io.BytesIO()
    qr.save(bio, format="PNG")
    bio.seek(0)
    await update.message.reply_photo(photo=bio, caption=caption or "Ваш QR-код")

# === КОМАНДЫ ===

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Привет! Я бот для управления Xray.\n\n"
        "Команды:\n"
        "/status — проверить статус Xray\n"
        "/mainuser — получить основного клиента\n"
        "/userlist — список клиентов\n"
        "/newuser <имя> — добавить пользователя\n"
        "/rmuser <имя> — удалить пользователя\n"
        "/share <имя> — ссылка и QR клиента\n"
        "/restart — перезапустить Xray"
    )

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return await update.message.reply_text("🚫 Нет доступа")
    output = run_command("systemctl is-active xray")
    msg = "✅ Xray работает" if "active" in output else "❌ Xray не запущен"
    await update.message.reply_text(msg)

async def restart(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Перезапуск Xray core"""
    if not is_admin(update.effective_user.id):
        return await update.message.reply_text("🚫 Нет доступа")

    await update.message.reply_text("🔄 Перезапускаю Xray...")

    output = run_command("systemctl restart xray && sleep 1 && systemctl is-active xray")
    if "active" in output:
        await update.message.reply_text("✅ Xray успешно перезапущен и работает.")
    else:
        await update.message.reply_text(f"❌ Ошибка при перезапуске Xray:\n{output}")


async def mainuser(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return await update.message.reply_text("🚫 Нет доступа")
    output = run_command(f"{XRAY_BIN_DIR}/mainuser")
    for line in output.splitlines():
        if line.startswith("vless://"):
            link = line.strip()
            await send_qr(update, link, caption="🔗 Основной пользователь:\n" + link)
            return
    await update.message.reply_text(output)

async def userlist(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return await update.message.reply_text("🚫 Нет доступа")
    output = run_command(f"{XRAY_BIN_DIR}/userlist")
    await update.message.reply_text(f"👥 Список пользователей:\n\n{output}")

async def newuser(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return await update.message.reply_text("🚫 Нет доступа")
    if len(context.args) != 1:
        return await update.message.reply_text("Использование: /newuser <имя>")
    username = context.args[0]
    output = run_command(f"echo '{username}' | {XRAY_BIN_DIR}/newuser")

    for line in output.splitlines():
        if line.startswith("vless://"):
            link = line.strip()
            await send_qr(update, link, caption=f"✅ Создан пользователь *{username}*\n\n{link}")
            return
    await update.message.reply_text(output)

async def rmuser(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return await update.message.reply_text("🚫 Нет доступа")
    if len(context.args) != 1:
        return await update.message.reply_text("Использование: /rmuser <имя>")
    username = context.args[0]
    cmd = (
        f"jq --arg email '{username}' "
        "'(.inbounds[0].settings.clients) |= map(select(.email != $email))' "
        "/usr/local/etc/xray/config.json > tmp && mv tmp /usr/local/etc/xray/config.json && systemctl restart xray"
    )
    run_command(cmd)
    await update.message.reply_text(f"🗑 Пользователь {username} удалён")

async def share(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return await update.message.reply_text("🚫 Нет доступа")
    if len(context.args) != 1:
        return await update.message.reply_text("Использование: /share <имя>")

    username = context.args[0]

    # 1) Получаем индекс клиента (ключ) через jq
    # Вернёт номер индекса (0-based) или пустую строку
    get_index_cmd = (
        "jq --arg email '{}' '.inbounds[0].settings.clients | to_entries[] | "
        "select(.value.email == $email) | .key' /usr/local/etc/xray/config.json"
    ).format(username)

    try:
        proc = subprocess.run(get_index_cmd, shell=True, text=True, capture_output=True, timeout=5)
        index_str = proc.stdout.strip()
    except Exception as e:
        return await update.message.reply_text(f"Ошибка при получении индекса: {e}")

    if index_str == "":
        return await update.message.reply_text(f"Пользователь с именем '{username}' не найден в config.json")

    # 2) sharelink ожидает число — индекс+1 (мы передаём номер позиции в списке)
    try:
        index_int = int(index_str)
    except ValueError:
        return await update.message.reply_text(f"Невалидный индекс для {username}: '{index_str}'")

    choice_number = index_int + 1

    # Вызов sharelink non-interactive: передаём номер через echo
    cmd = f"echo '{choice_number}' | /usr/local/bin/sharelink"
    try:
        proc = subprocess.run(cmd, shell=True, text=True, capture_output=True, timeout=6)
        out = proc.stdout + proc.stderr
    except Exception as e:
        return await update.message.reply_text(f"Ошибка при вызове sharelink: {e}")

    # 3) Пытаемся извлечь vless:// ссылку из вывода
    m = VLESS_RE.search(out)
    if m:
        link = m.group(1)
        # отправляем текстом и QR картинкой
        try:
            await update.message.reply_text(f"🔗 Ссылка для *{username}*:\n\n`{link}`", parse_mode="MarkdownV2")
        except Exception:
            # если Markdown экранирование ломается — отправим без форматирования
            await update.message.reply_text(f"🔗 Ссылка для {username}:\n\n{link}")
        # отправка QR (используем send_qr, которая у тебя уже есть)
        await send_qr(update, link, caption=f"QR для {username}")
        return
    else:
        # Если ссылка не найдена — отправляем сырой вывод для дебага
        debug_msg = out.strip() or "Нет вывода от sharelink"
        await update.message.reply_text(f"Не удалось найти vless-ссылку. Вывод команды:\n\n{debug_msg}")
        
        
# === MAIN ===
def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("mainuser", mainuser))
    app.add_handler(CommandHandler("userlist", userlist))
    app.add_handler(CommandHandler("newuser", newuser))
    app.add_handler(CommandHandler("rmuser", rmuser))
    app.add_handler(CommandHandler("share", share))
    app.add_handler(CommandHandler("restart", restart))


    print("✅ Xray Telegram Bot запущен")
    app.run_polling()

if __name__ == "__main__":
    main()
