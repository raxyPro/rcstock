import smtplib, ssl
print("Running mail file")
port = 465 # For SSL
smtp_server = "smtp.office365.com"
sender_email = "ramsc@hotmail.com" # Enter your address
receiver_email = "rampal3d@gmail.com"# Enter receiver address
password = input("Type your password and press enter: ")
message = """\
Subject: Hi there
This message is sent from Python."""
context = ssl.create_default_context()
print("before login")
with smtplib.SMTP_SSL(smtp_server, port, context=context) as server:
    server.login(sender_email, password)
print("logged in")
server.sendmail(sender_email, receiver_email, message)
print("sent the mail")