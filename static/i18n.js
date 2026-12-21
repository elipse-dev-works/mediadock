const translations = {
  ru: {
    pageTitle: 'MediaDock — медиа под рукой', engine: 'ДВИЖОК', settings: 'Настройки', language: 'Язык', theme: 'Тема', system: 'Системная', dark: 'Тёмная', light: 'Светлая',
    heroEyebrow: 'ВСЁ, ЧТО ХОЧЕТСЯ СОХРАНИТЬ', heroLine1: 'Медиа —', heroLine1Em: 'ваши.', heroLine2: 'Качество —', heroLine2Em: 'на выбор.',
    heroText: 'Видео и аудио с YouTube, TikTok, Instagram и других сайтов. Вставьте ссылки — остальное сделает MediaDock.',
    linksLabel: 'ССЫЛКИ НА МЕДИА', onePerLine: '· по одной в строке', supportedSites: 'Поддерживаются сайты, доступные в yt-dlp', inspect: 'Посмотреть форматы ↗', inspecting: 'Получаем данные…',
    preview: 'ПРЕДПРОСМОТР', firstLink: 'ПЕРВАЯ ССЫЛКА', thumbnail: 'Превью медиа', playlist: 'ПЛЕЙЛИСТ',
    playlistDescription: 'Эта ссылка содержит плейлист. Выберите, какие ролики добавить в очередь. У каждого будет отдельный прогресс и отмена.',
    playlistUnavailable: 'YouTube не отдал список видео. Можно скачать текущее видео; попробуйте обновить yt-dlp для всего плейлиста.',
    currentVideo: 'Только это видео', firstVideos: 'Первые', videosSuffix: 'видео', wholePlaylist: 'Весь плейлист', firstCountAria: 'Количество первых видео',
    parameters: '01 / ПАРАМЕТРЫ', howSave: 'Как сохранить?', customize: 'Настройте загрузку под себя', modeAria: 'Режим загрузки',
    videoAudio: 'Видео + звук', oneMp4: 'В одном MP4 файле', videoOnly: 'Только видео', noAudioTrack: 'Без аудиодорожки', audioOnly: 'Только аудио', audioFormats: 'MP3, M4A или Opus',
    resolution: 'РАЗРЕШЕНИЕ', qualityAfterInspection: 'Список появится после проверки форматов этого видео.', qualityHint: 'Доступные разрешения этого видео. Выберите качество вручную.',
    qualityPlaylistHint: 'Для плейлиста это предел: каждый ролик получит доступное качество не выше выбранного.', chooseQuality: 'Выберите качество', noVideoFormats: 'Видеоформаты недоступны', inspectLinkFirst: 'Вставьте ссылку для проверки',
    format: 'ФОРМАТ', conversionQuality: 'КАЧЕСТВО КОНВЕРТАЦИИ', high: 'Высокое', medium: 'Среднее', lowFile: 'Небольшой файл', addQueue: 'Добавить в очередь',
    process: '02 / ПРОЦЕСС', downloadQueue: 'Очередь загрузок', autoProgress: 'Прогресс обновляется автоматически', emptyTitle: 'Пока здесь пусто', emptyText: 'Добавьте одну или несколько ссылок, и загрузки появятся здесь.',
    footer: 'Локально на вашем компьютере · Open source', controlPanel: 'ПАНЕЛЬ УПРАВЛЕНИЯ', settingsIntro: 'Управляйте файлами и скоростью загрузки.', close: 'Закрыть',
    downloadFolder: 'Папка для загрузок', folderHelp: 'Выберите папку или укажите полный путь на этом компьютере.', browse: 'Обзор…', speedLimit: 'Лимит скорости', speedHelp: 'МБ/с · 0 — без ограничений', simultaneous: 'Одновременные загрузки', simultaneousHelp: 'От 1 до 16 задач',
    cookiesTitle: 'Cookies для закрытого контента', cookiesMissing: 'Файл не загружен', cookiesReady: 'Файл подключён к загрузкам', upload: 'Загрузить', remove: 'Удалить', saveSettings: 'Сохранить настройки',
    browserSession: 'Сессия браузера', browserSessionHelp: 'Импорт локально сохраняет куки всех сайтов выбранного профиля. На Linux/macOS можно читать их напрямую. Сессия может истечь раньше 48 часов.', browserSelect: 'Браузер', browserAuto: 'Авто: самый свежий', browserMode: 'Как использовать куки', browserCache: 'Сохранить локальную копию', browserLive: 'Читать из браузера при каждой загрузке', importBrowser: 'Импортировать сессию из браузера', useLive: 'Использовать браузер напрямую', browserNone: 'Браузеры с куки не найдены.', browserImported: 'Сессия сохранена: {date}', browserDirectReady: 'Прямое чтение из браузера включено.', browserRetry: 'Повторить', cookieStale: 'Куки не обновлялись более 2 дней — рекомендуется обновить сессию.', cookieAuthWarning: 'Сайт отклонил сессию. Обновите куки браузера.', cookieCacheMissing: 'Файл сохранённых куки не найден. Импортируйте сессию снова.',
    dependencies: 'ЗАВИСИМОСТИ', downloadEngine: 'Движок загрузки', installed: 'Установлена', latestYtdlp: 'Последняя yt-dlp', install: 'Установить', updateCheck: 'Проверить обновления', checking: 'Проверяем…', installing: 'Устанавливаем…', reinstall: 'Переустановить', update: 'Обновить', ready: 'готов',
    unknownDuration: 'Длительность неизвестна', unknownAuthor: 'Автор неизвестен', formatsCount: '{count} форматов', videosCount: '{count} видео', listUnavailable: 'Список недоступен',
    errorRequest: 'Ошибка запроса', errorNoLink: 'Вставьте хотя бы одну ссылку.', errorSelectResolution: 'Выберите одно из доступных разрешений после проверки ссылки.', oldServer: 'Сервер на этом адресе работает со старой версией. Остановите старый процесс, запустите mediadock и откройте новый адрес из терминала.',
    queued: 'В очереди', starting: 'Подключение', downloading: 'Скачивание', processing: 'Обработка', retrying: 'Повторная попытка', pausing: 'Приостанавливаем', paused: 'Пауза', done: 'Готово', error: 'Ошибка', cancelled: 'Отменено', pause: 'Пауза', resume: 'Продолжить', retry: 'Повторить',
    audio: 'Аудио', conversion: 'конвертация', maximum: 'максимум', downloadFile: '↓ Скачать файл', downloadFileN: 'Скачать файл {number}', openFolder: 'Открыть папку', cancel: 'Отменить',
    seek: 'Перемотка видео', playPlayback: 'Воспроизвести', pausePlayback: 'Пауза', mute: 'Выключить звук', unmute: 'Включить звук', volume: 'Громкость', theaterMode: 'Широкий режим', defaultMode: 'Обычный режим',
    playInBackground: 'В фон', backgroundPlayer: 'Фоновый плеер', openPlayer: 'Открыть большой плеер', floatingPosition: 'Расположение фонового плеера', floatingPositionHelp: 'Где закрепить компактный плеер во время работы с сайтом.', bottomRight: 'Справа снизу', bottomLeft: 'Слева снизу', topRight: 'Справа сверху', topLeft: 'Слева сверху',
    mediaType: 'Тип', musicType: 'Музыка', videoSoundType: 'Видео и звук', videoType: 'Видео',
    folderSelected: 'Папка выбрана. Нажмите «Сохранить настройки», чтобы применить её.', settingsSaved: 'Настройки сохранены. Новые загрузки используют их сразу.', cookiesConnected: 'Файл cookies подключён.', cookiesRemoved: 'Файл cookies удалён.',
    engineYtdlp: 'Движок yt-dlp', converterFfmpeg: 'Конвертер ffmpeg', ytdlpDescription: 'yt-dlp получает обновления для работы с сайтами. Кнопка устанавливает свежий бинарник в папку bin/ проекта.', ffmpegDescription: 'ffmpeg объединяет видео со звуком и конвертирует аудио. Кнопка копирует готовый бинарник для вашей ОС в папку bin/ проекта.', noData: 'Нет данных', notInstalled: 'Не установлен',
    playlistGeneric: 'Плейлист', videoGeneric: 'Видео {number}', untitled: 'Без названия',
    downloads: 'Загрузки', history: 'История', yourLibrary: 'Сохранённые файлы', filterDownloads: 'Фильтр загрузок', allMedia: 'Все медиа', clearDownloads: 'Очистить загрузки', emptyHistory: 'История пока пуста', emptyHistoryText: 'Завершённые загрузки появятся здесь.', fileDeleted: 'Файл удалён · запись сохранена', deleteFile: 'Удалить файл', playHere: 'Смотреть здесь', nowPlaying: 'СЕЙЧАС ВОСПРОИЗВОДИТСЯ', musicPlayer: 'Музыкальный плеер', localAudio: 'ЛОКАЛЬНОЕ АУДИО', albumArt: 'Обложка альбома', upNext: 'ДАЛЬШЕ', autoNext: 'Автовоспроизведение', playbackList: 'Список воспроизведения', sameType: 'Тот же тип', allTypes: 'Все файлы', previous: 'Предыдущий', next: 'Следующий', fullscreen: 'На весь экран', exitFullscreen: 'Выйти из полного экрана', hideQueue: 'Скрыть список', showQueue: 'Показать список', filesCount: '{count} файлов', confirmDeleteOne: 'Удалить файлы этой загрузки с диска? Запись в истории останется.', confirmClear: 'Удалить {count} готовых загрузок ({size}) с диска? Записи в истории останутся.', storageWarning: 'Загрузки занимают {size} (больше 5 ГБ). Проверьте историю или очистите готовые файлы.', inspectFailed: 'Не удалось получить данные по ссылке. Проверьте интернет или обновите yt-dlp.', downloadFailed: 'Загрузка не удалась. Проверьте интернет или обновите yt-dlp.', showError: 'Показать ошибку', updateNow: 'ОБНОВИТЬ',
  },
  en: {
    pageTitle: 'MediaDock — media at your fingertips', engine: 'ENGINE', settings: 'Settings', language: 'Language', theme: 'Theme', system: 'System', dark: 'Dark', light: 'Light',
    heroEyebrow: 'SAVE WHAT YOU LOVE', heroLine1: 'Media —', heroLine1Em: 'yours.', heroLine2: 'Quality —', heroLine2Em: 'your choice.',
    heroText: 'Video and audio from YouTube, TikTok, Instagram, and other sites. Paste links and let MediaDock handle the rest.',
    linksLabel: 'MEDIA LINKS', onePerLine: '· one per line', supportedSites: 'Sites supported by yt-dlp', inspect: 'Check formats ↗', inspecting: 'Fetching details…',
    preview: 'PREVIEW', firstLink: 'FIRST LINK', thumbnail: 'Media thumbnail', playlist: 'PLAYLIST',
    playlistDescription: 'This link contains a playlist. Choose which videos to add. Each gets its own progress and cancel button.',
    playlistUnavailable: 'YouTube did not provide the video list. You can download the current video; try updating yt-dlp for the whole playlist.',
    currentVideo: 'Only this video', firstVideos: 'First', videosSuffix: 'videos', wholePlaylist: 'Entire playlist', firstCountAria: 'Number of first videos',
    parameters: '01 / OPTIONS', howSave: 'How should we save it?', customize: 'Choose your download settings', modeAria: 'Download mode',
    videoAudio: 'Video + audio', oneMp4: 'One MP4 file', videoOnly: 'Video only', noAudioTrack: 'No audio track', audioOnly: 'Audio only', audioFormats: 'MP3, M4A, or Opus',
    resolution: 'RESOLUTION', qualityAfterInspection: 'Available formats appear after inspecting a video.', qualityHint: 'Available resolutions for this video. Choose one manually.',
    qualityPlaylistHint: 'For a playlist, this is a maximum: each video uses an available resolution no higher than your choice.', chooseQuality: 'Choose quality', noVideoFormats: 'No video formats available', inspectLinkFirst: 'Paste a link to inspect',
    format: 'FORMAT', conversionQuality: 'CONVERSION QUALITY', high: 'High', medium: 'Medium', lowFile: 'Smaller file', addQueue: 'Add to queue',
    process: '02 / PROGRESS', downloadQueue: 'Download queue', autoProgress: 'Progress updates automatically', emptyTitle: 'Nothing here yet', emptyText: 'Add one or more links and your downloads will appear here.',
    footer: 'Local to your computer · Open source', controlPanel: 'CONTROL PANEL', settingsIntro: 'Manage your files and download speed.', close: 'Close',
    downloadFolder: 'Download folder', folderHelp: 'Select a folder or enter its full path on this computer.', browse: 'Browse…', speedLimit: 'Speed limit', speedHelp: 'MB/s · 0 means unlimited', simultaneous: 'Concurrent downloads', simultaneousHelp: '1 to 16 jobs',
    cookiesTitle: 'Cookies for restricted content', cookiesMissing: 'No file uploaded', cookiesReady: 'File enabled for downloads', upload: 'Upload', remove: 'Remove', saveSettings: 'Save settings',
    browserSession: 'Browser session', browserSessionHelp: 'Import saves cookies for all sites in the selected profile locally. Linux/macOS can read them directly. A session may expire before 48 hours.', browserSelect: 'Browser', browserAuto: 'Auto: most recently active', browserMode: 'How to use cookies', browserCache: 'Save a local copy', browserLive: 'Read from browser for each download', importBrowser: 'Import session from browser', useLive: 'Use browser directly', browserNone: 'No browsers with cookies found.', browserImported: 'Session saved: {date}', browserDirectReady: 'Direct browser access enabled.', browserRetry: 'Retry', cookieStale: 'Cookies have not been updated for over 2 days. Refresh the session.', cookieAuthWarning: 'The site rejected the session. Refresh browser cookies.', cookieCacheMissing: 'Saved cookies file is missing. Import the session again.',
    dependencies: 'DEPENDENCIES', downloadEngine: 'Download engine', installed: 'Installed', latestYtdlp: 'Latest yt-dlp', install: 'Install', updateCheck: 'Check for updates', checking: 'Checking…', installing: 'Installing…', reinstall: 'Reinstall', update: 'Update', ready: 'ready',
    unknownDuration: 'Duration unknown', unknownAuthor: 'Unknown creator', formatsCount: '{count} formats', videosCount: '{count} videos', listUnavailable: 'List unavailable',
    errorRequest: 'Request failed', errorNoLink: 'Paste at least one link.', errorSelectResolution: 'Choose one of the available resolutions after inspecting the link.', oldServer: 'An older server is running at this address. Stop it, run mediadock, and open the new address shown in the terminal.',
    queued: 'Queued', starting: 'Connecting', downloading: 'Downloading', processing: 'Processing', retrying: 'Retrying', pausing: 'Pausing', paused: 'Paused', done: 'Done', error: 'Error', cancelled: 'Cancelled', pause: 'Pause', resume: 'Resume', retry: 'Retry',
    audio: 'Audio', conversion: 'conversion', maximum: 'maximum', downloadFile: '↓ Download file', downloadFileN: 'Download file {number}', openFolder: 'Open folder', cancel: 'Cancel',
    seek: 'Seek video', playPlayback: 'Play', pausePlayback: 'Pause', mute: 'Mute', unmute: 'Unmute', volume: 'Volume', theaterMode: 'Theater mode', defaultMode: 'Default view',
    playInBackground: 'Play in background', backgroundPlayer: 'Background player', openPlayer: 'Open full player', floatingPosition: 'Background player position', floatingPositionHelp: 'Choose where the compact player stays while you browse.', bottomRight: 'Bottom right', bottomLeft: 'Bottom left', topRight: 'Top right', topLeft: 'Top left',
    mediaType: 'Type', musicType: 'Music', videoSoundType: 'Video & sound', videoType: 'Video',
    folderSelected: 'Folder selected. Click “Save settings” to apply it.', settingsSaved: 'Settings saved. New downloads will use them immediately.', cookiesConnected: 'Cookies file enabled.', cookiesRemoved: 'Cookies file removed.',
    engineYtdlp: 'yt-dlp engine', converterFfmpeg: 'ffmpeg converter', ytdlpDescription: 'yt-dlp receives updates to keep up with websites. This button installs the latest binary into the project’s bin/ folder.', ffmpegDescription: 'ffmpeg merges video and audio and converts audio. This button copies the binary for your OS into the project’s bin/ folder.', noData: 'No data', notInstalled: 'Not installed',
    playlistGeneric: 'Playlist', videoGeneric: 'Video {number}', untitled: 'Untitled',
    downloads: 'Downloads', history: 'History', yourLibrary: 'Saved files', filterDownloads: 'Filter downloads', allMedia: 'All media', clearDownloads: 'Clear downloads', emptyHistory: 'No history yet', emptyHistoryText: 'Completed downloads will appear here.', fileDeleted: 'File deleted · history kept', deleteFile: 'Delete file', playHere: 'Play here', nowPlaying: 'NOW PLAYING', musicPlayer: 'Music player', localAudio: 'LOCAL AUDIO', albumArt: 'Album cover', upNext: 'UP NEXT', autoNext: 'Autoplay next', playbackList: 'Playback list', sameType: 'Same type', allTypes: 'All files', previous: 'Previous', next: 'Next', fullscreen: 'Fullscreen', exitFullscreen: 'Exit fullscreen', hideQueue: 'Hide list', showQueue: 'Show list', filesCount: '{count} files', confirmDeleteOne: 'Delete this download’s files from disk? Its history entry will remain.', confirmClear: 'Delete {count} completed downloads ({size}) from disk? History entries will remain.', storageWarning: 'Downloads use {size} (over 5 GB). Review history or clear completed files.', inspectFailed: 'Could not load link details. Check your connection or update yt-dlp.', downloadFailed: 'Download failed. Check your connection or update yt-dlp.', showError: 'Show error', updateNow: 'UPDATE',
  },
};

function readPreference(key) { try { return localStorage.getItem(key); } catch (_) { return null; } }
function savePreference(key, value) { try { localStorage.setItem(key, value); } catch (_) { /* Preferences still work for this tab. */ } }
const storedLanguage = readPreference('mediadock.language');
let language = storedLanguage === 'ru' || storedLanguage === 'en' ? storedLanguage : (navigator.language.toLowerCase().startsWith('ru') ? 'ru' : 'en');
let themePreference = readPreference('mediadock.theme');
if (!['system', 'dark', 'light'].includes(themePreference)) themePreference = 'system';
const systemDark = matchMedia('(prefers-color-scheme: dark)');

function t(key, values = {}) {
  const template = translations[language][key] ?? translations.en[key] ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name) => String(values[name] ?? ''));
}
function translateServerText(value) {
  if (typeof value !== 'string') return value;
  if (language === 'ru') return value;
  const exact = {
    'Без названия': 'Untitled', 'Плейлист': 'Playlist',
    'В очереди': 'Queued', 'Подключение…': 'Connecting…', 'Скачивание…': 'Downloading…', 'Обработка файла…': 'Processing file…',
    'Готово': 'Done', 'Отменено': 'Cancelled', 'Удаляем аудиодорожку…': 'Removing audio track…',
    'Приостановлено': 'Paused', 'Приостанавливаем…': 'Pausing…', 'Продолжаем загрузку…': 'Resuming download…',
    'Загрузка приостановлена.': 'Download paused.', 'Повторное подключение…': 'Reconnecting…',
    'Восстановлено после перезапуска': 'Restored after restart',
    'Проверяем и собираем звук…': 'Checking and merging audio…', 'Перекодируем видеопоток для MP4…': 'Converting video for MP4…',
    'YouTube отклонил поток. Пробуем другой формат того же качества…': 'YouTube rejected this stream. Trying another format at the same resolution…',
    'YouTube не отдал список видео. Можно скачать текущее видео; попробуйте обновить yt-dlp для всего плейлиста.': t('playlistUnavailable'),
    'Введите корректную ссылку http или https.': 'Enter a valid http or https link.',
    'yt-dlp не установлен. Установите его в панели зависимостей.': 'yt-dlp is not installed. Install it from the dependencies panel.',
    'Не удалось получить сведения о медиа.': 'Could not retrieve media details.',
    'В плейлисте нет доступных видео.': 'The playlist has no available videos.',
    'Выберите, какую часть плейлиста скачать.': 'Choose which part of the playlist to download.',
    'Сначала получите и выберите доступное качество видео.': 'Inspect the video and choose an available resolution first.',
    'В ссылке нет отдельного текущего видео. Выберите первые видео или весь плейлист.': 'This link has no current video. Choose the first videos or the entire playlist.',
    'Не удалось получить список видео плейлиста.': 'Could not retrieve the playlist video list.',
    'Неизвестный режим загрузки.': 'Unknown download mode.',
    'Некорректное разрешение.': 'Invalid resolution.',
    'Некорректный формат аудио.': 'Invalid audio format.',
    'Некорректный номер видео в плейлисте.': 'Invalid playlist video number.',
    'Добавьте от 1 до 50 корректных ссылок http/https.': 'Add 1 to 50 valid http/https links.',
    'Очередь может содержать от 1 до 10000 видео с корректными ссылками.': 'The queue can contain 1 to 10000 videos with valid links.',
    'Для видео со звуком нужен ffmpeg.': 'ffmpeg is required for video with audio.',
    'Для удаления аудиодорожки нужен ffmpeg.': 'ffmpeg is required to remove the audio track.',
    'Для конвертации аудио нужен ffmpeg.': 'ffmpeg is required to convert audio.',
    'Скачанный файл не содержит одновременно видео и звук.': 'The downloaded file does not contain both video and audio.',
    'Готовый файл не содержит ожидаемые видео- и аудиопотоки.': 'The output file is missing the expected video or audio streams.',
    'Загрузка отменена.': 'Download cancelled.', 'Ошибка yt-dlp.': 'yt-dlp error.',
    'yt-dlp не сообщил путь готового файла.': 'yt-dlp did not report the output file path.',
    'YouTube отклонил оба доступных потока (HTTP 403). Обновите yt-dlp или выберите другое разрешение. Для некоторых роликов YouTube может требовать дополнительный доступ.': 'YouTube rejected both available streams (HTTP 403). Update yt-dlp or choose another resolution. Some videos require additional access.',
    'Файл не найден.': 'File not found.', 'Файл больше не существует.': 'The file no longer exists.',
    'Загрузка не найдена.': 'Download not found.', 'Нужен файл cookies.txt.': 'A cookies.txt file is required.',
    'Файл cookies слишком большой (максимум 2 МБ).': 'Cookies file is too large (maximum 2 MB).',
    'Неизвестная зависимость.': 'Unknown dependency.',
    'Дождитесь завершения активных загрузок перед обновлением.': 'Wait for active downloads to finish before updating.',
    'Лимит скорости должен быть от 0 до 10000 МБ/с.': 'Speed limit must be between 0 and 10000 MB/s.',
    'Количество загрузок должно быть от 1 до 16.': 'Concurrent downloads must be between 1 and 16.',
    'Файл cookies не найден.': 'Cookies file not found.',
    'Системное окно выбора папки недоступно. Введите путь вручную.': 'The system folder picker is unavailable. Enter the path manually.',
    'Выбранная папка больше не существует.': 'The selected folder no longer exists.',
    'Скачанный ffmpeg не запускается.': 'The downloaded ffmpeg binary does not run.',
    'Профиль браузера не найден. Обновите список браузеров.': 'Browser profile not found. Refresh the browser list.',
    'Для экспорта cookies нужен установленный yt-dlp.': 'yt-dlp is required to export cookies.',
    'В профиле браузера не найдены доступные cookies.': 'No usable cookies were found in this browser profile.',
    'Не удалось импортировать cookies из браузера. Проверьте доступ к профилю и повторите.': 'Could not import browser cookies. Check profile access and retry.',
    'На Windows используйте экспорт cookies в файл.': 'On Windows, export browser cookies to a file.',
    'Неизвестный режим cookies.': 'Unknown cookie mode.', 'Сначала выберите браузер.': 'Choose a browser first.',
  };
  if (exact[value]) return exact[value];
  return value.replace(/^Видео (\d+)$/, (_, n) => t('videoGeneric', {number: n}))
    .replace(/^Качество (\d+)p недоступно для «(.+)»\.$/, (_, n, title) => `Resolution ${n}p is unavailable for “${title}”.`)
    .replace(/^Не удалось открыть папку: /, 'Could not open folder: ')
    .replace(/^Не удалось открыть окно выбора папки: /, 'Could not open folder picker: ')
    .replace(/^Не удалось выбрать папку: /, 'Could not select folder: ')
    .replace(/^Скачанный yt-dlp не запускается: /, 'The downloaded yt-dlp binary does not run: ')
    .replace(/^Не удалось проверить готовый файл: /, 'Could not verify output file: ')
    .replace(/^Сеть недоступна\. Попытка (\d+) через (\d+) с…$/, (_, attempt, seconds) => `Network unavailable. Attempt ${attempt} in ${seconds}s…`)
    .replace(/^Закройте (Chrome|Edge|Brave|Opera|Firefox) на пару секунд и нажмите «Повторить»\. После сохранения файла браузер можно снова открыть\.$/, (_, browser) => `Close ${browser} for a few seconds and click “Retry”. You can reopen it after the file is saved.`)
    .replace(/^ffmpeg: /, 'ffmpeg: ');
}
function applyTheme() {
  const actual = themePreference === 'system' ? (systemDark.matches ? 'dark' : 'light') : themePreference;
  document.documentElement.dataset.theme = actual;
  document.querySelector('meta[name="theme-color"]').content = actual === 'dark' ? '#0b0e0c' : '#f3f6ef';
}
function applyLanguage() {
  document.documentElement.lang = language;
  document.title = t('pageTitle');
  document.querySelectorAll('[data-i18n]').forEach(element => { element.textContent = t(element.dataset.i18n); });
  document.querySelectorAll('[data-i18n-aria]').forEach(element => { element.setAttribute('aria-label', t(element.dataset.i18nAria)); });
  document.querySelectorAll('[data-i18n-alt]').forEach(element => { element.alt = t(element.dataset.i18nAlt); });
  document.querySelectorAll('[data-i18n-placeholder]').forEach(element => { element.placeholder = t(element.dataset.i18nPlaceholder); });
  document.dispatchEvent(new Event('mediadock:language'));
}
function setLanguage(value) {
  if (!translations[value]) return;
  language = value;
  savePreference('mediadock.language', value);
  applyLanguage();
}
function setTheme(value) {
  if (!['system', 'dark', 'light'].includes(value)) return;
  themePreference = value;
  savePreference('mediadock.theme', value);
  applyTheme();
}
systemDark.addEventListener('change', () => { if (themePreference === 'system') applyTheme(); });
applyTheme();
applyLanguage();
document.getElementById('languageSelect').value = language;
document.getElementById('themeSelect').value = themePreference;
document.getElementById('languageSelect').addEventListener('change', event => setLanguage(event.target.value));
document.getElementById('themeSelect').addEventListener('change', event => setTheme(event.target.value));
