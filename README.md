# promo_factory

## Сайт-витрина (одна ссылка для профиля)

Статический сайт со всеми продуктами: главная — игры для детей, сверху
переключатели «Авторам» и «Свадьбы», три языка.

```bash
python3 promo_factory/make_hub.py                # пересобрать из resources.json
python3 -m http.server -d promo_factory/hub 8080 # посмотреть локально
```

Выкладка на Vercel и правила обновления — в `promo_factory/hub/README.md`.
