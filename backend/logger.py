import  logging
from datetime import datetime

# Generate today's date string
date_str = datetime.now().strftime("%Y-%m-%d")
file_name = f"log_{date_str}.log"

logging.basicConfig(filename= file_name,level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')

def log(method_name: str, ex:Exception):
    logging.error(f"{method_name} : {ex}", exc_info=True)

def log_info(message: str):
    logging.info(f"{message}")


def print_start_time(method_name:str):
    print(f"{method_name} start Time:", datetime.now().strftime("%H:%M:%S"))
    logging.info(f"{method_name} start Time: {datetime.now().strftime('%H:%M:%S')}")

def print_end_time(method_name:str):
    logging.info(f"{method_name} end Time: {datetime.now().strftime('%H:%M:%S')}")
    print(f"{method_name} end Time:", datetime.now().strftime("%H:%M:%S"))
