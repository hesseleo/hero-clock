# Copyright (c) 2022 HeRo Developers
# Author: Leonhard Hesse
# Created: September 2022

from threading import Timer


class RepeatableTimer(Timer):
    def run(self):
        while not self.finished.wait(self.interval):
            self.function(*self.args, **self.kwargs)