"""The centre's Telegram bot.

    python manage.py runbot

Runs inside the Django project rather than as a separate service, so it
reaches the ORM directly — no second copy of the models, no internal API to
keep in sync. Long polling: no public URL or TLS certificate needed, which
is what makes it usable from a laptop on day one.

What it does:
  * links a Telegram chat to an account, using the phone number Telegram
    itself vouches for;
  * sends password-reset codes;
  * is the delivery channel for every other notification the system sends.
"""

import asyncio
import logging

from asgiref.sync import sync_to_async
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.users.services import (
    issue_reset_code,
    link_telegram,
    unlink_telegram,
    user_for_chat,
)

logger = logging.getLogger(__name__)

BTN_RESET = "🔑 Parolni tiklash"
BTN_UNLINK = "❌ Ulanishni uzish"

WELCOME = (
    "Assalomu alaykum! Bu — o'quv markazi boti.\n\n"
    "Akkauntingizni bog'lash uchun pastdagi tugma orqali telefon "
    "raqamingizni yuboring. Raqamni qo'lda yozish shart emas."
)
# Deliberately identical whether or not the number is registered: a
# different answer would turn the bot into a way to test which numbers
# belong to the centre.
NEUTRAL = (
    "Rahmat! Agar bu raqam markaz bazasida bo'lsa, akkaunt bog'landi.\n"
    "Bog'lanmagan bo'lsa, administratorga murojaat qiling."
)
NOT_LINKED = (
    "Avval akkauntingizni bog'lang — /start buyrug'ini yuboring."
)


class Command(BaseCommand):
    help = "Run the Telegram bot (long polling)."

    def handle(self, *args, **options):
        if not settings.TELEGRAM_BOT_TOKEN:
            raise CommandError(
                "TELEGRAM_BOT_TOKEN is empty. Add it to .env — get one from @BotFather."
            )
        try:
            from aiogram import Bot, Dispatcher, F
            from aiogram.filters import Command as TgCommand
            from aiogram.filters import CommandStart
            from aiogram.types import (
                KeyboardButton,
                Message,
                ReplyKeyboardMarkup,
                ReplyKeyboardRemove,
            )
        except ImportError:
            raise CommandError("aiogram is not installed. pip install -r requirements/base.txt") from None

        bot = Bot(token=settings.TELEGRAM_BOT_TOKEN)
        dp = Dispatcher()

        contact_kb = ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text="📱 Raqamni yuborish", request_contact=True)]],
            resize_keyboard=True,
            one_time_keyboard=True,
        )
        menu_kb = ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text=BTN_RESET)], [KeyboardButton(text=BTN_UNLINK)]],
            resize_keyboard=True,
        )

        # --- ORM calls have to be wrapped: handlers run in an event loop ---
        a_user_for_chat = sync_to_async(user_for_chat)
        a_link = sync_to_async(link_telegram)
        a_unlink = sync_to_async(unlink_telegram)
        a_issue = sync_to_async(issue_reset_code)

        @dp.message(CommandStart())
        async def start(message: Message):
            user = await a_user_for_chat(message.chat.id)
            if user:
                await message.answer(
                    f"Siz allaqachon bog'langansiz: {user.get_full_name()}",
                    reply_markup=menu_kb,
                )
            else:
                await message.answer(WELCOME, reply_markup=contact_kb)

        @dp.message(F.contact)
        async def contact(message: Message):
            # SECURITY: Telegram lets a user forward ANYONE's contact card.
            # Only a card whose user_id equals the sender's is that sender's
            # own, Telegram-verified number. Without this check, anyone could
            # claim another person's account by forwarding their contact.
            if message.contact.user_id != message.from_user.id:
                await message.answer(
                    "Faqat o'zingizning raqamingizni yuborishingiz mumkin.",
                    reply_markup=contact_kb,
                )
                return

            user = await a_link(message.contact.phone_number, message.chat.id)
            if user:
                await message.answer(
                    f"Bog'landi: {user.get_full_name()}", reply_markup=menu_kb
                )
            else:
                await message.answer(NEUTRAL, reply_markup=ReplyKeyboardRemove())

        @dp.message(F.text == BTN_RESET)
        async def reset(message: Message):
            user = await a_user_for_chat(message.chat.id)
            if not user:
                await message.answer(NOT_LINKED, reply_markup=contact_kb)
                return
            code = await a_issue(user)
            minutes = int(settings.PASSWORD_RESET_CODE_TTL.total_seconds() // 60)
            await message.answer(
                f"Tasdiqlash kodi: {code}\n\n"
                f"Kod {minutes} daqiqa amal qiladi. Uni saytdagi "
                f"«Parolni tiklash» oynasiga kiriting.\n"
                f"Kodni hech kimga bermang."
            )

        @dp.message(F.text == BTN_UNLINK)
        @dp.message(TgCommand("stop"))
        async def unlink(message: Message):
            removed = await a_unlink(message.chat.id)
            await message.answer(
                "Ulanish uzildi." if removed else "Siz bog'lanmagansiz.",
                reply_markup=ReplyKeyboardRemove(),
            )

        @dp.message()
        async def fallback(message: Message):
            user = await a_user_for_chat(message.chat.id)
            await message.answer(
                "Quyidagi tugmalardan foydalaning." if user else NOT_LINKED,
                reply_markup=menu_kb if user else contact_kb,
            )

        self.stdout.write(self.style.SUCCESS("Bot ishga tushdi. To'xtatish: Ctrl+C"))

        async def run():
            # Drop anything queued while the bot was down — a stale /start
            # answered an hour late only confuses people.
            await bot.delete_webhook(drop_pending_updates=True)
            await dp.start_polling(bot)

        try:
            asyncio.run(run())
        except KeyboardInterrupt:
            self.stdout.write(self.style.WARNING("\nBot to'xtatildi."))
