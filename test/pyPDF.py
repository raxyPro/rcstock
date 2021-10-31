#https://medium.com/@MicroPyramid/how-to-create-pdf-files-in-python-using-pdfkit-203c6464d92#:~:text=Generating%20PDF%20files%20using%20pdfkit,pip%20using%20the%20following%20command.
#https://github.com/JazzCore/python-pdfkit/wiki/Installing-wkhtmltopdf
import pdfkit

url="'https://timesofindia.indiatimes.com'"
url="https://medium.com/@MicroPyramid/how-to-create-pdf-files-in-python-using-pdfkit-203c6464d92#:~:text=Generating%20PDF%20files%20using%20pdfkit,pip%20using%20the%20following%20command."
pdfkit.from_url(url, '../jobs/toi.pdf')

#pdfkit.from_file('Portfolio.html', 'pf.pdf')
#pdfkit.from_string('MicroPyramid', 'pf.pdf')
#https://timesofindia.indiatimes.com/


    