"""
Global holders for Bot and FSM Storage instances.
Populated in main.py at startup so handlers can access them
without passing through every call chain (e.g. cross-user notifications).
"""
from typing import Optional
from aiogram import Bot
from aiogram.fsm.storage.base import BaseStorage

bot: Optional[Bot] = None
storage: Optional[BaseStorage] = None
bot_id: Optional[int] = None
