from mediacrush.paths import file_storage
from mediacrush.objects import File, FailedFile, Album
from mediacrush.celery import app, get_task_logger
from mediacrush.processing import processor_table, detect
from mediacrush.processing.processor import (
    ProcessingException,
    TimeoutException,
    UnrecognisedFormatException,
)
from mediacrush.fileutils import compression_rate, delete_file

import json
import os
import time

from subprocess import call

logger = get_task_logger(__name__)


@app.task
def zip_album(h):
    a = Album.from_hash(h)
    paths = [file_storage(f.original) for f in a.items]
    zip_path = file_storage(h + ".zip")

    if os.path.exists(zip_path):
        return

    call(["zip", "-j", zip_path] + paths)

    a.metadata = json.dumps({"has_zip": True})
    a.save()


@app.task(bind=True, track_started=True)
def process_file(self, path, h, ignore_limit):
    task_id = getattr(self, "task_id", None)
    if task_id is None:
        task_id = getattr(getattr(self, "request", None), "id", None)

    t = time.time() + 2
    f = None
    while True:
        f = File.from_hash(h)
        if f or time.time() > t:
            break
        time.sleep(0.05)

    result = None
    try:
        result = detect(path)
        processor = result["type"] if result else "default"
    except Exception:
        logger.exception("Failed to detect media type for %s", h)
        processor = "default"

    if processor == "default":
        FailedFile(hash=h, status="unrecognised").save()
        if f:
            delete_file(f)
        if os.path.exists(path):
            os.unlink(path)
        return

    metadata = result["metadata"] if result else {}
    processor_state = result["processor_state"] if result else {}

    f.processor = processor
    if task_id:
        f.taskid = task_id
    setattr(f.flags, "nsfw", False)
    if result and result["flags"]:
        for flag, value in result["flags"].items():
            setattr(f.flags, flag, value)
    f.save()

    try:
        worker = processor_table.get(processor, processor_table["default"])(
            path,
            f,
            processor_state,
            ignore_limit,
        )
        worker.sync()

        f = File.from_hash(h)
        if not f:
            return

        if task_id:
            f.taskid = task_id
        f.compression = compression_rate(path, f)
        f.metadata = json.dumps(metadata)
        f.save()

        self.update_state(state="READY")

        worker.important = False
        try:
            worker.async_step()
        except Exception:
            logger.exception("Optional async processing step failed for %s", h)
    except (ProcessingException, TimeoutException, UnrecognisedFormatException) as exc:
        status_map = {
            ProcessingException: "error",
            TimeoutException: "timeout",
            UnrecognisedFormatException: "unrecognised",
        }
        FailedFile(hash=h, status=status_map[type(exc)]).save()
        current = File.from_hash(h)
        if current:
            delete_file(current)
        raise
    finally:
        if os.path.exists(path):
            os.unlink(path)
