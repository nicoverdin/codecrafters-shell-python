import os
import sys
import shutil
from collections.abc import Callable

from app.state import BUILTINS, COMPLETION_RULES, BACKGROUND_JOBS, HOME, HISTORY, HISTORY_SYNC_INDEX, VARIABLES


Builtin = Callable[[list[str]], bool]


def echo(arguments: list[str]) -> bool:
    print(" ".join(arguments))
    return True


def exit_shell(_:list[str]) -> bool:
    return False


def type_command(arguments: list[str]) -> bool:
    if not arguments:
        print("type: missing argument")
        return True
    
    command = arguments[0]
    if command in BUILTINS:
        print(f"{command} is a shell builtin")
    elif executable := shutil.which(command):
        print(f"{command} is {executable}")
    else:
        print(f"{command}: not found")
    return True


def print_working_directory(_: list[str]) -> bool:
    print(os.getcwd())
    return True


def change_directory(arguments: list[str]) -> bool:
    directory = arguments[0] if arguments else HOME
    if directory == "~":
        directory = HOME

    try:
        os.chdir(str(directory))
    except:
        print(f"cd: {directory}: No such file or directory")
    return True


def complete_command(arguments: list[str]) -> bool:    
    if not arguments or (len(arguments) == 1 and arguments[0] == "-p"):
        for cmd in sorted(COMPLETION_RULES.keys()):
            print(f"complete {COMPLETION_RULES[cmd]} {cmd}")
        return True
    
    if arguments[0] == "-p" and len(arguments) == 2:
        cmd = arguments[1]
        if cmd in COMPLETION_RULES:
            print(f"complete {COMPLETION_RULES[cmd]} {cmd}")
        else:
            print(f"bash: complete: {cmd}: no completion specification", file=sys.stderr)
        return True
    
    command = arguments[-1]
    if "-C" in arguments:
        rule_parts = [arg if arg.startswith("-") else f"'{arg}'" for arg in arguments[:-1]]
        COMPLETION_RULES[command] = " ".join(rule_parts)
    elif "-r" in arguments:
        if command in COMPLETION_RULES:
            del COMPLETION_RULES[command]
            
    return True


def jobs_builtin(arguments: list[str]) -> bool:
    if not BACKGROUND_JOBS:
        return True
    
    job_ids = list(BACKGROUND_JOBS.keys())
    
    for job_id, process in BACKGROUND_JOBS.items():
        if job_id == job_ids[-1]:
            marker = "+"
        elif len(job_ids) >= 2 and job_id == job_ids[-2]:
            marker = "-"
        else:
            marker = " "

        original_cmd = " ".join(process.args) if isinstance(process.args, list) else process.args

        if process.poll() is not None:
            print(f"[{job_id}]{marker}  Done                    {original_cmd}")
        else:
            print(f"[{job_id}]{marker}  Running                 {original_cmd} &")

    for job_id in list(BACKGROUND_JOBS.keys()):
        if BACKGROUND_JOBS[job_id].poll() is not None:
            del BACKGROUND_JOBS[job_id]
    
    return True


def history_builtin(arguments: list[str]) -> bool:
    global HISTORY_SYNC_INDEX

    if not HISTORY:
        return True
    
    if arguments and ("-r" in arguments or"-w" in arguments or "-a" in arguments):
        path_to_history_file = arguments[-1]
        if "-r" in arguments:
            with open(path_to_history_file, 'r', encoding="utf-8") as f:
                while True:
                    line = f.readline()
                    if line == "" or not line.strip():
                        break
                    HISTORY.append(line.strip())
            
        elif "-w" in arguments:
            with open(path_to_history_file, 'w', encoding="utf-8") as f:
                for line in HISTORY:
                    f.write(f"{line}\n")

            HISTORY_SYNC_INDEX = len(HISTORY)

        elif "-a" in arguments:
            with open(path_to_history_file, 'a', encoding="utf-8") as f:
                for line in HISTORY[HISTORY_SYNC_INDEX:]:
                    f.write(f"{line}\n")
            
            HISTORY_SYNC_INDEX = len(HISTORY)

        return True
        
    n = len(HISTORY)

    if arguments:
        try:
            n = int(arguments[0])
        except ValueError:
            print(f"bash: history: {arguments[0]}: numeric argument required", file=sys.stderr)
            return True
    
    start_index = max(0, len(HISTORY) - n)

    for i, line in enumerate(HISTORY[start_index:], start=start_index + 1):
        print(f"{i:>5}  {line}")
    
    return True


def valid_variable(variable: str) -> bool:
    if not variable[0].isalpha() and not variable[0] == '_':
        return False
    
    for ch in variable:
        if not ch.isalnum() and not ch == '_':
            return False
    
    return True


def declare_builtin(arguments: list[str]) -> bool:
    if not arguments:
        return True
    
    if arguments[0] == "-p" and len(arguments) == 2:
        variable = arguments[-1]
        if variable not in VARIABLES.keys():
            print(f"declare: {variable}: not found")
            return True

        print(f"declare -- {variable}=\"{VARIABLES[variable]}\"")
        return True
    
    if len(arguments) == 1 and '=' in arguments[0]:
        variable, value = arguments[0].split("=")
        if not valid_variable(variable):
            print(f"declare: `{arguments[0]}': not a valid identifier")
            return True

        VARIABLES[variable] = value
        return True


# Exportamos el diccionario para que el executor lo use
COMMANDS: dict[str, Builtin] = {
    "echo": echo,
    "exit": exit_shell,
    "type": type_command,
    "pwd": print_working_directory,
    "cd": change_directory,
    "complete": complete_command,
    "jobs": jobs_builtin,
    "history": history_builtin,
    "declare": declare_builtin,
}