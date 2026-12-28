import os
import runpy
import sys

APP_DIR = os.path.join(os.path.dirname(__file__), "price-montring")
sys.path.insert(0, APP_DIR)
runpy.run_path(os.path.join(APP_DIR, "app.py"), run_name="__main__")
