import asyncio
from tortoise import Tortoise
from apps.api.src.config.tortoise import TORTOISE_ORM
from apps.api.src.domain.models import User

async def main():
    await Tortoise.init(config=TORTOISE_ORM)
    users = await User.all()
    print(f"{'ID':<36} | {'TG ID':<15} | {'Username':<20} | {'Nickname':<20} | {'Balance':<10}")
    print("-" * 110)
    for user in users:
        u_id = str(user.id)
        tg_id = str(user.tg_id)
        username = str(user.username) if user.username else "None"
        nickname = str(user.user_nickname) if user.user_nickname else "None"
        balance = str(user.balance_tokens)
        print(f"{u_id:<36} | {tg_id:<15} | {username:<20} | {nickname:<20} | {balance:<10}")
    await Tortoise.close_connections()

if __name__ == "__main__":
    asyncio.run(main())