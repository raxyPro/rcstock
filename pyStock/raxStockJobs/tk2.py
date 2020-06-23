import tkinter 
from tkinter import messagebox
import subprocess


top = tkinter.Tk()

def helloCallBack():
   messagebox.showinfo( "Hello Python", "Hello World")
   subprocess.Popen('C:\\Windows\\System32\\calc.exe')

B = tkinter.Button(top, text ="Hello", command = helloCallBack)
B.pack()

Lb1 = tkinter.Listbox(top)
Lb1.insert(1, "Python")
Lb1.insert(2, "Perl")
Lb1.insert(3, "C")
Lb1.insert(4, "PHP")
Lb1.insert(5, "JSP")
Lb1.insert(6, "Ruby")

Lb1.pack()

top.mainloop()