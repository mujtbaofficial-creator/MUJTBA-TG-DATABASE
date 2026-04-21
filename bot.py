import os
import sqlite3
import logging
import httpx
import asyncio
from typing import Union
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command, CommandObject
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

BOT_TOKEN = "8792668356:AAGV82DBpyuVsp1_iyyMRClYwEpvozYOQco"
ADMIN_ID = 7847937078  
CHANNEL_ID = "@ammar_devs" 
GROUP_ID = -1003030778414   
CHANNEL_LINK = "https://t.me/ammar_devs"
GROUP_LINK = "https://t.me/OTP_X_AMMAR"
API_URL = "https://famofc.site/api/database.php"

logging.basicConfig(level=logging.INFO)

def init_db():
    conn = sqlite3.connect("bot_database.db")
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        referrals INTEGER DEFAULT 0,
        points INTEGER DEFAULT 0,
        referred_by INTEGER
    )''')
    conn.commit()
    conn.close()

def get_user(user_id):
    conn = sqlite3.connect("bot_database.db")
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    user = cursor.fetchone()
    conn.close()
    return user

def get_all_users():
    conn = sqlite3.connect("bot_database.db")
    cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM users")
    users = cursor.fetchall()
    conn.close()
    return [u[0] for u in users]

def add_user(user_id, referred_by=None):
    conn = sqlite3.connect("bot_database.db")
    cursor = conn.cursor()
    cursor.execute("INSERT OR IGNORE INTO users (user_id, referred_by) VALUES (?, ?)", (user_id, referred_by))
    conn.commit()
    conn.close()

def update_points(user_id, amount):
    conn = sqlite3.connect("bot_database.db")
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET points = points + ?, referrals = referrals + 1 WHERE user_id = ?", (amount, user_id))
    conn.commit()
    conn.close()

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

class SearchState(StatesGroup):
    waiting_for_query = State()

class AdminState(StatesGroup):
    waiting_for_broadcast = State()

def get_join_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 Join Channel", url=CHANNEL_LINK)],
        [InlineKeyboardButton(text="👥 Join Group", url=GROUP_LINK)],
        [InlineKeyboardButton(text="✅ Verify Membership", callback_data="verify_join")]
    ])

def get_main_menu(user_id):
    kb = [
        [KeyboardButton(text="🔍 Check Data")],
        [KeyboardButton(text="💰 My Wallet"), KeyboardButton(text="🔗 Refer & Earn")]
    ]
    if user_id == ADMIN_ID:
        kb.append([KeyboardButton(text="👨‍✈️ Admin Panel")])
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)

async def is_member(user_id):
    try:
        c_member = await bot.get_chat_member(CHANNEL_ID, user_id)
        g_member = await bot.get_chat_member(GROUP_ID, user_id)
        valid = ['member', 'administrator', 'creator']
        return c_member.status in valid and g_member.status in valid
    except:
        return False

@dp.message(Command("start"))
async def start_cmd(message: types.Message, command: CommandObject):
    user_id = message.from_user.id
    args = command.args
    user_exists = get_user(user_id)
    if not user_exists:
        ref_id = None
        if args and args.startswith("ref_"):
            try:
                ref_id = int(args.replace("ref_", ""))
                if ref_id != user_id:
                    update_points(ref_id, 1)
                    try:
                        await bot.send_message(ref_id, f"🎁 *New Referral!*\nUser `{user_id}` joined. You earned 1 point!", parse_mode="Markdown")
                    except: pass
            except: pass
        add_user(user_id, ref_id)
    if not await is_member(user_id):
        await message.answer("👋 *Welcome!*\n\nDatabase access karne ke liye niche diye gaye buttons join karein.", reply_markup=get_join_kb(), parse_mode="Markdown")
    else:
        await message.answer("✅ Welcome back!", reply_markup=get_main_menu(user_id))

@dp.callback_query(F.data == "verify_join")
async def verify_callback(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    if await is_member(user_id):
        await callback.message.delete()
        await callback.message.answer("🎉 Verification Success!", reply_markup=get_main_menu(user_id))
    else:
        await callback.answer("❌ Please join both first!", show_alert=True)

@dp.message(F.text == "💰 My Wallet")
async def wallet_handler(message: types.Message):
    user = get_user(message.from_user.id)
    if user:
        await message.answer(f"👤 *ID:* `{user[0]}`\n⭐ *Points:* {user[2]}\n📈 *Refs:* {user[1]}", parse_mode="Markdown")

@dp.message(F.text == "🔗 Refer & Earn")
async def refer_handler(message: types.Message):
    me = await bot.get_me()
    link = f"https://t.me/{me.username}?start=ref_{message.from_user.id}"
    await message.answer(f"🎁 *Referral System*\n\nPer referral: 1 Point\n\nYour Link: `{link}`", parse_mode="Markdown")

@dp.message(F.text == "🔍 Check Data")
async def check_data_handler(message: types.Message, state: FSMContext):
    user = get_user(message.from_user.id)
    if message.from_user.id != ADMIN_ID:
        if user and user[2] < 5:
            await message.answer(f"🔒 *Locked!* You need 5 points. Your points: {user[2]}")
            return
    await message.answer("🔢 Enter Phone Number or CNIC:")
    await state.set_state(SearchState.waiting_for_query)

@dp.message(SearchState.waiting_for_query)
async def process_search(message: types.Message, state: FSMContext):
    query = message.text.strip().replace("-", "")
    await state.clear()
    msg = await message.answer("⏳ *Searching Database...*", parse_mode="Markdown")
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.get(f"{API_URL}? number={query}", timeout=25.0)
            data = resp.json()
            
            # Updated logic for new API response format
            if data.get("success") and data.get("data"):
                records_count = data["data"].get("records_count", 0)
                records = data["data"].get("records", [])
                search_type = data["data"].get("search_type", "unknown")
                queried_number = data["data"].get("queried_number", query)
                
                if records_count > 0 and records:
                    res = f"✅ *Results for:* `{queried_number}`\n"
                    res += f"🔍 *Search Type:* `{search_type}`\n"
                    res += f"📊 *Total Records:* {records_count}\n"
                    
                    # Add credit info if exists
                    if data.get("credit"):
                        res += f"💳 *Credit:* `{data['credit']}`\n"
                    
                    # Add timestamp if exists
                    if data.get("timestamp"):
                        from datetime import datetime
                        dt = datetime.fromtimestamp(data['timestamp'])
                        res += f"🕐 *Time:* `{dt.strftime('%Y-%m-%d %H:%M:%S')}`\n"
                    
                    res += "\n" + "─" * 30 + "\n\n"
                    
                    for i, r in enumerate(records, 1):
                        res += f"📌 *Record #{i}*\n"
                        res += f"👤 *Full Name:* `{r.get('full_name', 'N/A')}`\n"
                        res += f"📞 *Phone:* `{r.get('phone', 'N/A')}`\n"
                        res += f"🆔 *CNIC:* `{r.get('cnic', 'N/A')}`\n"
                        res += f"📍 *Address:* `{r.get('address', 'N/A')}`\n"
                        if i < len(records):
                            res += "⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯\n\n"
                    
                    await msg.edit_text(res, parse_mode="Markdown")
                else:
                    await msg.edit_text("❌ No records found.")
            else:
                await msg.edit_text("❌ No data found or invalid response format.")
        except Exception as e:
            logging.error(f"API Error: {e}")
            await msg.edit_text("⚠️ API Connection Error or Invalid Response.")

@dp.message(F.text == "👨‍✈️ Admin Panel")
async def admin_panel_handler(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    await message.answer("🛠 *Admin Panel*\n\n📊 `/stats` - Stats\n📢 `/broadcast` - Broadcast\n➕ `/addpoints [ID] [Amt]` - Points", parse_mode="Markdown")

@dp.message(Command("broadcast"))
async def broadcast_cmd(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await message.answer("📝 Send message/photo for broadcast:")
    await state.set_state(AdminState.waiting_for_broadcast)

@dp.message(AdminState.waiting_for_broadcast)
async def start_broadcasting(message: types.Message, state: FSMContext):
    await state.clear()
    users = get_all_users()
    count = 0
    prog = await message.answer(f"⏳ Sending to {len(users)}...")
    for user_id in users:
        try:
            await message.copy_to(chat_id=user_id)
            count += 1
            await asyncio.sleep(0.05)
        except: pass
    await prog.edit_text(f"✅ *Finished!*\nSent to: {count} users.")

@dp.message(Command("stats"))
async def admin_stats(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    users = get_all_users()
    await message.answer(f"📊 *Total Users:* {len(users)}")

@dp.message(Command("addpoints"))
async def add_points_cmd(message: types.Message, command: CommandObject):
    if message.from_user.id != ADMIN_ID: return
    try:
        uid, amt = command.args.split()
        update_points(int(uid), int(amt))
        await message.answer(f"✅ Added {amt} points to {uid}")
    except: pass

async def main():
    init_db()
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except: pass