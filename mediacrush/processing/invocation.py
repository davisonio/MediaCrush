from mediacrush.config import _cfgi

import os
import shlex
import threading
import subprocess

class Invocation(object):
    crashed = False
    exited = False
    stdout = None
    process = None
    args = []

    def __init__(self, command):
        self.command = command

    def __call__(self, *args, **kw):
        self.args = shlex.split(self.command.format(*args, **kw))
        return self

    def _target(self):
        try:
            self.process = subprocess.Popen(
                self.args,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            self.stdout = self.process.communicate()
        except:
            self.crashed = True
            return

    def run(self, timeout=_cfgi("max_processing_time")):
        if not self.args:
            self.args = shlex.split(self.command)

        thread = threading.Thread(target=self._target)
        thread.start()
        thread.join(timeout)

        if thread.is_alive():
            print("Terminating process")
            if self.process is not None:
                self.process.terminate()
            thread.join()
            self.exited = True

        self.returncode = self.process.returncode if self.process is not None else 1
