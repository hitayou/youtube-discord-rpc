# YouTube Discord Rich Presence (Python)

Показывает информацию о YouTube видео в Discord статусе: название, прогресс, длительность, обложка.

## 📸 Скриншоты

Ниже примеры того, как выглядит статус YouTube в Discord.

![YouTube Discord RPC — пример статуса](./screenshots/example.png)

## Быстрый запуск (Windows)

### Вариант 1: Готовый .exe (рекомендую)
1. Скачай последнюю версию `YouTube-Discord-RPC.exe`
2. Запусти — откроется окно с настройками
3. Нажми **Запустить**
4. Открой YouTube видео — статус появится в Discord

### Вариант 2: Из исходников (нужен Python 3.8+)
```bash
cd app
pip install -r requirements.txt
python main.py
```

### Вариант 3: Собрать свой .exe
```bash
cd app
pip install -r requirements.txt pyinstaller
pyinstaller --noconsole --onefile --icon="icon.ico" --add-data "icon.ico;." main.py
```
Готовый `.exe` будет в `dist/`.

## Установка расширения для браузера

Установка:
Скачать extension.zip.
Распаковать extension.zip в любую удобную вам папку.
Включить режим разработчика: Управление расширениями - Режим разработчика.
Пример: Microsoft Edge

<img width="334" height="1048" alt="Снимок экрана 2026-12-04 014938" src="https://github.com/user-attachments/assets/14d52938-0f2a-4106-9115-64b3c9bf7f99" />

Нажать на "Загрузить распакованное"
<img width="865" height="116" alt="Снимок экрана 2026-12-04 015056" src="https://github.com/user-attachments/assets/4a59f1e6-c0b4-452b-bc60-243ae2ffb565" />

И выбрать папку куда распаковали extension.zip.

Все! Запускаем YouTube-Discord-RPC.exe, заходим на любое видео на YouTube.com и теперь у вас в активностях показывается видео которое смотрите в реальном времени.

## Как это работает

```
YouTube (браузер) ←→ WebSocket (порт 8765) ←→ Python App ←→ Discord IPC
```

- **Расширение** считывает видео с YouTube (название, время, обложку)
- **Python приложение** получает данные и обновляет Discord Rich Presence

## Функции

- ✅ Название видео, автор, прогресс, длительность
- ✅ Обложка видео (maxresdefault.jpg)
- ✅ Автопереподключение к Discord
- ✅ Сворачивание в трей
- ✅ Автозапуск с Windows (опционально)

## Устранение проблем

| Проблема | Решение |
|----------|---------|
| "Discord не запущен" | Запусти Discord Desktop (не веб-версию) |
| "Connection closed" | Запусти Discord от имени администратора |
| Статус не обновляется | Обнови страницу YouTube после установки расширения |
| Порт 8765 занят | Закрой другие копии программы |
## Лицензия

MIT — делай что хочешь.
