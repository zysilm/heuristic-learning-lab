from threading import Thread
from .server import serve


if __name__ == "__main__":
    # Optional legacy viewer. The main dashboard needs no simulation libraries.
    try:
        from projects.hand.evaluation.web import serve as hand_viewer
    except ImportError:
        pass
    else:
        Thread(target=hand_viewer, args=(8766,), daemon=True).start()
    serve()
