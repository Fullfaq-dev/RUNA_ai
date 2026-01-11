from apps.api.src.config.video_models import calculate_video_price_cents

def test_seedance_calculation():
    model_id = "bytedance/seedance-1-pro-fast"
    # Assuming duration 4s based on 9.6 rubles total and 2.4 rub/sec rate
    # base=0.015, supplement=2, exchange=80 -> 2.4 rub/sec.
    # 9.6 / 2.4 = 4.0 seconds.
    settings = {"duration": 4, "resolution": "480p"} 
    
    price = calculate_video_price_cents(model_id, settings)
    print(f"Model: {model_id}")
    print(f"Settings: {settings}")
    print(f"Calculated Price (Cents): {price}")
    print(f"Calculated Price (Rubles): {price / 100}")

if __name__ == "__main__":
    test_seedance_calculation()