price = 0.015
supplement = 2
exchange_rate = 80
duration = 4

price_per_second = price * supplement * exchange_rate
total_price = price_per_second * duration
cents = total_price * 100
cents_int = int(cents)
cents_round = int(round(cents))

print(f"Price per second: {price_per_second}")
print(f"Total price: {total_price}")
print(f"Cents float: {cents}")
print(f"Cents int: {cents_int}")
print(f"Cents round: {cents_round}")