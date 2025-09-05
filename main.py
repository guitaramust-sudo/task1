import tkinter as tk
from tkinter import scrolledtext
import subprocess
import os
import sys


class TerminalEmulator:
    def __init__(self, root):
        self.root = root
        self.root.title("Терминал")
        self.root.geometry("800x600")

        # Текущая рабочая директория
        self.current_dir = os.getcwd()

        self.create_widgets()
        self.setup_bindings()

    def create_widgets(self):
        # Область вывода
        self.output_area = scrolledtext.ScrolledText(
            self.root,
            wrap=tk.WORD,
            bg='black',
            fg='white',
            font=('Courier New', 12)
        )
        self.output_area.pack(expand=True, fill='both', padx=5, pady=5)
        self.output_area.config(state=tk.DISABLED)

        # Приглашение командной строки
        self.prompt_label = tk.Label(
            self.root,
            text=f"{self.current_dir}$ ",
            bg='black',
            fg='green',
            font=('Courier New', 12),
            anchor='w'
        )
        self.prompt_label.pack(fill='x', padx=5)

        # Поле ввода команды
        self.command_entry = tk.Entry(
            self.root,
            bg='black',
            fg='white',
            font=('Courier New', 12),
            insertbackground='white'
        )
        self.command_entry.pack(fill='x', padx=5, pady=(0, 5))
        self.command_entry.focus()

        # Добавляем начальное сообщение
        self.append_output("Добро пожаловать в терминал!\n")
        self.append_output("Введите 'help' для списка команд\n")
        self.append_output("Введите 'exit' для выхода\n\n")

    def setup_bindings(self):
        self.command_entry.bind('<Return>', self.execute_command)
        self.command_entry.bind('<Up>', self.command_history_up)
        self.command_entry.bind('<Down>', self.command_history_down)

        # История команд
        self.command_history = []
        self.history_index = -1

    def append_output(self, text):
        self.output_area.config(state=tk.NORMAL)
        self.output_area.insert(tk.END, text)
        self.output_area.see(tk.END)
        self.output_area.config(state=tk.DISABLED)

    def update_prompt(self):
        self.prompt_label.config(text=f"{self.current_dir}$ ")

    def execute_command(self, event=None):
        command = self.command_entry.get().strip()

        if not command:
            return

        # Добавляем команду в историю
        self.command_history.append(command)
        self.history_index = len(self.command_history)

        # Очищаем поле ввода
        self.command_entry.delete(0, tk.END)

        # Выводим команду в терминал
        self.append_output(f"{self.current_dir}$ {command}\n")

        # Обрабатываем специальные команды
        if command.lower() == 'exit':
            self.root.quit()
            return

        elif command.lower() == 'help':
            self.show_help()

        elif command.startswith('cd '):
            self.change_directory(command[3:])

        elif command == 'clear':
            self.clear_screen()

        else:
            # Выполняем системную команду
            self.run_system_command(command)

    def show_help(self):
        help_text = """
Доступные команды:
- help: показать эту справку
- exit: выйти из терминала
- cd <директория>: сменить директорию
- clear: очистить экран
- ls, dir: список файлов
- pwd: текущая директория
- другие системные команды
"""
        self.append_output(help_text)

    def change_directory(self, path):
        try:
            if not path:
                # Переход в домашнюю директорию
                new_dir = os.path.expanduser("~")
            else:
                new_dir = os.path.abspath(os.path.join(self.current_dir, path))

            if os.path.exists(new_dir) and os.path.isdir(new_dir):
                self.current_dir = new_dir
                self.update_prompt()
                self.append_output(f"Текущая директория: {self.current_dir}\n")
            else:
                self.append_output(f"Ошибка: директория '{path}' не существует\n")

        except Exception as e:
            self.append_output(f"Ошибка при смене директории: {str(e)}\n")

    def clear_screen(self):
        self.output_area.config(state=tk.NORMAL)
        self.output_area.delete(1.0, tk.END)
        self.output_area.config(state=tk.DISABLED)

    def run_system_command(self, command):
        try:
            # Выполняем команду в текущей директории
            process = subprocess.Popen(
                command,
                shell=True,
                cwd=self.current_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )

            stdout, stderr = process.communicate()

            if stdout:
                self.append_output(stdout)
            if stderr:
                self.append_output(stderr)

            self.append_output(f"\nКод возврата: {process.returncode}\n")

        except Exception as e:
            self.append_output(f"Ошибка выполнения команды: {str(e)}\n")

    def command_history_up(self, event):
        if self.command_history:
            if self.history_index > 0:
                self.history_index -= 1
                self.command_entry.delete(0, tk.END)
                self.command_entry.insert(0, self.command_history[self.history_index])

    def command_history_down(self, event):
        if self.command_history:
            if self.history_index < len(self.command_history) - 1:
                self.history_index += 1
                self.command_entry.delete(0, tk.END)
                self.command_entry.insert(0, self.command_history[self.history_index])
            elif self.history_index == len(self.command_history) - 1:
                self.history_index += 1
                self.command_entry.delete(0, tk.END)


def main():
    root = tk.Tk()
    terminal = TerminalEmulator(root)
    root.mainloop()


if __name__ == "__main__":
    main()