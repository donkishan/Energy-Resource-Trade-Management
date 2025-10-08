import time
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from app import build_index  # Ensure this does NOT import anything from file_watcher.py

class ChangeHandler(FileSystemEventHandler):
    def on_any_event(self, event):
        if event.src_path.endswith(('.py', '.jsx', '.sql')):
            print(f"[Watcher] Change detected in: {event.src_path}")
            build_index()

def watch_code_changes():
    observer = Observer()
    observer.schedule(ChangeHandler(), path="./", recursive=True)
    observer.start()
    print("[Watcher] Watching for code changes...")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()
