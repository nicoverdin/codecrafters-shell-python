import sys
from collections.abc import Callable
import shutil
import subprocess
import os


Builtin = Callable[[list[str]], bool]
BUILTINS = {"exit", "echo", "type", "pwd", "cd"}
HOME = os.getenv("HOME")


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


def pwd_command(_: list[str]) -> bool:
    print(os.getcwd())
    return True


def change_directory(arguments: list[str]) -> bool:
    directory = arguments[0]
    if directory == "~":
        directory = HOME

    try:
        os.chdir(str(directory))
        
    except:
        print(f"cd: {directory}: No such file or directory")
    
    return True


COMMANDS: dict[str, Builtin] = {
    "echo": echo,
    "exit": exit_shell,
    "type": type_command,
    "pwd": pwd_command,
    "cd": change_directory,
}


def run_command(line: str) -> bool:
    parts = line.split()
    
    if not parts:
        return True
    
    command, *arguments = parts
    if builtin := COMMANDS.get(command):
        return builtin(arguments)
    
    elif shutil.which(command):
        subprocess.run(parts)
        return True
    
    print(f"{command}: command not found")

    return True


def main() -> None:
    while(True):
        sys.stdout.write("$ ")
        sys.stdout.flush()
        
        line = sys.stdin.readline()
        
        if not line:
            break
        
        if not run_command(line):
            break
            

if __name__ == "__main__":
    main()
