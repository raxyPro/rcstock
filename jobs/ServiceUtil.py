def sendSlack(message):
    #https://www.youtube.com/watch?v=lEQ68HhpO4g #Slack API Tutorial: Post Slack Messages Using Python!
    import requests
    import sys
    #import getopt
    url = "https://hooks.slack.com/services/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"
    #message = "hi how are you"
    payload = '{"text":"%s"}' % message
    response = requests.post(url,data=payload)
    print(response.text)
def sendPushBullet(msg):
    # https://www.youtube.com/watch?v=tbzPcKRZlHg&t=9s
    # pip install pushbullet.py
    from pushbullet import Pushbullet
    access_token = "o.cKTjzD0049kbpabEH5XGohe7oBtk2ZTa"
    pb = Pushbullet(access_token)
    push = pb.push_note("Rax Stock Alert Notification", msg)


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

def getLogger(AppName,flName):
    import logging
    import logging.handlers as handlers
    import time
    logger = logging.getLogger(AppName)
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    logHandler = handlers.RotatingFileHandler(flName, maxBytes=10000000 , backupCount=1)
    logHandler.setLevel(logging.INFO)
    logHandler.setFormatter(formatter)
    logger.addHandler(logHandler)
    return logger

if __name__=="__main__":
    sendPushBullet("hi test message")