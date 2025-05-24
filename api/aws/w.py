import tkinter as tk
import win32api
import win32con

# Get screen dimensions
screen_width = win32api.GetSystemMetrics(0)
screen_height = win32api.GetSystemMetrics(1)

root = tk.Tk()
root.configure(bg="black")  # Set background color to black
root.geometry(f"{screen_width}x{screen_height}")  # Set window to full screen size
root.title("Black Window with Transparency")

# Make the entire window transparent using win32api
hwnd = root.winfo_id()  # Get window handle
win32api.SetWindowLong(hwnd, win32con.GWL_EXSTYLE,
                       win32api.GetWindowLong(hwnd, win32con.GWL_EXSTYLE) | win32con.WS_EX_TRANSPARENT)

# Remove window borders and title bar (optional)
root.overrideredirect(True)  # Removes borders and title bar

# Create a transparent region (optional, if still desired)
transparent_region = tk.Label(root, bg="black", bd=0)  # Black background for blending
transparent_region.place(x=100, y=100, width=200, height=200)

root.mainloop()
