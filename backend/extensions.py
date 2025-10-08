# extensions.py
from flask_mysqldb import MySQL
from flask_login import LoginManager
# extensions.py
from flask_wtf.csrf import CSRFProtect

csrf = CSRFProtect()


mysql = MySQL()
login_manager = LoginManager()

