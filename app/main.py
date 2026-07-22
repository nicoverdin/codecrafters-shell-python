import os
import sys

from app.state import HOME, BACKGROUND_JOBS, HISTORY, original_stdout, original_stderr
from app.executor import run_command
from app.terminal import read_line_with_autocomplete


def load_rc_file() -> None:
    rc_path = os.path.join(HOME, ".myshellrc")
    if not os.path.exists(rc_path):
        return
    
    try:
        with open(rc_path, 'r', encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                run_command(line)
    except Exception as e:
        print(f"Error cargando {rc_path}: {e}", file=sys.stderr)


def load_history_file() -> None:
    if history_file := os.getenv("HISTFILE"):
        with open(history_file, 'r', encoding="utf-8") as f:
            while True:
                line = f.readline()
                if line == "" or not line.strip():
                    break
                HISTORY.append(line.strip())


def write_history_file() -> None:
    if history_file := os.getenv("HISTFILE"):
        with open(history_file, 'w', encoding="utf-8") as f:
            with open(path_to_history_file, 'w', encoding="utf-8") as f:
                for line in HISTORY:
                    f.write(f"{line}\n")


def clean_finished_jobs() -> None:
    job_ids = list(BACKGROUND_JOBS.keys())

    for job_id in list(BACKGROUND_JOBS.keys()):
        if job_id == job_ids[-1]:
            marker = "+"
        elif len(job_ids) >= 2 and job_id == job_ids[-2]:
            marker = "-"
        else:
            marker = " "

        process = BACKGROUND_JOBS[job_id]
        if process.poll() is not None:
            original_cmd = " ".join(process.args) if isinstance(process.args, list) else process.args
            print(f"[{job_id}]{marker}  Done                    {original_cmd}")
            del BACKGROUND_JOBS[job_id]


def main() -> None:
    load_rc_file()
    load_history_file()
    
    while True:
        clean_finished_jobs()
        sys.stdout = original_stdout
        sys.stderr = original_stderr
        sys.stdout.write("$ ")
        sys.stdout.flush()
        
        line = read_line_with_autocomplete()
        
        if not line:
            break
        
        if line.strip():
            HISTORY.append(line)

        if not run_command(line):
            break


if __name__ == "__main__":
    try:
        main()
    finally:
        write_history_file()
