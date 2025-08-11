def log1():
    import logging
    logging.basicConfig(filename='example.log', encoding='utf-8', level=logging.DEBUG,format='%(asctime)s %(name)s - %(levelname)s - %(message)s')

    i=0
    logging.info('start loop')
    for i in range(1 , 100000):
        logging.debug('This message should go to the log file')
        logging.info('So should this')
        logging.warning('And this, too')
        logging.error('And non-ASCII stuff, too, like Øresund and Malmö')
    logging.info('end loop')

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
def main():
    logger = getLogger("Test12","app1.log")
    for i in range(1,1000):
        #time.sleep(1)
        logger.info(f"A Sample Log Statement {i}" )

main()