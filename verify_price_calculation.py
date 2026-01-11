from apps.api.src.config.video_models import calculate_video_price_cents

def test_sora_enhanced_price():
    # Test case for sora-2-enhanced using 'seconds'
    settings = {
        "size": "720x1280",
        "seconds": "10"
    }
    
    # Base price is 8, supplement is 1. 
    # Price per second = 8 * 1 = 8.
    # Duration is 10.
    # Total price = 8 * 10 = 80 cents.
    
    price = calculate_video_price_cents("sora-2-enhanced", settings)
    print(f"Calculated price for sora-2-enhanced (10s): {price}")
    
    if price == 80:
        print("SUCCESS: Price calculation verified for 'seconds' parameter.")
    else:
        print(f"FAILURE: Expected 80, got {price}")

if __name__ == "__main__":
    test_sora_enhanced_price()