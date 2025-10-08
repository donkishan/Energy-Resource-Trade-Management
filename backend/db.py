import mysql.connector

def get_db_connection():
    return mysql.connector.connect(
        host='localhost',
        user='root',
        password='kishan21',
        database='react_flask_auth'
    )
