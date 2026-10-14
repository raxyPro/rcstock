# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
def method1():
    import pandas as pd
    from weasyprint import HTML
    def df_to_pdf_via_html(df, filename):
        """
        Exports a pandas DataFrame to a PDF file via HTML conversion.

        Args:
            df (pd.DataFrame): The DataFrame to export.
            filename (str): The name of the output PDF file.
        """
        # Convert DataFrame to a simple HTML table string
        html_string = df.to_html()

        # Create the PDF from the HTML string
        HTML(string=html_string).write_pdf(filename)
        print(f"DataFrame successfully exported to {filename}")
    data = {'Product': ['Laptop', 'Mouse', 'Keyboard'],
            'Price': [1200, 25, 75],
            'In Stock': [True, True, False]}
    df = pd.DataFrame(data)

    df_to_pdf_via_html(df, 'output_via_html.pdf')

def method2():
    import pandas as pd
    from fpdf import FPDF

    def export_dataframe_to_pdf(dataframe, filename):
        if dataframe.empty:
            raise ValueError("Dataframe is empty. Cannot export to PDF.")
        
        pdf = FPDF()
        pdf.set_font("Arial", size=12)
        pdf.add_page()
        
        # Add column header
        header = "      ".join(dataframe.columns)
        pdf.cell(0, 10, txt=header, ln=True)
        
        # Add each row
        for index, row in dataframe.iterrows():
            row_string = "      ".join(str(value) for value in row.values)
            pdf.cell(0, 10, txt=row_string, ln=True)
        
        pdf.output(filename)

    # Example usage:
    df = pd.DataFrame({
        "Name": ["Alice", "Bob", "Charlie"],
        "Age": [25, 30, 35],
        "City": ["New York", "Los Angeles", "Chicago"]
    })

    export_dataframe_to_pdf(df, "output.pdf")
    print("DataFrame successfully exported to output.pdf")
    
def method3():
    import pandas as pd
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle
    from reportlab.lib import colors

    def df_to_pdf(df, filename):
        """
        Exports a pandas DataFrame to a PDF file.

        Args:
            df (pd.DataFrame): The DataFrame to export.
            filename (str): The name of the output PDF file.
        """
        doc = SimpleDocTemplate(filename, pagesize=letter)
        
        # Convert DataFrame to a list of lists, including the header
        data = [df.columns.tolist()] + df.values.tolist()
        
        # Define the table style
        table_style = TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('BOX', (0, 0), (-1, -1), 1, colors.black),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),
        ])

    # Create the table and apply the style
        table = Table(data)
        table.setStyle(table_style)

        # Build the PDF document
        doc.build([table])
        print(f"DataFrame successfully exported to {filename}")
    data = {'Name': ['Alice', 'Bob', 'Charlie'],
            'Age': [25, 30, 35],
            'City': ['New York', 'Los Angeles', 'Chicago']}
    df = pd.DataFrame(data)
    df_to_pdf(df, 'output_dataframe.pdf')
# Example usage:
if __name__ == '__main__':
    # Create a sample DataFrame
    data = {'Name': ['Alice', 'Bob', 'Charlie'],
            'Age': [25, 30, 35],
            'City': ['New York', 'Los Angeles', 'Chicago']}
    df = pd.DataFrame(data)

    df_to_pdf(df, 'output_dataframe.pdf')

# Example usage:
if __name__ == '__main__':
    # Create a sample DataFrame
    method3()