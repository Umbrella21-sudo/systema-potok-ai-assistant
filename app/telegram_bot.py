import asyncio, logging
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatAction
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters
from app.agent import ProjectAgent
from app.config import get_settings
from app.rate_limit import SlidingWindowLimiter
from app.conversation import remember
log=logging.getLogger(__name__)
_limiter=SlidingWindowLimiter(get_settings().telegram_requests_per_minute)
_global_slots=asyncio.Semaphore(get_settings().telegram_global_concurrency)

async def _allowed(update: Update) -> bool:
    user=update.effective_user; allowed=get_settings().allowed_users
    # A blank list deliberately enables the public demonstration mode. Deployments
    # that set IDs remain restricted to those IDs.
    return bool(user and (not allowed or user.id in allowed))
async def _reject(update: Update):
    if update.effective_message: await update.effective_message.reply_text("Доступ к этому demo-боту ограничен.")
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await _allowed(update): return await _reject(update)
    await update.message.reply_text("Здравствуйте. Я помогу подготовиться к встрече и работать с demo CRM. /help")
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await _allowed(update): return await _reject(update)
    await update.message.reply_text("Примеры: «Подготовь меня к встрече с Альфой», «Какие риски по портфелю?» и «Зафиксируй итоги встречи…». Изменения CRM всегда требуют вашего подтверждения.")
async def demo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await _allowed(update): return await _reject(update)
    await update.message.reply_text("DEMO DATA: используются вымышленные данные; реальные 1С/Битрикс24 не подключены. Попробуйте briefing по ООО Альфа.")
async def message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await _allowed(update): return await _reject(update)
    actor=f"telegram:{update.effective_user.id}"; await update.effective_chat.send_action(ChatAction.TYPING)
    if not _limiter.allow(actor):
        return await update.message.reply_text("Для публичного demo действует лимит запросов. Подождите минуту и повторите.")
    try:
        async with _global_slots:
            user_text=update.message.text or ""
            agent=ProjectAgent()
            answer=await asyncio.wait_for(agent.reply(user_text,actor,context.user_data.get("history",[]),context.user_data.get("active_client")),timeout=get_settings().request_timeout_seconds+20)
            if agent.resolved_client: context.user_data["active_client"]=agent.resolved_client
    except Exception: log.exception("Agent request failed"); answer="Не удалось обработать запрос. Попробуйте ещё раз."
    context.user_data["history"]=remember(context.user_data.get("history",[]), user_text, answer)
    request_id=answer.rsplit("Код подтверждения: ",1)[-1] if "Код подтверждения: " in answer else None
    keyboard=InlineKeyboardMarkup([[InlineKeyboardButton("✅ Подтвердить",callback_data=f"ok:{request_id}"),InlineKeyboardButton("❌ Отменить",callback_data=f"no:{request_id}")]]) if request_id else None
    await update.message.reply_text(answer[:4096],reply_markup=keyboard)
async def callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q=update.callback_query; await q.answer()
    if not await _allowed(update): return await q.edit_message_text("Доступ ограничен.")
    try:
        kind,request_id=q.data.split(":",1); agent=ProjectAgent(); actor=f"telegram:{update.effective_user.id}"
        answer=await agent.confirm(request_id,actor) if kind=="ok" else agent.cancel(request_id,actor)
    except Exception: answer="Подтверждение недоступно, истекло или уже использовано."
    context.user_data["history"]=remember(context.user_data.get("history",[]), "Подтверждение действия", answer)
    await q.edit_message_text(answer)
def run() -> None:
    token=get_settings().telegram_bot_token
    if not token: raise RuntimeError("TELEGRAM_BOT_TOKEN is not configured")
    app=Application.builder().token(token).build(); app.add_handler(CommandHandler("start",start)); app.add_handler(CommandHandler("help",help_command)); app.add_handler(CommandHandler("demo",demo)); app.add_handler(CallbackQueryHandler(callback)); app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,message)); app.run_polling()
