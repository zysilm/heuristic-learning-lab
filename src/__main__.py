from threading import Thread
from .server import serve
from projects.hand.evaluation.web import serve as hand_viewer

if __name__ == "__main__":
    Thread(target=hand_viewer, args=(8766,), daemon=True).start()
    serve()
