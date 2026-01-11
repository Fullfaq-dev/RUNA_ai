import asyncio
from tortoise import Tortoise
from apps.api.src.config.tortoise import TORTOISE_ORM
from apps.api.src.domain.models import User

async def main():
    await Tortoise.init(config=TORTOISE_ORM)
    count = await User.all().count()
    print(f'Total users: {count}')
    await Tortoise.close_connections()

if __name__ == "__main__":
    asyncio.run(main())