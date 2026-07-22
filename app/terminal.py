import sys
import os
import tty
import termios
import subprocess

from app.state import BUILTINS, COMPLETION_RULES, HISTORY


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
                matches.append(os.path.join(dir_name, file) if dir_name else file)
                    
        return sorted(matches)
        
    except (FileNotFoundError, PermissionError):
        return []


def resolve_matches(current_text: str) -> tuple[str, list[str]]:
    if " " not in current_text:
        return current_text, get_completions(current_text)
    
    parts = current_text.split(" ")
    base_cmd = parts[0]
    prefix_to_complete = parts[-1]
    
    if base_cmd not in COMPLETION_RULES:
        return prefix_to_complete, get_file_completions(prefix_to_complete)
    
    rule = str(COMPLETION_RULES[base_cmd])
    if not rule.startswith("-C"):
        return prefix_to_complete, []
    
    executable = rule.split(" ", 1)[1].strip("'")
    os.environ["COMP_LINE"] = current_text
    os.environ["COMP_POINT"] = str(len(current_text.encode("utf-8")))
    
    try:
        prev_word = parts[-2] if len(parts) > 1 else base_cmd
        result = subprocess.run(
            [executable, base_cmd, prefix_to_complete, prev_word],
            capture_output=True,
            text=True
        )

        matches = [m for m in result.stdout.splitlines() if m.startswith(prefix_to_complete)]
        
        return prefix_to_complete, matches
    
    except Exception:
        return prefix_to_complete, []


def handle_backspace(buffer: list[str]) -> None:
    if buffer:
        buffer.pop()
        sys.stdout.write('\b \b')
        sys.stdout.flush()


def handle_tab(buffer: list[str], tab_pressed_once: bool) -> bool:
    current_text = "".join(buffer)
    prefix_to_complete, matches = resolve_matches(current_text)
    
    if not matches:
        sys.stdout.write('\a')
        sys.stdout.flush()
        return False
    
    if len(matches) == 1:
        completion = matches[0][len(prefix_to_complete):]
        if " " in current_text and os.path.isdir(matches[0]):
            completion += "/"
        else:
            completion += " "
        
        buffer.extend(list(completion))
        sys.stdout.write(completion)
        sys.stdout.flush()
        return False
    
    common_prefix = os.path.commonprefix(matches)
    if len(common_prefix) > len(prefix_to_complete):
        completion = common_prefix[len(prefix_to_complete):]
        buffer.extend(list(completion))
        sys.stdout.write(completion + '\a')
        sys.stdout.flush()
        return False
    
    if not tab_pressed_once:
        sys.stdout.write('\a')
        sys.stdout.flush()
        return True
    
    else:
        sys.stdout.write('\n')
        print("  ".join([m + "/" if os.path.isdir(m) else m for m in matches]))
        sys.stdout.write("$ " + "".join(buffer))
        sys.stdout.flush()
        return False


def handle_up_arrow(history_index: int, current_draft: str, buffer: list[str]) -> tuple[bool, int, str]:
    if history_index > 0:
        if history_index == len(HISTORY):
            current_draft = "".join(buffer)
        
        history_index -= 1
        
        buffer.clear()
        buffer.extend(list(HISTORY[history_index]))
        
        return True, history_index, current_draft
    
    return False, history_index, current_draft


def handle_down_arrow(history_index: int, current_draft: str, buffer: list[str]) -> tuple[bool, int, str]:
    if history_index < len(HISTORY):
        history_index += 1
        
        buffer.clear()
        if history_index == len(HISTORY):
            buffer.extend(list(current_draft))
        else:
            buffer.extend(list(HISTORY[history_index]))
        
        return True, history_index, current_draft
    
    return False, history_index, current_draft


def handle_arrow(buffer: list[str], seq2: str, history_index: int, current_draft: str) -> tuple[int, str]:
    old_len = len(buffer)
    changed = False
    
    if seq2 == 'A':
        changed, history_index, current_draft = handle_up_arrow(history_index, current_draft, buffer)
            
    elif seq2 == 'B':
        changed, history_index, current_draft = handle_down_arrow(history_index, current_draft, buffer)
            
    if changed:
        sys.stdout.write('\b' * old_len + ' ' * old_len + '\b' * old_len)
        sys.stdout.write("".join(buffer))
        sys.stdout.flush()
    
    return history_index, current_draft


def read_line_with_autocomplete() -> str:
    old_settings = termios.tcgetattr(sys.stdin)
    buffer = []
    tab_pressed_once = False
    history_index = len(HISTORY)
    current_draft = ""
    
    try:
        tty.setcbreak(sys.stdin.fileno())
        
        while True:
            char = sys.stdin.read(1)
            
            if char == '\n':
                sys.stdout.write('\n')
                sys.stdout.flush()
                break
            
            elif char == '\t':
                tab_pressed_once = handle_tab(buffer, tab_pressed_once)
            
            elif char == '\x7f':
                handle_backspace(buffer)
                tab_pressed_once = False
            
            elif char == '\x1b':
                seq1 = sys.stdin.read(1)
                seq2 = sys.stdin.read(1)
                
                if seq1 == '[' and seq2 in ('A', 'B'):
                    history_index, current_draft = handle_arrow(buffer, seq2, history_index, current_draft)
                    tab_pressed_once = False
        
            else:
                buffer.append(char)
                sys.stdout.write(char)
                sys.stdout.flush()
                tab_pressed_once = False
        
    finally:
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)
    
    return "".join(buffer)
