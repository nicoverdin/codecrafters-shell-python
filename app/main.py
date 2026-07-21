import sys
from collections.abc import Callable
import shutil
import subprocess
import os
import tty
import termios
import io
from contextlib import redirect_stdout


Builtin = Callable[[list[str]], bool]
BUILTINS = {"exit", "echo", "type", "pwd", "cd", "complete", "jobs"}
COMPLETION_RULES = {}
BACKGROUND_JOBS = {}
HOME = os.getenv("HOME")
original_stdout = sys.stdout
original_stderr = sys.stderr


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


def get_completions(prefix: str) -> list[str]:
    matches = {cmd for cmd in BUILTINS if cmd.startswith(prefix)}
    
    path_env = os.environ.get("PATH", "")
    for path_dir in path_env.split(os.pathsep):
        if not os.path.isdir(path_dir):
            continue
        
        try:
            for filename in os.listdir(path_dir):
                if filename.startswith(prefix):
                    full_path = os.path.join(path_dir, filename)
                    
                    if os.path.isfile(full_path) and os.access(full_path, os.X_OK):
                        matches.add(filename)
        
        except PermissionError:
            pass
    
    return sorted(list(matches))


def get_file_completions(prefix: str) -> list[str]:
    dir_name, file_prefix = os.path.split(prefix)
    
    search_dir = dir_name if dir_name else "."
    
    try:
        matches = []
        for file in os.listdir(search_dir):
            if file.startswith(file_prefix):
                if dir_name:
                    matches.append(os.path.join(dir_name, file))
                else:
                    matches.append(file)
                    
        return sorted(matches)
        
    except (FileNotFoundError, PermissionError):
        return []


def read_line_with_autocomplete() -> str:
    old_settings = termios.tcgetattr(sys.stdin)
    buffer = []
    tab_pressed_once = False
    
    try:
        tty.setcbreak(sys.stdin.fileno())
        
        while True:
            char = sys.stdin.read(1)
            
            if char == '\n':
                sys.stdout.write('\n')
                sys.stdout.flush()
                break
            
            elif char == '\t':
                current_text = "".join(buffer)
                                
                if " " in buffer:
                    parts= current_text.split(" ")
                    base_cmd = parts[0]
                    prefix_to_complete = parts[-1]
                    
                    if base_cmd in COMPLETION_RULES:
                        rule = str(COMPLETION_RULES[base_cmd])
                        
                        if rule.startswith("-C"):
                            executable = rule.split(" ", 1)[1].strip("'")
                            os.environ["COMP_LINE"] = current_text
                            os.environ["COMP_POINT"] = str(len(current_text.encode("utf-8")))
                            
                            try:
                                result = subprocess.run(
                                    [executable, base_cmd, prefix_to_complete, parts[-2] if len(parts) > 1 else base_cmd],
                                    capture_output=True,
                                    text=True
                                )
                                
                                matches = result.stdout.splitlines()
                                
                                matches = [m for m in matches if m.startswith(prefix_to_complete)]
                            
                            except Exception:
                                matches = []
                        
                        else:
                            matches = []
                    
                    else:
                        matches = get_file_completions(prefix_to_complete)

                else:
                    prefix_to_complete = current_text
                    matches = get_completions(prefix_to_complete)
                
                if not matches:
                    sys.stdout.write('\a')
                    sys.stdout.flush()
                
                elif len(matches) == 1:
                    completion = matches[0][len(prefix_to_complete):]
                    
                    if " " in current_text and os.path.isdir(matches[0]):
                        completion += "/"
                    else:
                        completion += " "

                    buffer.extend(list(completion))
                    sys.stdout.write(completion)
                    sys.stdout.flush()
                    tab_pressed_once = False
                
                else:
                    common_prefix = os.path.commonprefix(matches)
                    
                    if len(common_prefix) > len(prefix_to_complete):
                        completion = common_prefix[len(prefix_to_complete):]
                        buffer.extend(list(completion))
                        sys.stdout.write(completion)
                        sys.stdout.write('\a')
                        sys.stdout.flush()
                        tab_pressed_once = False
                        
                    else:
                        if not tab_pressed_once:
                            sys.stdout.write('\a')
                            sys.stdout.flush()
                            tab_pressed_once = True
                        else:
                            sys.stdout.write('\n')
                            print("  ".join([match + "/" if os.path.isdir(match) else match for match in matches]))
                            sys.stdout.write("$ " + "".join(buffer))
                            sys.stdout.flush()
                            tab_pressed_once = False
            
            elif char == '\x7f':
                if buffer:
                    buffer.pop()
                    sys.stdout.write('\b \b')
                    sys.stdout.flush()
                
                tab_pressed_once = False
        
            else:
                buffer.append(char)
                sys.stdout.write(char)
                sys.stdout.flush()
        
    finally:
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)
    
    return "".join(buffer)


def clean_finished_jobs() -> None:
    global BACKGROUND_JOBS
    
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
            print(f"[{job_id}]{marker}  Done                    {' '.join(process.args) if isinstance(process.args, list) else proceso.args}")
            del BACKGROUND_JOBS[job_id]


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
    directory = arguments[0]
    if directory == "~":
        directory = HOME

    try:
        os.chdir(str(directory))
        
    except:
        print(f"cd: {directory}: No such file or directory")
    
    return True


def complete_command(arguments: list[str]) -> bool:
    command = arguments[-1]
    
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
    
    if "-C" in arguments:
        rule_parts = []
        for arg in arguments[:-1]:
            if arg.startswith("-"):
                rule_parts.append(arg)
            else:
                rule_parts.append(f"'{arg}'")
        
        rule = " ".join(rule_parts)
        
        COMPLETION_RULES[command] = rule
    
    elif "-r" in arguments:
        del COMPLETION_RULES[command]
        
    return True


def jobs_builtin(arguments: list[str]) -> bool:
    global BACKGROUND_JOBS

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


COMMANDS: dict[str, Builtin] = {
    "echo": echo,
    "exit": exit_shell,
    "type": type_command,
    "pwd": print_working_directory,
    "cd": change_directory,
    "complete": complete_command,
    "jobs": jobs_builtin,
}


def run_pipeline(cmd_1_parts: list[str], cmd_2_parts: list[str]) -> bool:
    base_cmd_1 = cmd_1_parts[0]
    base_cmd_2 = cmd_2_parts[0]
    
    left_is_builtin = base_cmd_1 in BUILTINS
    
    if left_is_builtin:
        _, *args_1 = cmd_1_parts
        memory_buffer = io.StringIO()
        
        with redirect_stdout(memory_buffer):
            builtin_1 = COMMANDS.get(base_cmd_1)
            if builtin_1:
                builtin_1(args_1)
                
        left_output = memory_buffer.getvalue()
    else:
        try:
            p1 = subprocess.Popen(cmd_1_parts, stdout=subprocess.PIPE)
        except FileNotFoundError as e:
            print(f"bash: command not found: {e.filename}", file=sys.stderr)
            return True

    right_is_builtin = base_cmd_2 in BUILTINS
    
    if right_is_builtin:
        if not left_is_builtin:
            p1.stdout.close()
            p1.wait()
            
        _, *args_2 = cmd_2_parts
        builtin_2 = COMMANDS.get(base_cmd_2)
        
        if builtin_2:
            builtin_2(args_2)
            
    else:
        try:
            if left_is_builtin:
                p2 = subprocess.Popen(cmd_2_parts, stdin=subprocess.PIPE, text=True)
                p2.communicate(input=left_output)
            else:
                p2 = subprocess.Popen(cmd_2_parts, stdin=p1.stdout)
                p1.stdout.close()
                p2.wait()
                
        except FileNotFoundError as e:
            print(f"bash: command not found: {e.filename}", file=sys.stderr)

    return True


def run_command(line: str) -> bool:
    parts = line.split()
    
    if not parts:
        return True
    
    output_file = None
    output_type = "std"
    mode = 'w'

    if ">" in parts:
        op_index = parts.index(">")
    elif "1>" in parts:
        op_index = parts.index("1>")
    elif ">>" in parts:
        op_index = parts.index(">>")
        mode = 'a'
    elif "1>>" in parts:
        op_index = parts.index("1>>")
        mode = 'a'
    elif "2>" in parts:
        op_index = parts.index("2>")
        output_type = "err"
    elif "2>>" in parts:
        op_index = parts.index("2>>")
        output_type = "err"
        mode = 'a'
    else:
        op_index = -1
    
    background_exec = False
    if "&" in parts[-1]:
        background_exec = True
        del parts[-1]
    
    if "|" in parts:
        op_index = parts.index("|")
        run_pipeline(parts[:op_index], parts[op_index + 1:])
        return True
    
    if op_index != -1:
        file_name = parts[op_index + 1]
        try:
            output_file = open(file_name, mode, encoding="utf-8")
            if output_type == "std":
                sys.stdout = output_file
            else:
                sys.stderr = output_file

            del parts[op_index:op_index + 2]
        except FileNotFoundError:
            print(f"bash: {file_name}: No such file or directory")
            return True
    
    command, *arguments = parts
    if builtin := COMMANDS.get(command):
        result = builtin(arguments)
    
    elif shutil.which(command):
        kwargs = {}
        if output_file:
            if output_type == "std":
                kwargs["stdout"] = output_file
            else:
                kwargs["stderr"] = output_file
        
        if background_exec:
            process = subprocess.Popen(parts, **kwargs)
            new_id = max(BACKGROUND_JOBS.keys(), default=0) + 1
            BACKGROUND_JOBS[new_id] = process
            
            print(f"[{new_id}] {process.pid}")
        else:
            subprocess.run(parts, **kwargs)

        result = True
    else:
        print(f"{command}: command not found")
        result = True

    if output_file:
        output_file.close()

    return result


def main() -> None:
    load_rc_file()
    
    while(True):
        clean_finished_jobs()
        sys.stdout = original_stdout
        sys.stderr = original_stderr
        sys.stdout.write("$ ")
        sys.stdout.flush()
        
        line = read_line_with_autocomplete()
        
        if not line:
            break
        
        if not run_command(line):
            break
            

if __name__ == "__main__":
    main()
