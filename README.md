# promo_factory

## Сайт-витрина (одна ссылка для профиля)

Статический сайт: главная — экран, разделённый пополам (детское направление
и инструменты для YouTube и Shorts). Клик по половине ведёт в раздел; внутри —
карточки продуктов, переключатель языка RU / UK / EN.

```bash
python3 promo_factory/make_hub.py                # пересобрать из resources.json
python3 -m http.server -d promo_factory/hub 8080 # посмотреть локально
```

Выкладка на Vercel и правила обновления — в `promo_factory/hub/README.md`.
