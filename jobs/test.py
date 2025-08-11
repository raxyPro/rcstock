from datetime import datetime

def sendEmail(sub_str,mes_str):
    import smtplib, ssl
    from email.mime.text import MIMEText
    from email.mime.multipart import MIMEMultipart

    port = 465  # For SSL
    # password = input("Type your password and press enter: ")
    password = "HostingMail00$"
    # Create a secure SSL context
    context = ssl.create_default_context()
    sender_email = "ramu@rcpro.in"
    receiver_email = "rampal3d@gmail.com"
    # receiver_email="ramu@rcpro.in"

    #message = "How are you"

    message = MIMEMultipart("alternative")
    message["Subject"] = sub_str
    message["From"] = sender_email
    message["To"] = receiver_email

    # Create the plain-text and HTML version of your message
    text = f"""\
    {mes_str}"""
    html = f"""\
    <html>
      <body>
        <p>{mes_str}
        </p>
      </body>
    </html>
    """
    # Turn these into plain/html MIMEText objects
    part1 = MIMEText(text, "plain")
    part2 = MIMEText(html, "html")

    # Add HTML/plain-text parts to MIMEMultipart message
    # The email client will try to render the last part first
    message.attach(part1)
    message.attach(part2)
    with smtplib.SMTP_SSL("rcpro.in", port, context=context) as server:
        server.login(sender_email, password)
        print("Connection Successfull")
        server.sendmail(sender_email, receiver_email, message.as_string())
        print("mail sent")
def push_not():
    access_token = "o.cKTjzD0049kbpabEH5XGohe7oBtk2ZTa"
    from pushbullet import Pushbullet

    pb = Pushbullet(access_token)
    push = pb.push_note("Rax Stock Alert Notification", "hi")

def sendSlack(message):
    import requests
    import sys
    #import getopt
    url = "https://hooks.slack.com/services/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"
    #message = "hi how are you"
    payload = '{"text":"%s"}' % message
    response = requests.post(url,data=payload)
    print(response.text)
#dt = datetime.today()
#sendEmail("from production",dt)

sendSlack("hello how are you")