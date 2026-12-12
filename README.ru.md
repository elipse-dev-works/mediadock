[English](README.md)

# MediaDock

**Локальный загрузчик медиа с WebUI и CLI на базе [yt-dlp](https://github.com/yt-dlp/yt-dlp) и [FFmpeg](https://ffmpeg.org/).**

![Демонстрация MediaDock](docs/demo.gif)

MediaDock помогает выбрать качество до загрузки и управлять очередью видео и аудио с YouTube, TikTok, Instagram, Twitch и других сайтов, поддерживаемых yt-dlp.

## Возможности

- Предпросмотр названия, обложки, длительности и доступных форматов; ручной выбор разрешения.
- Видео со звуком в MP4, видео без звука или аудио в MP3/M4A/Opus.
- Плейлисты и Mix: текущее видео, первые *N* роликов или весь список, с отдельной задачей для каждого.
- Параллельная очередь, пауза, продолжение, докачка, ограничение скорости и автоматические повторы при временном обрыве сети.
- Локальная установка yt-dlp и FFmpeg через WebUI и проверка обновлений yt-dlp.
- Импорт куки из Chrome, Edge, Brave, Opera и Firefox; кэш для Windows, прямое чтение на Linux/macOS, ручная загрузка `cookies.txt`.
- Русский и английский интерфейс, светлая и тёмная тема, автоматический выбор темы системы.
- Терминальная команда `mediadock --cli`.

## Скриншоты

| Тёмная тема | Светлая тема |
| --- | --- |
| ![Тёмная тема](docs/preview-dark.png) | ![Светлая тема](docs/preview-light.png) |

| Настройки | Зависимости |
| --- | --- |
| ![Настройки](docs/settings.png) | ![Зависимости](docs/dependencies.png) |

## Быстрый запуск

Нужны Python 3.11+ и Git.

**Linux/macOS:**

```bash
git clone https://github.com/elipse-dev-works/mediadock.git && cd mediadock
./start.sh
```

**Windows PowerShell:**

```powershell
git clone https://github.com/elipse-dev-works/mediadock.git; Set-Location mediadock
.\start.bat
```

После установки запускайте WebUI командой `mediadock`, а CLI — `mediadock --cli --help`. `config.json` создаётся автоматически при первом запуске; пример настроек — [config.example.json](config.example.json).

Куки браузера содержат данные входа со **всех сайтов выбранного профиля**. Файл `data/cookies.txt` хранится локально и исключён из Git. Сессия YouTube может перестать работать раньше предупреждения через 48 часов; при ошибке доступа импортируйте куки заново.

Проект распространяется по [лицензии MIT](LICENSE). Сохраняйте только те медиа, на которые у вас есть право.
