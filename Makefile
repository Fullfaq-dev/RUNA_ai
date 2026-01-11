# Simple dev shortcuts for Telegram bot via docker compose

.DEFAULT_GOAL := help

COMPOSE := docker compose -f docker-compose.dev.yml

.PHONY: help
help:
	@echo "Available targets:"
	@echo "  bot.build     - Build bot image"
	@echo "  bot.up        - Start redis and bot in background"
	@echo "  bot.logs      - Tail bot logs"
	@echo "  bot.ps        - Show compose services status"
	@echo "  bot.down      - Stop and remove services"

.PHONY: bot.build
bot.build:
	$(COMPOSE) build bot

.PHONY: bot.up
bot.up:
	$(COMPOSE) up -d redis bot

.PHONY: bot.logs
bot.logs:
	$(COMPOSE) logs -f bot

.PHONY: bot.ps
bot.ps:
	$(COMPOSE) ps

.PHONY: bot.down
bot.down:
	$(COMPOSE) down
