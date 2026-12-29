# Flying Company Simulator — события

В Settings → Secrets and variables → Actions → New repository secret добавьте секрет `NVIDIA_API_KEY`. Укажите новый ключ NVIDIA в поле Secret. Не записывайте его в файлы проекта.

Откройте Actions → FCS events → Run workflow и выберите основную ветку. После первого успешного запуска появится news.json. Ветка должна разрешать запись для GitHub Actions. В дальнейшем генератор запускается по расписанию раз в шесть часов. При сбое остаётся последняя корректная подборка.

Приложение читает только публичный news.json. Сервер не получает игровые данные.
