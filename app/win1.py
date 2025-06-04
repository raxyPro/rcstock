import tkinter as tk
from tkinter import filedialog, messagebox
import os
import sys

# Function to open a specific folder path
def open_specific_folder(folder_path):
    """
    Opens the specified folder path in the operating system's default file explorer.
    Handles potential errors if the path is invalid or cannot be opened.
    """
    if folder_path:
        try:
            # Check if the folder exists before attempting to open
            if not os.path.isdir(folder_path):
                messagebox.showerror("Error", f"Folder does not exist: {folder_path}")
                print(f"Error: Folder does not exist: {folder_path}")
                return

            # Use os.startfile for Windows to open the folder directly.
            # For cross-platform compatibility, you would typically use subprocess.run:
            # import subprocess
            # if sys.platform == "win32":
            #     os.startfile(folder_path)
            # elif sys.platform == "darwin": # macOS
            #     subprocess.run(["open", folder_path])
            # else: # Linux
            #     subprocess.run(["xdg-open", folder_path])
            os.startfile(folder_path)
            print(f"Opened folder: {folder_path}")
        except Exception as e:
            # Display an error message if the folder cannot be opened
            messagebox.showerror("Error", f"Could not open folder '{folder_path}': {e}")
            print(f"Error opening folder '{folder_path}': {e}")
    else:
        messagebox.showwarning("Warning", "No folder path provided for this button.")
        print("Warning: No folder path provided for this button.")

# Function to close the application
def close_application(root_window):
    """
    Closes the main application window.
    """
    root_window.destroy()
    print("Application closed.")

# Main application setup
if __name__ == "__main__":
    # Create the main application window
    root = tk.Tk()
    root.title("Dynamic Folder Opener")
    root.geometry("350x350") # Adjusted initial size for smaller buttons
    root.resizable(True, True) # Allow resizing for better flexibility

    # --- Button Configurations ---
    # Customize this list with your desired button titles and folder paths.
    # IMPORTANT: Replace these placeholder paths with actual paths on your Windows system.
    # For example: "C:\\Users\\YourUsername\\Documents" or "D:\\MyProjects"
    button_configs = [
        {"text": "Open My Documents", "folder_path": os.path.expanduser("~\\Documents")},
        {"text": "Open My Downloads", "folder_path": os.path.expanduser("~\\Downloads")},
        {"text": "Open My Pictures", "folder_path": os.path.expanduser("~\\Pictures")},
        {"text": "Open Desktop", "folder_path": os.path.expanduser("~\\Desktop")},
        # Add more buttons here as needed
        # {"text": "Open Project Folder", "folder_path": "C:\\YourSpecificFolder\\ProjectX"},
    ]

    # Configure grid layout for centering and dynamic rows
    root.grid_columnconfigure(0, weight=1) # Center buttons horizontally

    # Dynamically create buttons based on button_configs
    for i, config in enumerate(button_configs):
        # Configure each row to expand vertically
        root.grid_rowconfigure(i, weight=1)
        
        button = tk.Button(
            root,
            text=config["text"],
            # Use a lambda to pass the specific folder_path to the command
            command=lambda path=config["folder_path"]: open_specific_folder(path),
            width=20, # Smaller width
            height=1, # Smaller height
            font=("Inter", 10), # Slightly smaller font
            bg="#e0e0e0", # Light gray background for a sleek look
            fg="#333333", # Darker text color
            activebackground="#c0c0c0", # Slightly darker gray on click
            relief=tk.FLAT, # Flat style for a modern, less heavy look
            bd=0 # No border for a cleaner appearance
        )
        # Place button in the grid, with reduced padding for closer spacing
        button.grid(row=i, column=0, pady=5, padx=15, sticky="ew")

    # Configure the row for the "Close Application" button
    close_button_row = len(button_configs)
    root.grid_rowconfigure(close_button_row, weight=1)

    # Create the "Close Application" button with sleek styling
    close_button = tk.Button(
        root,
        text="Close Application",
        command=lambda: close_application(root),
        width=20, # Match width of other buttons
        height=1, # Match height of other buttons
        font=("Inter", 10), # Match font of other buttons
        bg="#ff6b6b", # Softer red background
        fg="white", # White text for contrast
        activebackground="#e05252", # Slightly darker soft red on click
        relief=tk.FLAT, # Flat style
        bd=0 # No border
    )
    # Place the close button after all dynamic buttons with reduced padding
    close_button.grid(row=close_button_row, column=0, pady=5, padx=15, sticky="ew")

    # Start the Tkinter event loop
    root.mainloop()
