Set shell = CreateObject("WScript.Shell")
shell.CurrentDirectory = "D:\myprograms\Coding\VSCode\MyProject\interactive_side_bar"
shell.Run """.venv\Scripts\pythonw.exe"" main.py", 0, False