import tkinter as tk

root = tk.Tk()
root.configure(bg="black")
root.geometry("800x600")

# Transparent region
transparent_region = tk.Label(root, bg="black", bd=0, transparency=0.5)
transparent_region.place(x=100, y=100, width=200, height=200)

# Canvas beneath the transparency
canvas = tk.Canvas(transparent_region, bg="skyblue", highlightthickness=0)
canvas.create_oval(20, 20, 180, 180, fill="skyblue", outline="white")
canvas.place(relx=0, rely=0, relwidth=1, relheight=1)

# ... other widgets and layout ...

root.mainloop()
