from dataclasses import dataclass
import os

@dataclass
class Config:

    CALENDAR_PATH = os.path.expandvars("$calendar")

