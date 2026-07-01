#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ============================================================
#   Telegram Group Moderation Bot
#   100% Python Standard Library - No External Packages!
#   Works in Termux, Linux, Windows - Just run:
#       python bot.py
# ============================================================

import json
import os
import re
import sys
import time
import urllib.request
import urllib.parse
import urllib.error
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List

# ===================== CONFIG =====================
BOT_TOKEN = "8856631292:AAHYXQVOUKyYmMEx7qd6hAvSH5YeXy60Doc"   # <-- BotFather se token yahan paste karo
ADMIN_PASSWORD = "dpay@devesh"
MUTE_MINUTES = 60
# ==================================================

DATA_FILE = "bot_data.json"
API_BASE = f"https://api.telegram.org/bot{BOT_TOKEN}"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Store bot's own ID globally
bot_id = None


# ================================================================
#              TELEGRAM API HELPER FUNCTIONS
# ================================================================

def api_request(method: str, params: dict = None) -> Optional[dict]:
    """Make a request to Telegram Bot API."""
    url = f"{API_BASE}/{method}"
    if params:
        params = {k: v for k, v in params.items() if v is not None}
        data = json.dumps(params).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    else:
        req = urllib.request.Request(url)

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            if not result.get("ok"):
                logger.error(f"API Error ({method}): {result}")
            return result
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="ignore")
        logger.error(f"HTTP {e.code} on {method}: {body}")
        return None
    except Exception as e:
        logger.error(f"Request failed ({method}): {e}")
        return None


def send_message(chat_id: int, text: str, parse_mode: str = None,
                 reply_to: int = None, reply_markup: dict = None) -> Optional[dict]:
    """Send a text message."""
    params = {
        "chat_id": chat_id,
        "text": text,
        "disable_web_page_preview": True,
    }
    if parse_mode:
        params["parse_mode"] = parse_mode
    if reply_to:
        params["reply_to_message_id"] = reply_to
    if reply_markup:
        params["reply_markup"] = reply_markup
    return api_request("sendMessage", params)


def delete_message(chat_id: int, message_id: int) -> Optional[dict]:
    """Delete a message."""
    return api_request("deleteMessage", {"chat_id": chat_id, "message_id": message_id})


def edit_message_reply_markup(chat_id: int, message_id: int, reply_markup: dict = None) -> Optional[dict]:
    """Edit message reply markup."""
    params = {
        "chat_id": chat_id,
        "message_id": message_id,
    }
    if reply_markup:
        params["reply_markup"] = reply_markup
    return api_request("editMessageReplyMarkup", params)


def edit_message_text(chat_id: int, message_id: int, text: str, parse_mode: str = None,
                      reply_markup: dict = None) -> Optional[dict]:
    """Edit message text."""
    params = {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text,
    }
    if parse_mode:
        params["parse_mode"] = parse_mode
    if reply_markup:
        params["reply_markup"] = reply_markup
    return api_request("editMessageText", params)


def answer_callback(callback_query_id: str, text: str = "", show_alert: bool = False) -> Optional[dict]:
    """Answer a callback query."""
    params = {
        "callback_query_id": callback_query_id,
        "text": text,
        "show_alert": show_alert,
    }
    return api_request("answerCallbackQuery", params)


def get_chat_member(chat_id: int, user_id: int) -> Optional[dict]:
    """Get chat member info."""
    return api_request("getChatMember", {"chat_id": chat_id, "user_id": user_id})


def restrict_chat_member(chat_id: int, user_id: int, permissions: dict,
                         until_date: int = None) -> Optional[dict]:
    """Restrict a chat member."""
    params = {
        "chat_id": chat_id,
        "user_id": user_id,
        "permissions": permissions,
    }
    if until_date:
        params["until_date"] = until_date
    return api_request("restrictChatMember", params)


def ban_chat_member(chat_id: int, user_id: int) -> Optional[dict]:
    """Ban a chat member."""
    return api_request("banChatMember", {"chat_id": chat_id, "user_id": user_id})


def promote_chat_member(chat_id: int, user_id: int, **kwargs) -> Optional[dict]:
    """Promote/demote a chat member."""
    params = {"chat_id": chat_id, "user_id": user_id}
    params.update(kwargs)
    return api_request("promoteChatMember", params)


def get_me() -> Optional[dict]:
    """Get bot info."""
    return api_request("getMe")


def get_updates(offset: int = None, timeout: int = 30) -> Optional[dict]:
    """Get updates using long polling."""
    params = {"timeout": timeout, "allowed_updates": json.dumps(["message", "callback_query"])}
    if offset:
        params["offset"] = offset
    return api_request("getUpdates", params)


# ================================================================
#                      DATA STORAGE (JSON)
# ================================================================

def load_data() -> dict:
    """Load data from JSON file."""
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            for key in ["blocked_words", "warnings", "muted_users",
                        "bot_admins", "sessions", "settings"]:
                if key not in data:
                    data[key] = {}
            return data
        except (json.JSONDecodeError, IOError):
            pass
    return {
        "blocked_words": {},
        "warnings": {},
        "muted_users": {},
        "bot_admins": {},
        "sessions": {},
        "settings": {},
    }


def save_data(data: dict):
    """Save data to JSON file."""
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def get_group_settings(data: dict, chat_id: int) -> dict:
    """Get or create settings for a group."""
    cid = str(chat_id)
    if cid not in data["settings"]:
        data["settings"][cid] = {
            "blocked_words_active": False,
            "blocked_words": [],
            "anti_forward": True,
            "anti_link": True,
            "max_warnings": 3,
            "mute_minutes": MUTE_MINUTES,
        }
    return data["settings"][cid]


def get_warnings(data: dict, chat_id: int, user_id: int) -> int:
    """Get warning count."""
    cid = str(chat_id)
    uid = str(user_id)
    if cid not in data["warnings"]:
        data["warnings"][cid] = {}
    return data["warnings"][cid].get(uid, 0)


def set_warnings(data: dict, chat_id: int, user_id: int, count: int):
    """Set warning count."""
    cid = str(chat_id)
    uid = str(user_id)
    if cid not in data["warnings"]:
        data["warnings"][cid] = {}
    data["warnings"][cid][uid] = count


def is_bot_admin(data: dict, user_id: int) -> bool:
    """Check if user is bot admin."""
    return data.get("bot_admins", {}).get(str(user_id), False)


# ================================================================
#                    PERMISSION HELPERS
# ================================================================

def is_group_owner(chat_id: int, user_id: int) -> bool:
    """Check if user is group owner."""
    result = get_chat_member(chat_id, user_id)
    if result and result.get("ok"):
        return result["result"]["status"] == "creator"
    return False


def is_group_admin(chat_id: int, user_id: int) -> bool:
    """Check if user is group admin or owner."""
    result = get_chat_member(chat_id, user_id)
    if result and result.get("ok"):
        return result["result"]["status"] in ("creator", "administrator")
    return False


def can_use_command(chat_id: int, user_id: int, data: dict) -> bool:
    """Check if user can use admin commands in group."""
    if is_group_admin(chat_id, user_id):
        return True
    if is_bot_admin(data, user_id):
        return True
    return False


def can_manage_admin(chat_id: int, user_id: int) -> bool:
    """Check if user can manage admin promotion (owner only)."""
    return is_group_owner(chat_id, user_id)


# ================================================================
#                    UTILITY FUNCTIONS
# ================================================================

def get_user_display(user_id: int, name: str) -> str:
    """Get markdown user mention."""
    safe_name = name.replace("[", "\\[").replace("]", "\\]")
    return f"[{safe_name}](tg://user?id={user_id})"


def contains_link_or_username(text: str) -> bool:
    """Check if text contains links, URLs, usernames, or invite links."""
    if not text:
        return False
    if re.search(r'(t\.me/\+|t\.me/joinchat/|telegram\.me/\+|telegram\.me/joinchat/)', text, re.I):
        return True
    if re.search(r'(https?://|www\.|ftp://)', text, re.I):
        return True
    if re.search(r't\.me/\w+', text, re.I):
        return True
    if re.search(r'@[A-Za-z0-9_]{5,}', text):
        return True
    return False


def mute_user(chat_id: int, user_id: int, minutes: int):
    """Mute a user."""
    until = int(time.time()) + (minutes * 60)
    permissions = {
        "can_send_messages": False,
        "can_send_audios": False,
        "can_send_documents": False,
        "can_send_photos": False,
        "can_send_videos": False,
        "can_send_video_notes": False,
        "can_send_voice_notes": False,
        "can_send_polls": False,
        "can_send_other_messages": False,
        "can_add_web_page_previews": False,
        "can_change_info": False,
        "can_invite_users": False,
        "can_pin_messages": False,
        "can_manage_topics": False,
    }
    restrict_chat_member(chat_id, user_id, permissions, until)


def unmute_user(chat_id: int, user_id: int):
    """Unmute a user."""
    permissions = {
        "can_send_messages": True,
        "can_send_audios": True,
        "can_send_documents": True,
        "can_send_photos": True,
        "can_send_videos": True,
        "can_send_video_notes": True,
        "can_send_voice_notes": True,
        "can_send_polls": True,
        "can_send_other_messages": True,
        "can_add_web_page_previews": True,
        "can_change_info": True,
        "can_invite_users": True,
        "can_pin_messages": True,
        "can_manage_topics": True,
    }
    restrict_chat_member(chat_id, user_id, permissions)


def extract_user_from_reply(msg: dict) -> tuple:
    """Extract target user from reply."""
    reply = msg.get("reply_to_message")
    if reply and reply.get("from"):
        u = reply["from"]
        name = (u.get("first_name", "") + " " + u.get("last_name", "")).strip()
        return u["id"], name, u.get("username")
    return None, None, None


def get_command_args(text: str) -> str:
    """Get arguments after command."""
    parts = text.split(maxsplit=1)
    if len(parts) >= 2:
        return parts[1].strip()
    return ""


def make_inline_keyboard(rows: list) -> dict:
    """Create inline keyboard markup."""
    keyboard = []
    for row in rows:
        kb_row = []
        for btn in row:
            kb_row.append({"text": btn["text"], "callback_data": btn["data"]})
        keyboard.append(kb_row)
    return {"inline_keyboard": keyboard}


# ================================================================
#             MENU KEYBOARD BUILDER
# ================================================================

def build_menu_keyboard(settings: dict) -> dict:
    """Build menu inline keyboard."""
    bw = "✅ ON" if settings.get("blocked_words_active") else "❌ OFF"
    af = "✅ ON" if settings.get("anti_forward", True) else "❌ OFF"
    al = "✅ ON" if settings.get("anti_link", True) else "❌ OFF"
    mw = settings.get("max_warnings", 3)

    return make_inline_keyboard([
        [{"text": f"🚫 Blocked Words: {bw}", "data": "menu_toggle_bw"}],
        [{"text": f"↪️ Anti-Forward: {af}", "data": "menu_toggle_af"}],
        [{"text": f"🔗 Anti-Link/URL: {al}", "data": "menu_toggle_al"}],
        [
            {"text": "➕ Add Word", "data": "menu_add_word"},
            {"text": "📋 View Words", "data": "menu_view_words"},
        ],
        [{"text": "🗑️ Delete Word", "data": "menu_del_word"}],
        [{"text": f"⚠️ Max Warnings: {mw}", "data": "menu_toggle_warn"}],
    ])


# ================================================================
#              COMMAND HANDLERS
# ================================================================

def handle_start(msg: dict, data: dict):
    """Handle /start command."""
    chat = msg["chat"]
    user = msg["from"]
    chat_id = chat["id"]

    if chat["type"] == "private":
        text = (
            "🤖 *Telegram Group Moderation Bot*\n"
            "━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            "Main aapke group ko spam, links, forwarded messages "
            "aur blocked words se protect karta hoon.\n\n"
            "📋 *Setup Steps:*\n"
            "1️⃣ Yahan private chat mein /admin password bhejo\n"
            "2️⃣ Mujhe apne group mein admin banao\n"
            "3️⃣ Group mein /menu type karo\n\n"
            "📋 *Group Commands (Admin/Owner Only - Reply to user):*\n"
            "• /devesh warn\n"
            "• /devesh unwarn\n"
            "• /devesh mute\n"
            "• /devesh unmute\n"
            "• /devesh ban\n"
            "• /devesh admin (sirf owner)\n"
            "• /devesh adminremove (sirf owner)\n\n"
            "⚙️ *Other Admin Commands:*\n"
            "• /menu - Settings panel\n"
            "• /status - Current status\n"
            "• /help - Help"
        )
    else:
        # In group - check if admin
        if not can_use_command(chat_id, user["id"], data):
            send_message(chat_id, "⛔ Ye command sirf *admins* ke liye hai.", "Markdown")
            return
        text = (
            "✅ *Bot active hai!*\n\n"
            "• /menu - Moderation panel\n"
            "• /status - Status dekhein\n"
            "• /help - Commands dekhein"
        )
    send_message(chat_id, text, "Markdown")


def handle_help(msg: dict, data: dict):
    """Handle /help command."""
    chat = msg["chat"]
    user = msg["from"]
    chat_id = chat["id"]

    # In group - admin only
    if chat["type"] != "private":
        if not can_use_command(chat_id, user["id"], data):
            send_message(chat_id, "⛔ Ye command sirf *admins* ke liye hai.", "Markdown")
            return

    text = (
        "📖 *Bot Help Guide*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "🔐 *Authentication (Private Chat):*\n"
        "/admin password - Bot admin bano\n\n"
        "⚙️ *Group Management (Admin Only):*\n"
        "/menu - Moderation settings panel\n"
        "/status - Current group status\n\n"
        "👤 *User Moderation (Admin Only - Reply to user):*\n"
        "/devesh warn - Warning do\n"
        "/devesh unwarn - Warning hatao\n"
        "/devesh mute - Mute karo\n"
        "/devesh unmute - Unmute karo\n"
        "/devesh ban - Ban karo\n"
        "/devesh admin - Admin promote (sirf owner)\n"
        "/devesh adminremove - Admin demote (sirf owner)\n\n"
        f"🛡️ *Auto Moderation:*\n"
        "• Blocked words → *instant delete* (silent)\n"
        "• Forwarded messages → warn → mute\n"
        "• Links/URLs → warn → mute\n"
        f"• Max warnings ke baad auto mute ({MUTE_MINUTES} min)"
    )
    send_message(chat_id, text, "Markdown")


def handle_admin(msg: dict, data: dict):
    """Handle /admin command."""
    chat = msg["chat"]
    user = msg["from"]
    chat_id = chat["id"]

    if chat["type"] != "private":
        # In group - just tell to use private chat
        # Delete the command message to keep group clean
        delete_message(chat_id, msg["message_id"])
        send_message(chat_id,
            "🔐 Authentication k liye mujhe *private chat* mein message karo.\n"
            "Mere profile pe click karo aur wahan /admin password bhejo.",
            "Markdown")
        return

    args = get_command_args(msg.get("text", ""))
    if not args:
        send_message(chat_id,
            "🔑 *Bot Admin Authentication*\n\n"
            "Usage: /admin password\n\n"
            "Example: /admin 12345",
            "Markdown")
        return

    if args.strip() == ADMIN_PASSWORD:
        data["bot_admins"][str(user["id"])] = True
        save_data(data)
        send_message(chat_id,
            "✅ *Authenticated as Bot Admin!*\n\n"
            "Ab tum group mein jaake /menu use karke settings manage kar sakte ho.\n\n"
            "📋 *Available group commands:*\n"
            "• /menu - Moderation panel\n"
            "• /status - Group status\n"
            "• /devesh action - Reply commands",
            "Markdown")
        logger.info(f"New bot admin: {user['id']} ({user.get('first_name', '')})")
    else:
        send_message(chat_id, "❌ *Galat password!* Try again.", "Markdown")


def handle_menu(msg: dict, data: dict):
    """Handle /menu command - Admin/Owner only in group."""
    chat = msg["chat"]
    user = msg["from"]
    chat_id = chat["id"]

    if chat["type"] == "private":
        send_message(chat_id, "⚠️ Ye command sirf group mein kaam karti hai.")
        return

    # STRICT: Only admin/owner can use
    if not can_use_command(chat_id, user["id"], data):
        send_message(chat_id, "⛔ Ye command sirf *admins* ke liye hai.", "Markdown")
        return

    settings = get_group_settings(data, chat_id)
    save_data(data)
    keyboard = build_menu_keyboard(settings)

    send_message(chat_id,
        f"⚙️ *Moderation Settings*\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📁 Group: `{chat.get('title', 'Unknown')}`\n"
        f"🆔 ID: `{chat_id}`\n\n"
        f"👤 Issued by: {get_user_display(user['id'], user.get('first_name', 'Admin'))}",
        "Markdown", reply_markup=keyboard)


def handle_status(msg: dict, data: dict):
    """Handle /status command - Admin/Owner only in group."""
    chat = msg["chat"]
    user = msg["from"]
    chat_id = chat["id"]

    if chat["type"] == "private":
        send_message(chat_id, "⚠️ Ye command sirf group mein use karo.")
        return

    # STRICT: Only admin/owner can use
    if not can_use_command(chat_id, user["id"], data):
        send_message(chat_id, "⛔ Ye command sirf *admins* ke liye hai.", "Markdown")
        return

    settings = get_group_settings(data, chat_id)
    warns = get_warnings(data, chat_id, user["id"])
    max_w = settings.get("max_warnings", 3)
    words_count = len(settings.get("blocked_words", []))

    text = (
        f"📊 *Group Status*\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🚫 Blocked Words: {'✅ ON' if settings.get('blocked_words_active') else '❌ OFF'} "
        f"({words_count} words)\n"
        f"↪️ Anti-Forward: {'✅ ON' if settings.get('anti_forward', True) else '❌ OFF'}\n"
        f"🔗 Anti-Link: {'✅ ON' if settings.get('anti_link', True) else '❌ OFF'}\n"
        f"⚠️ Max Warnings: {max_w}\n"
        f"🔇 Mute Duration: {settings.get('mute_minutes', MUTE_MINUTES)} min\n\n"
        f"👤 Tumhare warnings: *{warns}/{max_w}*"
    )
    send_message(chat_id, text, "Markdown")


def handle_devesh(msg: dict, data: dict):
    """Handle /devesh command - Admin/Owner only in group."""
    chat = msg["chat"]
    user = msg["from"]
    chat_id = chat["id"]

    if chat["type"] == "private":
        send_message(chat_id, "⚠️ Ye command sirf group mein use karo.")
        return

    # STRICT: Only admin/owner can use /devesh
    if not can_use_command(chat_id, user["id"], data):
        send_message(chat_id, "⛔ Ye command sirf *admins* ke liye hai.", "Markdown")
        return

    args = get_command_args(msg.get("text", ""))

    if not args:
        send_message(chat_id,
            "📋 *Available Commands (Admin Only - Reply to a user):*\n"
            "━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            "• /devesh warn - Warning do\n"
            "• /devesh unwarn - Warning hatao\n"
            "• /devesh mute - Mute karo\n"
            "• /devesh unmute - Unmute karo\n"
            "• /devesh ban - Ban karo\n"
            "• /devesh admin - Admin banao (sirf owner)\n"
            "• /devesh adminremove - Admin hatao (sirf owner)\n\n"
            "⚠️ Kisi bhi user ki message pe *reply* karke ye commands use karo.",
            "Markdown")
        return

    action = args.strip().lower()
    target_id, target_name, target_username = extract_user_from_reply(msg)

    if not target_id:
        send_message(chat_id,
            "⚠️ Kisi ki message pe *reply* karo aur phir command use karo.",
            "Markdown")
        return

    if target_id == bot_id:
        send_message(chat_id, "🤖 Mujhe moderate nahi kar sakte!")
        return

    target_is_admin = is_group_admin(chat_id, target_id)
    display = get_user_display(target_id, target_name or "User")

    # ---- OWNER-ONLY COMMANDS (admin/adminremove) ----
    if action in ("admin", "adminremove"):
        if not can_manage_admin(chat_id, user["id"]):
            send_message(chat_id,
                "⛔ Ye command sirf *Group Owner* use kar sakta hai.",
                "Markdown")
            return

        if action == "admin":
            if target_is_admin:
                send_message(chat_id, f"ℹ️ {display} pehle se admin hai.", "Markdown")
                return
            result = promote_chat_member(
                chat_id, target_id,
                can_change_info=True,
                can_delete_messages=True,
                can_invite_users=True,
                can_restrict_members=True,
                can_pin_messages=True,
                can_promote_members=False,
                can_manage_chat=True,
                can_manage_video_chats=True,
            )
            if result and result.get("ok"):
                send_message(chat_id, f"👑 {display} ko *admin bana diya* gaya hai!", "Markdown")
            else:
                send_message(chat_id, "❌ Nahi ho paya. Check karo ke mere paas promote ka permission hai.")

        elif action == "adminremove":
            if not target_is_admin:
                send_message(chat_id, f"ℹ️ {display} admin nahi hai.", "Markdown")
                return
            result = promote_chat_member(
                chat_id, target_id,
                can_change_info=False,
                can_delete_messages=False,
                can_invite_users=False,
                can_restrict_members=False,
                can_pin_messages=False,
                can_promote_members=False,
                can_manage_chat=False,
                can_manage_video_chats=False,
            )
            if result and result.get("ok"):
                send_message(chat_id, f"⬇️ {display} se *admin hataya* gaya hai.", "Markdown")
            else:
                send_message(chat_id, "❌ Nahi ho paya. Check karo ke mere paas promote ka permission hai.")
        return

    # ---- ADMIN COMMANDS (warn/unwarn/mute/unmute/ban) ----
    # Already checked can_use_command above, so we're good

    if target_is_admin and action in ("warn", "mute", "ban"):
        send_message(chat_id, "⛔ Group admins/owner ko moderate nahi kar sakte.")
        return

    settings = get_group_settings(data, chat_id)

    if action == "warn":
        current = get_warnings(data, chat_id, target_id)
        max_warn = settings.get("max_warnings", 3)
        new_count = current + 1
        set_warnings(data, chat_id, target_id, new_count)

        if new_count >= max_warn:
            mute_mins = settings.get("mute_minutes", MUTE_MINUTES)
            mute_user(chat_id, target_id, mute_mins)
            set_warnings(data, chat_id, target_id, 0)
            save_data(data)
            send_message(chat_id,
                f"⚠️ {display} ko warning mili ({new_count}/{max_warn})\n"
                f"🔇 *Auto-mute: {mute_mins} minute* (max warnings reached!)",
                "Markdown")
        else:
            save_data(data)
            send_message(chat_id,
                f"⚠️ {display} ko warning mili ({new_count}/{max_warn})",
                "Markdown")

    elif action == "unwarn":
        current = get_warnings(data, chat_id, target_id)
        if current <= 0:
            send_message(chat_id, f"ℹ️ {display} ke paas koi warning nahi hai.", "Markdown")
            return
        set_warnings(data, chat_id, target_id, current - 1)
        save_data(data)
        max_warn = settings.get("max_warnings", 3)
        send_message(chat_id,
            f"✅ {display} se 1 warning hatayi gayi. ({current - 1}/{max_warn})",
            "Markdown")

    elif action == "mute":
        mute_mins = settings.get("mute_minutes", MUTE_MINUTES)
        mute_user(chat_id, target_id, mute_mins)
        save_data(data)
        send_message(chat_id,
            f"🔇 {display} ko *{mute_mins} minute* ke liye mute kar diya.",
            "Markdown")

    elif action == "unmute":
        unmute_user(chat_id, target_id)
        send_message(chat_id, f"🔊 {display} ko *unmute* kar diya.", "Markdown")

    elif action == "ban":
        result = ban_chat_member(chat_id, target_id)
        if result and result.get("ok"):
            send_message(chat_id, f"🔨 {display} ko *ban* kar diya!", "Markdown")
        else:
            send_message(chat_id, "❌ Ban nahi ho paya. Check karo ke mere paas ban ka permission hai.")

    else:
        send_message(chat_id,
            f"❓ Unknown action: `{action}`\n\n"
            "Valid: warn, unwarn, mute, unmute, ban, admin, adminremove",
            "Markdown")


# ================================================================
#              CALLBACK QUERY HANDLERS
# ================================================================

def handle_callback_query(callback: dict, data: dict):
    """Handle inline button callbacks."""
    cb_id = callback["id"]
    cb_data = callback.get("data", "")
    msg = callback.get("message")
    user = callback.get("from")
    chat_id = msg["chat"]["id"] if msg else None

    if not msg or not user or not chat_id:
        return

    # All callback actions require admin in group
    if not can_use_command(chat_id, user["id"], data):
        answer_callback(cb_id, "⛔ Sirf admins!", True)
        return

    # Menu toggle callbacks
    if cb_data.startswith("menu_toggle_"):
        settings = get_group_settings(data, chat_id)

        if cb_data == "menu_toggle_bw":
            settings["blocked_words_active"] = not settings["blocked_words_active"]
            save_data(data)
            status = "ON ✅" if settings["blocked_words_active"] else "OFF ❌"
            answer_callback(cb_id, f"Blocked Words: {status}")

        elif cb_data == "menu_toggle_af":
            settings["anti_forward"] = not settings.get("anti_forward", True)
            save_data(data)
            status = "ON ✅" if settings["anti_forward"] else "OFF ❌"
            answer_callback(cb_id, f"Anti-Forward: {status}")

        elif cb_data == "menu_toggle_al":
            settings["anti_link"] = not settings.get("anti_link", True)
            save_data(data)
            status = "ON ✅" if settings["anti_link"] else "OFF ❌"
            answer_callback(cb_id, f"Anti-Link: {status}")

        elif cb_data == "menu_toggle_warn":
            cycle = [1, 2, 3, 5, 10]
            current = settings.get("max_warnings", 3)
            idx = cycle.index(current) if current in cycle else 2
            settings["max_warnings"] = cycle[(idx + 1) % len(cycle)]
            save_data(data)
            answer_callback(cb_id, f"Max Warnings: {settings['max_warnings']}")

        # Refresh keyboard
        new_keyboard = build_menu_keyboard(settings)
        edit_message_reply_markup(chat_id, msg["message_id"], new_keyboard)

    # Add word
    elif cb_data == "menu_add_word":
        uid = str(user["id"])
        data["sessions"][uid] = {
            "action": "add_word",
            "chat_id": chat_id,
            "step": "waiting_word",
        }
        save_data(data)
        answer_callback(cb_id)
        send_message(user["id"],
            "📝 *Word bhejo jo block karna hai:*",
            "Markdown")

    # View words
    elif cb_data == "menu_view_words":
        settings = get_group_settings(data, chat_id)
        words = settings.get("blocked_words", [])
        if not words:
            text = "📋 *Blocked Words:*\n\n_Koi word add nahi hai abhi._"
        else:
            word_list = "\n".join([f"  `{i+1}.` {w}" for i, w in enumerate(words)])
            text = f"📋 *Blocked Words ({len(words)}):*\n\n{word_list}"
        answer_callback(cb_id)
        send_message(user["id"], text, "Markdown")

    # Delete word
    elif cb_data == "menu_del_word":
        settings = get_group_settings(data, chat_id)
        words = settings.get("blocked_words", [])
        if not words:
            answer_callback(cb_id, "Koi word nahi hai delete karne ko.", True)
            return
        uid = str(user["id"])
        data["sessions"][uid] = {
            "action": "del_word",
            "chat_id": chat_id,
            "step": "waiting_word",
        }
        save_data(data)
        word_list = "\n".join([f"  `{i+1}.` {w}" for i, w in enumerate(words)])
        answer_callback(cb_id)
        send_message(user["id"],
            f"🗑️ *Word bhejo ya number jo delete karna ho:*\n\n{word_list}",
            "Markdown")

    # Confirm add word
    elif cb_data in ("confirm_add_activate", "confirm_add_only"):
        uid = str(user["id"])
        session = data["sessions"].get(uid)
        if not session or session.get("step") != "confirm":
            answer_callback(cb_id, "Session expire ho gaya.", True)
            return

        word = session.get("pending_word", "")
        session_chat_id = session.get("chat_id")
        settings = get_group_settings(data, session_chat_id)

        if word and word.lower() not in [w.lower() for w in settings.get("blocked_words", [])]:
            settings["blocked_words"].append(word)

        activate = cb_data == "confirm_add_activate"
        if activate:
            settings["blocked_words_active"] = True

        del data["sessions"][uid]
        save_data(data)

        answer_callback(cb_id)
        status = "✅ aur activate bhi kar diya!" if activate else "(abhi activate nahi hai)"
        try:
            edit_message_text(user["id"], msg["message_id"],
                f"✅ Word add ho gaya: `{word}`\n{status}", "Markdown")
        except:
            send_message(user["id"],
                f"✅ Word add ho gaya: `{word}`\n{status}", "Markdown")


# ================================================================
#        PRIVATE CHAT SESSION HANDLER (Add/Delete Word)
# ================================================================

def handle_private_session(msg: dict, data: dict):
    """Handle private chat sessions for adding/deleting words."""
    user = msg["from"]
    uid = str(user["id"])
    session = data["sessions"].get(uid)

    if not session:
        return False

    action = session.get("action")
    session_chat_id = session.get("chat_id")
    text = msg.get("text", "").strip()

    if action == "add_word" and session.get("step") == "waiting_word":
        if not text:
            send_message(user["id"], "❌ Khali word nahi bhej sakte.")
            return True

        word = text.lower()
        settings = get_group_settings(data, session_chat_id)
        existing = [w.lower() for w in settings.get("blocked_words", [])]

        if word in existing:
            send_message(user["id"], f"⚠️ `{word}` pehle se list mein hai.", "Markdown")
            del data["sessions"][uid]
            save_data(data)
            return True

        data["sessions"][uid]["pending_word"] = word
        data["sessions"][uid]["step"] = "confirm"
        save_data(data)

        keyboard = make_inline_keyboard([
            [
                {"text": "▶️ Activate Now", "data": "confirm_add_activate"},
                {"text": "📋 Add Only", "data": "confirm_add_only"},
            ]
        ])
        send_message(user["id"],
            f"📝 Word: `{word}`\n\nKya karna hai?",
            "Markdown", reply_markup=keyboard)
        return True

    if action == "del_word" and session.get("step") == "waiting_word":
        settings = get_group_settings(data, session_chat_id)
        words = settings.get("blocked_words", [])
        removed = None

        if text.isdigit():
            idx = int(text) - 1
            if 0 <= idx < len(words):
                removed = words.pop(idx)
                settings["blocked_words"] = words
        else:
            for w in words:
                if w.lower() == text.lower():
                    words.remove(w)
                    removed = w
                    settings["blocked_words"] = words
                    break

        del data["sessions"][uid]
        save_data(data)

        if removed:
            send_message(user["id"], f"✅ Delete ho gaya: `{removed}`", "Markdown")
        else:
            send_message(user["id"], "❌ Word nahi mila. Dobara /menu se try karo.")
        return True

    return False


# ================================================================
#          AUTO-MODERATION (Messages in Groups)
# ================================================================

def auto_moderate(msg: dict, data: dict):
    """Auto-moderate group messages - BLOCKED WORDS DELETE INSTANTLY."""
    chat = msg["chat"]
    user = msg.get("from")

    if not user or chat["type"] not in ("group", "supergroup"):
        return

    chat_id = chat["id"]
    user_id = user["id"]

    # Ignore bots
    if user.get("is_bot"):
        return

    # IGNORE ADMINS AND OWNER - They can post anything
    if is_group_admin(chat_id, user_id):
        return

    # IGNORE BOT ADMINS
    if is_bot_admin(data, user_id):
        return

    settings = get_group_settings(data, chat_id)
    text = msg.get("text", "") or msg.get("caption", "") or ""
    name = (user.get("first_name", "") + " " + user.get("last_name", "")).strip()
    display = get_user_display(user_id, name or "User")

    # ====================================
    # BLOCKED WORDS - INSTANT SILENT DELETE
    # No warning message, just delete!
    # ====================================
    if settings.get("blocked_words_active") and settings.get("blocked_words"):
        for bw in settings["blocked_words"]:
            if bw.lower() in text.lower():
                delete_message(chat_id, msg["message_id"])
                logger.info(f"Blocked word '{bw}' from user {user_id} in chat {chat_id} - DELETED")
                return

    # ---- ANTI-FORWARD ----
    if settings.get("anti_forward", True) and msg.get("forward_origin"):
        delete_message(chat_id, msg["message_id"])

        current = get_warnings(data, chat_id, user_id)
        max_warn = settings.get("max_warnings", 3)
        new_count = current + 1
        set_warnings(data, chat_id, user_id, new_count)

        if new_count >= max_warn:
            mute_mins = settings.get("mute_minutes", MUTE_MINUTES)
            mute_user(chat_id, user_id, mute_mins)
            set_warnings(data, chat_id, user_id, 0)
            save_data(data)
            send_message(chat_id,
                f"↪️ Forwarded messages allowed nahi hain.\n"
                f"⚠️ {display} warning: {new_count}/{max_warn}\n"
                f"🔇 *Auto-mute: {mute_mins} minute*",
                "Markdown")
        else:
            save_data(data)
            send_message(chat_id,
                f"↪️ Forwarded messages allowed nahi hain.\n"
                f"⚠️ {display} warning: {new_count}/{max_warn}",
                "Markdown")
        return

    # ---- ANTI-LINK / URL / USERNAME / INVITE ----
    if settings.get("anti_link", True) and contains_link_or_username(text):
        delete_message(chat_id, msg["message_id"])

        current = get_warnings(data, chat_id, user_id)
        max_warn = settings.get("max_warnings", 3)
        new_count = current + 1
        set_warnings(data, chat_id, user_id, new_count)

        if new_count >= max_warn:
            mute_mins = settings.get("mute_minutes", MUTE_MINUTES)
            mute_user(chat_id, user_id, mute_mins)
            set_warnings(data, chat_id, user_id, 0)
            save_data(data)
            send_message(chat_id,
                f"🔗 Links, URLs, usernames aur invite links allowed nahi hain.\n"
                f"⚠️ {display} warning: {new_count}/{max_warn}\n"
                f"🔇 *Auto-mute: {mute_mins} minute*",
                "Markdown")
        else:
            save_data(data)
            send_message(chat_id,
                f"🔗 Links, URLs, usernames aur invite links allowed nahi hain.\n"
                f"⚠️ {display} warning: {new_count}/{max_warn}",
                "Markdown")
        return


# ================================================================
#              MAIN MESSAGE ROUTER
# ================================================================

def process_message(msg: dict, data: dict):
    """Route incoming message to correct handler."""
    text = msg.get("text", "")
    chat = msg["chat"]

    # Non-text messages (photos, videos, etc.) - check moderation
    if not text:
        if chat["type"] in ("group", "supergroup"):
            auto_moderate(msg, data)
        return

    # Commands
    if text.startswith("/start"):
        handle_start(msg, data)
    elif text.startswith("/help"):
        handle_help(msg, data)
    elif text.startswith("/admin"):
        handle_admin(msg, data)
    elif text.startswith("/menu"):
        handle_menu(msg, data)
    elif text.startswith("/status"):
        handle_status(msg, data)
    elif text.startswith("/devesh"):
        handle_devesh(msg, data)
    else:
        # Non-command messages
        if chat["type"] == "private":
            handle_private_session(msg, data)
        else:
            # Auto-moderate group messages (blocked words, links, forwards)
            auto_moderate(msg, data)


# ================================================================
#                   BOT MAIN LOOP
# ================================================================

def main():
    """Main bot loop with long polling."""
    global bot_id

    # Validate token
    if BOT_TOKEN == "PASTE_BOT_TOKEN_HERE":
        print("=" * 50)
        print("  ERROR: Bot token set nahi hai!")
        print("  bot.py file mein BOT_TOKEN apna token paste karo")
        print("=" * 50)
        sys.exit(1)

    # Test connection and get bot info
    print("=" * 50)
    print("  Telegram Moderation Bot Starting...")
    print("=" * 50)

    me = get_me()
    if not me or not me.get("ok"):
        print("❌ Bot token galat hai ya internet nahi hai!")
        print("   Check karo ke token sahi hai.")
        sys.exit(1)

    bot_id = me["result"]["id"]
    bot_name = me["result"].get("first_name", "Bot")
    bot_username = me["result"].get("username", "unknown")

    print(f"✅ Bot started: @{bot_username} ({bot_name})")
    print(f"🆔 Bot ID: {bot_id}")
    print(f"⚙️ Mute Duration: {MUTE_MINUTES} minutes")
    print(f"📁 Data File: {DATA_FILE}")
    print("=" * 50)
    print("  Bot is running... Press Ctrl+C to stop")
    print("=" * 50)

    # Initialize data file
    if not os.path.exists(DATA_FILE):
        save_data(load_data())
        logger.info(f"Created {DATA_FILE}")

    # Main polling loop
    offset = 0
    while True:
        try:
            result = get_updates(offset=offset, timeout=30)

            if not result or not result.get("ok"):
                if result:
                    logger.warning(f"GetUpdates error: {result}")
                time.sleep(5)
                continue

            updates = result.get("result", [])

            for update in updates:
                offset = update["update_id"] + 1

                try:
                    data = load_data()

                    if "message" in update:
                        process_message(update["message"], data)
                    elif "callback_query" in update:
                        handle_callback_query(update["callback_query"], data)

                except Exception as e:
                    logger.error(f"Error processing update: {e}")
                    import traceback
                    traceback.print_exc()

        except KeyboardInterrupt:
            print("\n" + "=" * 50)
            print("  Bot stopped by user")
            print("=" * 50)
            break
        except Exception as e:
            logger.error(f"Polling error: {e}")
            time.sleep(5)


if __name__ == "__main__":
    main()
