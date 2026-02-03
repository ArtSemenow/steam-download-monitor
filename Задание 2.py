import os
import time
import winreg
import json
import re
from datetime import datetime

class SteamDownloadMonitor:
    def __init__(self):
        self.steam_path = self._get_steam_path()
        self.download_log_path = os.path.join(self.steam_path, "logs", "content_log.txt")
        self.app_info = self._load_app_info()
        
    def _get_steam_path(self):
        """Получаем путь к Steam из реестра"""
        try:
            # Пытаемся получить путь из реестра
            reg_key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, 
                                   r"Software\Valve\Steam")
            steam_path, _ = winreg.QueryValueEx(reg_key, "SteamPath")
            winreg.CloseKey(reg_key)
            return steam_path
        except Exception as e:
            print(f"Ошибка при чтении реестра: {e}")
            # Альтернативный путь (если реестр недоступен)
            default_paths = [
                r"C:\Program Files (x86)\Steam",
                r"C:\Program Files\Steam",
                os.path.expanduser(r"~\Steam")
            ]
            for path in default_paths:
                if os.path.exists(path):
                    return path
            raise Exception("Не удалось найти папку Steam")

    def _load_app_info(self):
        """Загружаем информацию о приложениях (играх)"""
        app_info_path = os.path.join(self.steam_path, "appcache", "appinfo.vdf")
        
        return {}

    def get_current_download(self, log_lines):
        """Анализируем логи и получаем текущую загрузку"""
        download_info = {
            'app_id': None,
            'game_name': 'Неизвестная игра',
            'status': 'Нет активных загрузок',
            'speed': 0,
            'progress': 0,
            'bytes_downloaded': 0,
            'bytes_total': 0
        }
        
        # Читаем логи с конца (самые свежие записи)
        for line in reversed(log_lines[-100:]):  # Последние 100 строк
            # Ищем информацию о загрузке
            if "Downloading" in line or "download" in line.lower():
                # Пытаемся извлечь AppID и название
                app_match = re.search(r'appID=(\d+)', line)
                if app_match:
                    download_info['app_id'] = app_match.group(1)
                    
                # Ищем скорость загрузки
                speed_match = re.search(r'(\d+\.?\d*)\s*([KM]?B)/sec', line)
                if speed_match:
                    speed = float(speed_match.group(1))
                    unit = speed_match.group(2)
                    # Конвертируем в KB/sec для единообразия
                    if unit == 'MB':
                        speed *= 1024
                    elif unit == 'B':
                        speed /= 1024
                    download_info['speed'] = speed
                    download_info['status'] = 'Загружается'
                    
                # Ищем прогресс
                progress_match = re.search(r'(\d+)\s*/\s*(\d+)\s*([KM]?B)', line)
                if progress_match:
                    downloaded = float(progress_match.group(1))
                    total = float(progress_match.group(2))
                    unit = progress_match.group(3)
                    
                    # Конвертируем в байты
                    if unit == 'MB':
                        downloaded *= 1024 * 1024
                        total *= 1024 * 1024
                    elif unit == 'KB':
                        downloaded *= 1024
                        total *= 1024
                    
                    download_info['bytes_downloaded'] = downloaded
                    download_info['bytes_total'] = total
                    if total > 0:
                        download_info['progress'] = (downloaded / total) * 100
                        
                # Ищем паузу
                if 'paused' in line.lower() or 'приостановлено' in line.lower():
                    download_info['status'] = 'На паузе'
                    
                # Пытаемся получить название игры
                name_match = re.search(r'"([^"]+)"\s*\(AppID', line)
                if name_match:
                    download_info['game_name'] = name_match.group(1)
                    
        return download_info

    def format_speed(self, speed_kb):
        """Форматируем скорость для читаемого вывода"""
        if speed_kb >= 1024:
            return f"{speed_kb/1024:.2f} MB/s"
        else:
            return f"{speed_kb:.2f} KB/s"

    def monitor_downloads(self, duration_minutes=5, interval_seconds=60):
        """Основная функция мониторинга"""
        print("=" * 60)
        print("Монитор загрузок Steam")
        print(f"Папка Steam: {self.steam_path}")
        print(f"Лог загрузок: {self.download_log_path}")
        print("=" * 60)
        
        start_time = time.time()
        end_time = start_time + (duration_minutes * 60)
        
        try:
            with open(self.download_log_path, 'r', encoding='utf-8', errors='ignore') as f:
                log_lines = f.readlines()
        except Exception as e:
            print(f"Ошибка при чтении лог-файла: {e}")
            return
            
        iteration = 1
        
        while time.time() < end_time:
            print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Проверка #{iteration}")
            
            # Получаем актуальную информацию о загрузке
            download_info = self.get_current_download(log_lines)
            
            # Выводим информацию
            print(f"Игра: {download_info['game_name']}")
            print(f"Статус: {download_info['status']}")
            
            if download_info['status'] == 'Загружается':
                print(f"Скорость: {self.format_speed(download_info['speed'])}")
                print(f"Прогресс: {download_info['progress']:.1f}%")
                if download_info['bytes_total'] > 0:
                    downloaded_mb = download_info['bytes_downloaded'] / (1024 * 1024)
                    total_mb = download_info['bytes_total'] / (1024 * 1024)
                    print(f"Загружено: {downloaded_mb:.1f} MB / {total_mb:.1f} MB")
            elif download_info['status'] == 'На паузе':
                print("⚠ Загрузка приостановлена")
            
            # Ждем перед следующей проверкой
            if iteration * interval_seconds < duration_minutes * 60:
                time.sleep(interval_seconds)
            iteration += 1
            
            # Обновляем логи для следующей итерации
            try:
                with open(self.download_log_path, 'r', encoding='utf-8', errors='ignore') as f:
                    log_lines = f.readlines()
            except:
                pass
        
        print("\n" + "=" * 60)
        print(f"Мониторинг завершен ({duration_minutes} минут)")
        print("=" * 60)

def main():
    """Основная функция запуска"""
    print("Запуск монитора загрузок Steam...")
    
    try:
        monitor = SteamDownloadMonitor()
        # Мониторим 5 минут с интервалом 60 секунд
        monitor.monitor_downloads(duration_minutes=5, interval_seconds=60)
    except Exception as e:
        print(f"Критическая ошибка: {e}")
        input("Нажмите Enter для выхода...")

if __name__ == "__main__":
    main()