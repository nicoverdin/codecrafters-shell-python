import os
import sys


HOME = os.getenv("HOME")
original_stdout = sys.stdout
original_stderr = sys.stderr

BUILTINS = {"exit", "echo", "type", "pwd", "cd", "complete", "jobs", "history", "declare"}
COMPLETION_RULES = {}
BACKGROUND_JOBS = {}
HISTORY = []
HISTORY_SYNC_INDEX = 0
VARIABLES = os.environ.copy()