import tkinter as tk
from tkinter import scrolledtext, Entry, Frame, Label, messagebox
import re
import os
import argparse
import json
import shutil


class VirtualFileSystem:
    def __init__(self, physical_path=None):
        self.root = {
            'name': '/',
            'type': 'directory',
            'content': {},
            'parent': None
        }
        self.current_dir = self.root
        self.physical_path = physical_path

        if physical_path and os.path.exists(physical_path):
            self.load_from_physical_path(physical_path)
        else:
            self.initialize_filesystem()
            if physical_path:
                self.save_to_physical_path(physical_path)

    def load_from_physical_path(self, physical_path):
        try:
            metadata_file = os.path.join(physical_path, '.vfs_metadata.json')
            if os.path.exists(metadata_file):
                with open(metadata_file, 'r', encoding='utf-8') as f:
                    metadata = json.load(f)
                    self.root = metadata
                    self.current_dir = self.root
        except Exception:
            self.initialize_filesystem()

    def save_to_physical_path(self, physical_path):
        try:
            if not os.path.exists(physical_path):
                os.makedirs(physical_path)

            for item in os.listdir(physical_path):
                item_path = os.path.join(physical_path, item)
                if os.path.isfile(item_path) and item != '.vfs_metadata.json':
                    os.remove(item_path)
                elif os.path.isdir(item_path):
                    shutil.rmtree(item_path)

            metadata_file = os.path.join(physical_path, '.vfs_metadata.json')
            with open(metadata_file, 'w', encoding='utf-8') as f:
                json.dump(self.root, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def save_on_exit(self):
        if self.physical_path:
            self.save_to_physical_path(self.physical_path)

    def initialize_filesystem(self):
        home_dir = self.create_directory('home', self.root)
        user_dir = self.create_directory('user', home_dir)

        self.create_file('file1.txt', user_dir, 'Содержимое file1.txt')
        self.create_file('file2.txt', user_dir, 'Содержимое file2.txt')
        self.create_file('file with spaces.txt', user_dir, 'Файл с пробелами в имени')

        docs_dir = self.create_directory('Documents', user_dir)
        self.create_file('document1.doc', docs_dir, 'Документ 1')
        self.create_file('report.pdf', docs_dir, 'Отчет')

        downloads_dir = self.create_directory('Downloads', user_dir)

        self.create_file('readme.txt', self.root, 'Файл readme в корне')
        self.create_file('config.ini', self.root, 'Конфигурационный файл')

    def create_directory(self, name, parent):
        new_dir = {
            'name': name,
            'type': 'directory',
            'content': {},
            'parent': parent
        }
        parent['content'][name] = new_dir
        return new_dir

    def create_file(self, name, parent, content=''):
        new_file = {
            'name': name,
            'type': 'file',
            'content': content,
            'parent': parent
        }
        parent['content'][name] = new_file
        return new_file

    def get_path(self, directory=None):
        if directory is None:
            directory = self.current_dir

        path_parts = []
        current = directory

        while current['parent'] is not None:
            path_parts.insert(0, current['name'])
            current = current['parent']

        return '/' + '/'.join(path_parts) if path_parts else '/'

    def change_directory(self, path):
        if path == '/':
            self.current_dir = self.root
            return True

        if path == '..':
            if self.current_dir['parent']:
                self.current_dir = self.current_dir['parent']
            return True

        if path.startswith('/'):
            target_dir = self.root
            path_parts = path[1:].split('/')
        else:
            target_dir = self.current_dir
            path_parts = path.split('/')

        for part in path_parts:
            if part == '' or part == '.':
                continue

            if part in target_dir['content'] and target_dir['content'][part]['type'] == 'directory':
                target_dir = target_dir['content'][part]
            else:
                return False

        self.current_dir = target_dir
        return True

    def list_directory(self, show_all=False, long_format=False):
        items = []
        for name, item in self.current_dir['content'].items():
            if name.startswith('.') and not show_all:
                continue

            if long_format:
                item_type = 'd' if item['type'] == 'directory' else '-'
                item_size = len(str(item['content'])) if item['type'] == 'file' else 0
                items.append(f"{item_type}rw-r--r-- 1 user user {item_size:6} {name}")
            else:
                items.append(name + ('/' if item['type'] == 'directory' else ''))

        return sorted(items)


class EnvironmentVariables:
    def __init__(self):
        self.variables = {
            'USER': 'user',
            'HOME': '/home/user',
            'PATH': '/bin:/usr/bin:/usr/local/bin',
            'SHELL': '/bin/vfs',
            'PWD': '/',
            'TERM': 'xterm-256color',
            'LANG': 'en_US.UTF-8',
            'EDITOR': 'nano',
            'PS1': 'user@\\w$ ',
        }

    def get(self, name, default=None):
        return self.variables.get(name, default)

    def set(self, name, value):
        self.variables[name] = value

    def unset(self, name):
        if name in self.variables:
            del self.variables[name]

    def export(self, name, value):
        self.set(name, value)

    def get_all(self):
        return self.variables.copy()

    def expand_variables(self, text, current_path='/'):
        if not text:
            return text

        self.variables['PWD'] = current_path

        def replace_match(match):
            var_name = match.group(1)
            if var_name == 'w':
                return current_path
            elif var_name == 'W':
                return os.path.basename(current_path) if current_path != '/' else '/'
            elif var_name == 'u':
                return self.get('USER', 'user')
            return self.get(var_name, '')

        result = re.sub(r'\$\{([^}]+)\}', replace_match, text)
        result = re.sub(r'\$([a-zA-Z_][a-zA-Z0-9_]*)', replace_match, result)

        return result


class ScriptExecutor:
    def __init__(self, emulator, script_path):
        self.emulator = emulator
        self.script_path = script_path
        self.current_line = 0
        self.script_lines = []
        self.running = False

    def load_script(self):
        try:
            with open(self.script_path, 'r', encoding='utf-8') as f:
                self.script_lines = [line.strip() for line in f.readlines() if
                                     line.strip() and not line.strip().startswith('#')]
            return True
        except Exception as e:
            self.emulator.print_output(f"Ошибка загрузки скрипта: {str(e)}")
            return False

    def execute_next_line(self):
        if not self.running or self.current_line >= len(self.script_lines):
            self.running = False
            self.emulator.print_output("Скрипт завершен.")
            return

        line = self.script_lines[self.current_line]
        self.current_line += 1

        self.emulator.print_output(f"{self.emulator.get_prompt_text()}{line}")

        try:
            args = self.emulator.parse_arguments(line)
            if args:
                command = args[0]
                arguments = args[1:]

                error_occurred = False

                if command == 'exit':
                    self.emulator.handle_exit()
                    self.running = False
                    return
                elif command == 'ls':
                    self.emulator.handle_ls(arguments)
                elif command == 'cd':
                    success = self.emulator.vfs.change_directory(arguments[0] if arguments else '')
                    if not success:
                        self.emulator.print_output(f"cd: {arguments[0] if arguments else ''}: Нет такой директории")
                        error_occurred = True
                elif command == 'pwd':
                    self.emulator.handle_pwd()
                elif command == 'echo':
                    self.emulator.handle_echo(arguments)
                elif command == 'export':
                    self.emulator.handle_export(arguments)
                elif command == 'env':
                    self.emulator.handle_env()
                elif command == 'unset':
                    self.emulator.handle_unset(arguments)
                else:
                    self.emulator.print_output(f"Команда '{command}' не найдена")
                    error_occurred = True

                if error_occurred:
                    self.running = False
                    self.emulator.print_output("Выполнение скрипта остановлено из-за ошибки.")
                    return

            if self.running:
                self.emulator.root.after(500, self.execute_next_line)

        except Exception as e:
            self.emulator.print_output(f"Ошибка выполнения команды: {str(e)}")
            self.running = False
            self.emulator.print_output("Выполнение скрипта остановлено из-за ошибки.")

    def start_execution(self):
        if self.load_script():
            self.running = True
            self.current_line = 0
            self.emulator.print_output(f"Начинаем выполнение скрипта: {self.script_path}")
            self.emulator.root.after(1000, self.execute_next_line)


class UnixShellEmulator:
    def __init__(self, root, physical_path=None, script_path=None):
        self.root = root
        self.root.title("VFS - Virtual File System")
        self.root.geometry("800x600")
        self.root.configure(bg='black')

        self.vfs = VirtualFileSystem(physical_path)
        self.env = EnvironmentVariables()
        self.script_path = script_path
        self.script_executor = None

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.setup_ui()

        if script_path:
            self.script_executor = ScriptExecutor(self, script_path)
            self.root.after(1000, self.script_executor.start_execution)

    def on_close(self):
        self.vfs.save_on_exit()
        self.root.destroy()

    def setup_ui(self):
        main_frame = Frame(self.root, bg='black')
        main_frame.pack(fill='both', expand=True, padx=10, pady=10)

        self.output_area = scrolledtext.ScrolledText(
            main_frame,
            bg='black',
            fg='white',
            insertbackground='white',
            font=('Courier New', 12),
            wrap=tk.WORD,
            state='disabled'
        )
        self.output_area.pack(fill='both', expand=True, padx=5, pady=5)

        input_frame = Frame(main_frame, bg='black')
        input_frame.pack(fill='x', padx=5, pady=5)

        self.update_prompt()
        self.prompt_label = Label(
            input_frame,
            text=self.get_prompt_text(),
            bg='black',
            fg='green',
            font=('Courier New', 12, 'bold')
        )
        self.prompt_label.pack(side='left')

        self.command_entry = Entry(
            input_frame,
            bg='black',
            fg='white',
            insertbackground='white',
            font=('Courier New', 12),
            width=50
        )
        self.command_entry.pack(side='left', fill='x', expand=True, padx=(5, 0))
        self.command_entry.bind('<Return>', self.execute_command)
        self.command_entry.focus()

        self.print_welcome_message()

    def get_prompt_text(self):
        current_path = self.vfs.get_path()
        prompt_template = self.env.get('PS1', 'user@\\w$ ')
        prompt = prompt_template.replace('\\w', current_path)
        prompt = prompt.replace('\\W', os.path.basename(current_path) if current_path != '/' else '/')
        prompt = prompt.replace('\\u', self.env.get('USER', 'user'))
        return prompt

    def update_prompt(self):
        if hasattr(self, 'prompt_label'):
            self.prompt_label.config(text=self.get_prompt_text())

    def print_welcome_message(self):
        welcome_msg = """Добро пожаловать в VFS (Virtual File System)!
Доступные команды:
  ls [аргументы]    - список файлов и директорий
  cd [директория]   - сменить директорию
  pwd               - показать текущую директорию
  echo [текст]      - вывести текст
  export VAR=value  - установить переменную окружения
  env               - показать все переменные окружения
  unset VAR         - удалить переменную окружения
  exit              - выход из программы

"""
        self.print_output(welcome_msg)

    def print_output(self, text):
        self.output_area.config(state='normal')
        self.output_area.insert('end', text + '\n')
        self.output_area.see('end')
        self.output_area.config(state='disabled')

    def parse_arguments(self, command_line):
        current_path = self.vfs.get_path()
        expanded_line = self.env.expand_variables(command_line, current_path)

        pattern = r'\"([^\"]*)\"|\'([^\']*)\'|(\S+)'
        matches = re.findall(pattern, expanded_line)

        args = []
        for match in matches:
            arg = match[0] or match[1] or match[2]
            args.append(arg)

        return args

    def execute_command(self, event):
        if self.script_executor and self.script_executor.running:
            self.print_output("Выполняется скрипт. Ручной ввод заблокирован.")
            return

        command_line = self.command_entry.get().strip()
        self.command_entry.delete(0, 'end')

        self.print_output(f"{self.get_prompt_text()}{command_line}")

        if not command_line:
            return

        try:
            args = self.parse_arguments(command_line)
            command = args[0]
            arguments = args[1:]

            if command == 'exit':
                self.handle_exit()
            elif command == 'ls':
                self.handle_ls(arguments)
            elif command == 'cd':
                self.handle_cd(arguments)
            elif command == 'pwd':
                self.handle_pwd()
            elif command == 'echo':
                self.handle_echo(arguments)
            elif command == 'export':
                self.handle_export(arguments)
            elif command == 'env':
                self.handle_env()
            elif command == 'unset':
                self.handle_unset(arguments)
            else:
                self.print_output(f"Команда '{command}' не найдена")

        except Exception as e:
            self.print_output(f"Ошибка выполнения команды: {str(e)}")

        self.update_prompt()

    def handle_exit(self):
        self.vfs.save_on_exit()
        self.print_output("Выход из VFS...")
        self.root.after(1000, self.root.destroy)

    def handle_ls(self, arguments):
        show_all = '-a' in arguments or '--all' in arguments
        long_format = '-l' in arguments

        path_args = [arg for arg in arguments if not arg.startswith('-')]

        if path_args:
            self.print_output("ls: пока не поддерживается указание пути")
            return

        try:
            items = self.vfs.list_directory(show_all, long_format)
            if items:
                self.print_output('\n'.join(items))
            else:
                self.print_output("Директория пуста")
        except Exception as e:
            self.print_output(f"ls: ошибка: {str(e)}")

    def handle_cd(self, arguments):
        if len(arguments) == 0:
            home_dir = self.env.get('HOME', '/home/user')
            success = self.vfs.change_directory(home_dir)
            if not success:
                self.print_output("cd: домашняя директория не найдена")
        else:
            path = arguments[0]
            success = self.vfs.change_directory(path)
            if not success:
                self.print_output(f"cd: {path}: Нет такой директории")

    def handle_pwd(self):
        self.print_output(self.vfs.get_path())

    def handle_echo(self, arguments):
        if arguments:
            self.print_output(' '.join(arguments))
        else:
            self.print_output('')

    def handle_export(self, arguments):
        if not arguments:
            self.print_output("export: требуется аргумент в формате VAR=value")
            return

        for arg in arguments:
            if '=' in arg:
                var_name, var_value = arg.split('=', 1)
                self.env.export(var_name, var_value)
                self.print_output(f"Экспортирована переменная: {var_name}={var_value}")
            else:
                self.print_output(f"export: неверный формат: {arg}")

    def handle_env(self):
        variables = self.env.get_all()
        for name, value in sorted(variables.items()):
            self.print_output(f"{name}={value}")

    def handle_unset(self, arguments):
        if not arguments:
            self.print_output("unset: требуется имя переменной")
            return

        for var_name in arguments:
            if var_name in self.env.variables:
                self.env.unset(var_name)
                self.print_output(f"Удалена переменная: {var_name}")
            else:
                self.print_output(f"unset: переменная не найдена: {var_name}")


def main():
    parser = argparse.ArgumentParser(description='VFS - Virtual File System Emulator')
    parser.add_argument('--physical-path', '-p', help='Путь к физическому расположению VFS')
    parser.add_argument('--script', '-s', help='Путь к стартовому скрипту')

    args = parser.parse_args()
    root = tk.Tk()
    app = UnixShellEmulator(root, args.physical_path, args.script)
    root.mainloop()


if __name__ == "__main__":
    main()