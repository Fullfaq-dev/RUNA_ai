import asyncio
import aiohttp
import os
import sys
os.environ["JWT_SECRET"] = "development-jwt-secret-change-in-production"
from tortoise import Tortoise
from apps.api.src.domain.models import User
from apps.api.src.config.tortoise import TORTOISE_ORM
from apps.api.src.routes.security import create_jwt

# Add project root to path
sys.path.append(os.getcwd())

async def init_db():
    await Tortoise.init(config=TORTOISE_ORM)
    await Tortoise.generate_schemas()

async def test_balance_check():
    await init_db()
    
    # Create test user
    tg_id = 123456789
    user = await User.get_or_none(tg_id=tg_id)
    if user:
        await user.delete()
        
    user = await User.create(
        tg_id=tg_id,
        username="test_balance_user",
        balance_tokens=0  # 0 balance
    )
    
    # Generate token
    token = create_jwt(str(user.id))
    
    async with aiohttp.ClientSession() as session:
        # 1. Test with 0 balance
        print(f"\n--- Testing with 0 balance (User ID: {user.id}) ---")
        url = "http://localhost:8000/api/miniapp/video/generate"
        headers = {"Authorization": f"Bearer {token}"}
        payload = {
            "prompt": "test video",
            "model_id": "veo-3",
            "mode": "txt2video",
            "settings": {"duration": "5s"},
            "session_id": "test-session"
        }
        
        async with session.post(url, json=payload, headers=headers) as resp:
            print(f"Status: {resp.status}")
            text = await resp.text()
            print(f"Response: {text}")
            
            if resp.status == 402:
                print("✅ Correctly rejected due to insufficient funds")
            else:
                print("❌ Failed: Should have been rejected")

        # 2. Test with sufficient balance
        print(f"\n--- Testing with sufficient balance ---")
        # Add funds (e.g. 100 RUB = 10000 cents)
        user.balance_tokens = 10000
        await user.save()
        print(f"Added 100 RUB to balance. Current: {user.balance_tokens} cents")
        
        async with session.post(url, json=payload, headers=headers) as resp:
            print(f"Status: {resp.status}")
            text = await resp.text()
            print(f"Response: {text}")
            
            if resp.status == 200:
                print("✅ Correctly accepted")
                
                # Verify deduction
                await user.refresh_from_db()
                print(f"New balance: {user.balance_tokens} cents")
                if user.balance_tokens < 10000:
                    print(f"✅ Balance deducted. Cost: {10000 - user.balance_tokens} cents")
                else:
                    print("❌ Failed: Balance not deducted")
            else:
                print(f"❌ Failed: Should have been accepted. Status: {resp.status}")

    # Cleanup
    await user.delete()
    await Tortoise.close_connections()

if __name__ == "__main__":
    asyncio.run(test_balance_check())
