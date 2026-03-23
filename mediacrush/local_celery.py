import logging
import threading
import traceback as traceback_module
import uuid


def get_task_logger(name):
    return logging.getLogger(name)


class LocalAsyncResult:
    def __init__(self, app, task_id):
        self.app = app
        self.id = task_id

    @property
    def status(self):
        return self.app._results.get(self.id, {}).get("status", "PENDING")

    @property
    def traceback(self):
        return self.app._results.get(self.id, {}).get("traceback")


class _TaskContext:
    def __init__(self, app, task_id):
        self.app = app
        self.task_id = task_id

    def update_state(self, state=None, traceback=None):
        self.app._set_result(self.task_id, status=state, traceback=traceback)


class LocalTask:
    def __init__(self, app, func, bind=False, track_started=False):
        self.app = app
        self.func = func
        self.bind = bind
        self.track_started = track_started
        self.id = f"{func.__module__}.{func.__name__}"

    def delay(self, *args, **kwargs):
        task_id = uuid.uuid4().hex
        self.app._set_result(task_id, status="PENDING", traceback=None)
        worker = threading.Thread(
            target=self._run,
            args=(task_id, args, kwargs),
            daemon=True,
        )
        worker.start()
        return LocalAsyncResult(self.app, task_id)

    def __call__(self, *args, **kwargs):
        if self.bind:
            return self.func(_TaskContext(self.app, None), *args, **kwargs)
        return self.func(*args, **kwargs)

    def _run(self, task_id, args, kwargs):
        context = _TaskContext(self.app, task_id)
        if self.track_started:
            self.app._set_result(task_id, status="STARTED", traceback=None)

        try:
            if self.bind:
                self.func(context, *args, **kwargs)
            else:
                self.func(*args, **kwargs)
        except Exception:
            self.app._set_result(
                task_id,
                status="FAILURE",
                traceback=traceback_module.format_exc(),
            )
            return

        if self.app._results.get(task_id, {}).get("status") != "FAILURE":
            self.app._set_result(task_id, status="SUCCESS", traceback=None)


class LocalCelery:
    def __init__(self, *args, **kwargs):
        self._results = {}
        self.conf = {}

    def task(self, *decorator_args, **options):
        if decorator_args and callable(decorator_args[0]):
            return LocalTask(self, decorator_args[0])

        def decorator(func):
            return LocalTask(
                self,
                func,
                bind=options.get("bind", False),
                track_started=options.get("track_started", False),
            )

        return decorator

    def _set_result(self, task_id, status=None, traceback=None):
        entry = self._results.setdefault(task_id, {})
        if status is not None:
            entry["status"] = status
        if traceback is not None or "traceback" not in entry:
            entry["traceback"] = traceback

    def AsyncResult(self, task_id):
        return LocalAsyncResult(self, task_id)
