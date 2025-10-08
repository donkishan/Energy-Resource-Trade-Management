from flask import Blueprint, request, jsonify
from flask_bcrypt import Bcrypt
from flask_cors import CORS
from flask_login import LoginManager, UserMixin, login_user, logout_user, current_user, login_required
from datetime import datetime, timedelta
import json
import traceback
from db import get_db_connection
import jwt
from flask import request, make_response
import time
from flask import session
from flask_jwt_extended import jwt_required, get_jwt_identity
from flask_wtf.csrf import CSRFProtect
from extensions import csrf  # ✅ import from extensions

from utils.sanitize import sanitize_input

from openpyxl.styles import Alignment
import re
import traceback
from openpyxl.utils import get_column_letter
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
from functools import wraps
from flask import request, jsonify, g ,send_from_directory
import traceback
import MySQLdb.cursors
from flask_mysqldb import MySQL
import pandas as pd
import uuid
import os

from extensions import mysql, login_manager
from openpyxl import load_workbook
from openpyxl.styles import Font
from flask_wtf.csrf import generate_csrf
SECRET_KEY = 'my_dev_secret_key_123456'
auth = Blueprint('auth', __name__)

bcrypt = Bcrypt()
login_manager = LoginManager()

CORS(auth, supports_credentials=True, origins=["http://localhost:3000"])

UPLOAD_FOLDER = 'uploads'
ERROR_FOLDER = 'errorexcel'

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(ERROR_FOLDER, exist_ok=True)

# User model
class User(UserMixin):
    def __init__(self, id, email, password, last_login=None, login_attempts=0, locked_until=None):
        self.id = id
        self.email = email
        self.password = password
        self.last_login = last_login
        self.login_attempts = login_attempts
        self.locked_until = locked_until




@login_manager.user_loader
def load_user(user_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
    user_data = cursor.fetchone()
    conn.close()

    if user_data:
        return User(
            id=user_data['id'],
            email=user_data['email'],
            password=user_data['password'],
            last_login=user_data['last_login'],
            login_attempts=user_data['login_attempts'],
            locked_until=user_data['locked_until']
        )
    return None

def get_client_ip():
        """Returns the client IP address from the request."""
        if request.headers.get('X-Forwarded-For'):
            ip = request.headers.get('X-Forwarded-For').split(',')[0]
        else:
            ip = request.remote_addr
        return ip

import uuid
from flask import jsonify, request
import MySQLdb
class DataManager:
    def __init__(self, table_name, table_columns, date_fields=None):
        self.table_name = table_name
        self.table_columns = table_columns
        self.date_fields = date_fields or []

    def validate_date(self, date_value):
        if pd.isna(date_value) or str(date_value).strip() == "":
            return False
        date_str = str(date_value).strip()
        try:
            datetime.strptime(date_str, "%Y-%m-%d")  # Only accept yy-mm-dd
            return True
        except ValueError:
            return False

    def fetch_all(self, country=None):
        try:
            conn = get_db_connection()
            cur = conn.cursor(dictionary=True)

            query = f"SELECT * FROM {self.table_name} WHERE flag=1"
            params = []

            if country:
                query += " AND country = %s"
                params.append(country)

            cur.execute(query, params)
            rows = cur.fetchall()
            cur.close()
            conn.close()
            return jsonify(rows)
        except Exception as e:
            print(f"Error in fetch_all: {e}")
            return jsonify({"error": str(e)}), 500



    def create_entry(self, data):
        try:
            data = sanitize_input(data)  # ✅ Add this line
            # asset_id not included because it auto-increments
            columns = ', '.join(['flag'] + self.table_columns)
            placeholders = ', '.join(['%s'] * (1 + len(self.table_columns)))
            values = [1] + [data.get(col, None) for col in self.table_columns]

            query = f"INSERT INTO {self.table_name} ({columns}) VALUES ({placeholders})"

            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute(query, values)
            conn.commit()
            inserted_id = cur.lastrowid
            cur.close()
            conn.close()
            print("Columns:", self.table_columns)
            print("Values being saved:", values)
            return jsonify({"message": "Entry added successfully", "id": inserted_id}), 201
        except Exception as e:
            print(f"Error in create_entry: {e}")
            return jsonify({"error": str(e)}), 500

    
    
    def update_entry(self, entry_id, data):
        try:
            data = sanitize_input(data)  # ✅ Add this line
            conn = get_db_connection()
            cur = conn.cursor(dictionary=True, buffered=True)


            # Identify ID column and fetch old data
            id_column = 'market_id' if self.table_name == 'markets' else 'asset_id'
            cur.execute(f"SELECT * FROM {self.table_name} WHERE {id_column} = %s", (entry_id,))
            old_data = cur.fetchone()
            
            modified_by = data.get("modified_by", "unknown")  # ✅ Fixed here
            if not old_data:
                return jsonify({"error": "Entry not found"}), 404

            # Prepare update query
            set_clause = ', '.join([f"{col}=%s" for col in self.table_columns])
            values = [data.get(col, None) for col in self.table_columns]
            values.append(entry_id)
            update_query = f"UPDATE {self.table_name} SET {set_clause} WHERE {id_column}=%s"

            # Execute update
            cur.execute(update_query, values)

            # Prepare log entry
            log_query = """
                INSERT INTO logs (module, modified_on, modified_by, ip_address, old_data, new_data)
                VALUES (%s, %s, %s, %s, %s, %s)
            """
            log_values = (
                self.table_name,  # module
                datetime.now(),
                modified_by, 
                get_client_ip(),
                json.dumps(old_data, default=str),
                json.dumps(data, default=str)
            )
            cur.execute(log_query, log_values)

            conn.commit()
            cur.close()
            conn.close()

            return jsonify({"message": "Entry updated successfully"}), 200

        except Exception as e:
            print(f"Error in update_entry: {e}")
            return jsonify({"error": str(e)}), 500

    def delete_entry(self, entry_id):
        try:
            query = f"UPDATE {self.table_name} SET flag=0 WHERE asset_id=%s"
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute(query, (entry_id,))
            conn.commit()
            cur.close()
            conn.close()
            return jsonify({"message": "Entry soft-deleted successfully (flag set to 0)"})
        except Exception as e:
            print(f"Error in delete_entry: {e}")
            return jsonify({"error": str(e)}), 500

    def upload_excel_with_validation(self, file):
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = secure_filename(f"{timestamp}_{file.filename}")
            filepath = os.path.join(UPLOAD_FOLDER, filename)
            file.save(filepath)

            # Read Excel forcing date fields as strings to prevent pandas auto parse
            dtype_mapping = {col: str for col in self.date_fields}
            df = pd.read_excel(filepath, dtype=dtype_mapping)
            df.columns = [col.strip().lower() for col in df.columns]


            print(f"Excel columns: {df.columns.tolist()}")
            print(f"First 5 rows:\n{df.head()}")

            success_rows = []
            error_rows = []

            required_columns = getattr(self, "required_columns", [])


            missing_cols = [col for col in self.table_columns if col not in df.columns]
            if missing_cols:
                return {"message": f"Missing columns in Excel file: {missing_cols}"}, 400

            for index, row in df.iterrows():
                remarks = []
                row_dict = row.to_dict()
                cleaned_row = {}

                for col in self.table_columns:
                    val = row.get(col, None)

                    # Check required fields
                    if col in required_columns and (pd.isna(val) or str(val).strip() == ''):
                        remarks.append(f"Missing required field: {col}")
                        cleaned_row = sanitize_input(cleaned_row)
                        cleaned_row[col] = None
                        continue

                    # Allow empty for non-required fields
                    if pd.isna(val) or str(val).strip() == '':
                        cleaned_row[col] = None
                        continue

                    # Date validation (strict yy-mm-dd)
                    if col in self.date_fields:
                        if self.validate_date(val):
                            cleaned_row[col] = datetime.strptime(str(val).strip(), "%Y-%m-%d").date()
                        else:
                            remarks.append(f"Invalid date format for {col} (expected yy-mm-dd)")
                            cleaned_row[col] = None
                    else:
                        cleaned_row[col] = val

                if remarks:
                    row_dict['Remarks'] = '\n'.join([f"{i+1}. {msg}" for i, msg in enumerate(remarks)])
                    error_rows.append(row_dict)
                    continue

                # Insert valid rows into DB
                try:
                    values = (1,) + tuple(cleaned_row.get(col) for col in self.table_columns)
                    placeholders = ', '.join(['%s'] * len(values))
                    insert_query = f"""
                        INSERT INTO {self.table_name}
                        (flag, {', '.join(self.table_columns)})
                        VALUES ({placeholders})
                    """
                    conn = get_db_connection()
                    cur = conn.cursor()
                    cur.execute(insert_query, values)
                    conn.commit()
                    cur.close()
                    conn.close()
                    success_rows.append(row.to_dict())
                except Exception as e:
                    print(f"Insert error at row {index}: {e}")
                    row_dict['Remarks'] = f"Insertion error: {str(e)}"
                    error_rows.append(row_dict)

            # Create error file if errors exist
            error_file_url = None
            if error_rows:
                error_df = pd.DataFrame(error_rows)
                error_filename = f"errors_{timestamp}.xlsx"
                error_filepath = os.path.join(ERROR_FOLDER, error_filename)
                error_df.to_excel(error_filepath, index=False)

                wb = load_workbook(error_filepath)
                ws = wb.active
                remarks_col_index = None
                for col_idx, cell in enumerate(ws[1], start=1):
                    if cell.value == 'Remarks':
                        remarks_col_index = col_idx
                        break

                if remarks_col_index:
                    

                    red_font = Font(color="FF0000")
                    wrap_text_alignment = Alignment(wrap_text=True)
                    col_letter = get_column_letter(remarks_col_index)
                    ws.column_dimensions[col_letter].width = 50

                    for row in ws.iter_rows(min_row=2, min_col=remarks_col_index, max_col=remarks_col_index):
                        for cell in row:
                            cell.font = red_font
                            cell.alignment = wrap_text_alignment

                wb.save(error_filepath)
                error_file_url = f"/download_error_file/{error_filename}"

            return {
                "success_count": len(success_rows),
                "error_count": len(error_rows),
                "error_file_url": error_file_url
            }, 200

        except Exception as e:
            import traceback
            print("Exception in upload_excel_with_validation:")
            traceback.print_exc()
            return {"message": f"Error processing file: {str(e)}"}, 500
# Define columns and dynamic date fields
asset_columns = [
    "asset_name", "asset_type", "asset_life_years", "capacity_mw", "commissioned_date",
    "connected_grid", "contract_id", "degradation_rate", "forecast_model", "is_active",
    "last_inspected_on", "layer_assignment", "location", "country",  # ✅ added here
    "market_zone", "metadata_file_url", "next_maintenance_due", "operator_entity",
    "owner_entity", "status"
]

contract_columns = [
    "contract_name", "asset_id", "counterparty_name", "contract_type", "start_date",
    "end_date", "contract_status", "volume_committed_mwh", "volume_committed_type",
    "price_per_mwh", "price_type", "currency", "payment_terms", "delivery_location",
    "country",  # ✅ added here
    "delivery_schedule", "is_renewable", "linked_market", "termination_clause",
    "escalation_clause", "created_by"
]

market_columns = [
    "market_type", "exchange_name", "bidding_entity", "region", "bid_price_per_mwh",
    "bid_volume_mwh", "bid_status", "bid_timestamp", "clearing_price_per_mwh",
    "cleared_volume_mwh", "market_clearing_time", "forecast_type", "forecast_entity",
    "forecasted_demand_mwh", "forecasted_price", "competitor_entity", "competitor_bid_estimate",
    "customer_segment", "tariff_category", "tariff_rate", "rec_position", "rec_trade_intent",
    "marketing_strategy_tag", "communication_channel", "notes", "associated_contract_id",
    "uploaded_bid_document", "is_active", "country"  # ✅ added here
]


date_fields = [
    "commissioned_date", "last_inspected_on", "next_maintenance_due"
]


contract_date_fields = ["start_date", "end_date"]

market_date_fields = [
    "bid_timestamp",
    "market_clearing_time",
    "created_on",
    "updated_on"
]
market_required_fields = [
    "market_entry_id", "market_type", "exchange_name", "bid_timestamp"
]
# Instantiate DataManager for markets
market_manager = DataManager('markets', market_columns, market_date_fields)
market_manager.required_columns = market_required_fields  # Add this attribute dynamically
# Instantiate DataManager for contracts
contract_manager = DataManager('contracts', contract_columns, contract_date_fields)

asset_manager = DataManager('assets', asset_columns, date_fields)

@auth.route('/assets', methods=['GET', 'POST'])
def manage_assets():
    """
    Main endpoint for managing assets.
    Handles both retrieval of all assets (GET) and creation of new assets (POST).
    """
    if request.method == 'GET':
        country = request.args.get("country") or request.headers.get("X-User-Country")
        return asset_manager.fetch_all(country)

    elif request.method == 'POST':
        # POST request - Create a new asset
        # Expects JSON data in the request body containing asset details
        return asset_manager.create_entry(request.json)


@auth.route('/assets/upload', methods=['POST'])
def upload_assets():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    # Call your upload and validation method
    response, status_code = asset_manager.upload_excel_with_validation(file)

    return jsonify(response), status_code


@auth.route('/assets/<asset_id>', methods=['PUT', 'DELETE'])
def modify_asset(asset_id):
    """
    Endpoint for modifying or deleting individual assets.
    The asset_id is passed in the URL path.
    
    PUT - Update an existing asset
    DELETE - Soft-delete an asset (sets flag=0)
    """
    if request.method == 'PUT':
        # PUT request - Update an existing asset
        # Expects JSON data in the request body with fields to update
        return asset_manager.update_entry(asset_id, request.json)
    elif request.method == 'DELETE':
        # DELETE request - Soft-delete an asset
        # Doesn't actually delete, just sets flag=0 to hide it
        return asset_manager.delete_entry(asset_id)
@auth.route('/download_error_file/<filename>', methods=['GET'])
def download_error_file(filename):
    return send_from_directory(ERROR_FOLDER, filename, as_attachment=True)




@auth.route('/contracts', methods=['GET', 'POST'])
def manage_contracts():
    if request.method == 'GET':
        country = request.args.get("country") or request.headers.get("X-User-Country")
        return contract_manager.fetch_all(country)

    elif request.method == 'POST':
        return contract_manager.create_entry(request.json)


@auth.route('/contracts/upload', methods=['POST'])
def upload_contracts():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    response, status_code = contract_manager.upload_excel_with_validation(file)
    return jsonify(response), status_code


@auth.route('/contracts/<int:contract_id>', methods=['PUT', 'DELETE'])
def modify_contract(contract_id):
    if request.method == 'PUT':
        return contract_manager.update_entry(contract_id, request.json)
    elif request.method == 'DELETE':
        # Soft-delete sets flag=0, assumes flag column in contracts table
        try:
            query = "UPDATE contracts SET flag=0 WHERE contract_id=%s"
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute(query, (contract_id,))
            conn.commit()
            cur.close()
            conn.close()
            return jsonify({"message": "Contract soft-deleted successfully (flag set to 0)"})
        except Exception as e:
            print(f"Error in delete contract: {e}")
            return jsonify({"error": str(e)}), 500
# Flask routes for marketing
@auth.route('/markets', methods=['GET', 'POST'])
def manage_markets():
    if request.method == 'GET':
        country = request.args.get("country") or request.headers.get("X-User-Country")
        return market_manager.fetch_all(country)

    elif request.method == 'POST':
        return market_manager.create_entry(request.json)


@auth.route('/markets/upload', methods=['POST'])
def upload_markets():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    response, status_code = market_manager.upload_excel_with_validation(file)
    return jsonify(response), status_code


@auth.route('/markets/<int:market_id>', methods=['PUT', 'DELETE'])
def modify_market(market_id):
    if request.method == 'PUT':
        return market_manager.update_entry(market_id, request.json)
    elif request.method == 'DELETE':
        try:
            query = "UPDATE markets SET flag=0 WHERE market_id=%s"
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute(query, (market_id,))
            conn.commit()
            cur.close()
            conn.close()
            return jsonify({"message": "Market record soft-deleted successfully (flag set to 0)"})
        except Exception as e:
            print(f"Error in delete market: {e}")
            return jsonify({"error": str(e)}), 500
@auth.route('/logs', methods=['GET'])
def get_logs():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM logs ORDER BY modified_on DESC")
    logs = cursor.fetchall()
    return jsonify(logs)

@auth.route('/register', methods=['POST'])
def register():
    raw_data = request.get_json()
    data = sanitize_input(raw_data)  # ✅ Sanitize all input
    employee_name = data.get('employee_name')
    email = data.get('employee_email')
    password = data.get('password')
    country = data.get('country')
    role = data.get('role')         # ✅ new field
    location = data.get('location') # ✅ new field

    if not employee_name or not email or not password or not country or not role:
        return jsonify({'success': False, 'message': 'All fields (name, email, password, country, role) are required'}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        if cursor.fetchone():
            return jsonify({'success': False, 'message': 'Email already exists'}), 409

        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')

        cursor.execute("""
            INSERT INTO users (
                employee_name, email, password, country, role, location,
                login_attempts, locked_until, last_login,
                created_at, updated_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW())
        """, (
            employee_name, email, hashed_password, country, role, location,
            0, None, None
        ))

        conn.commit()
        return jsonify({'success': True, 'message': 'User registered successfully'}), 201

    except Exception as e:
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500

    finally:
        conn.close()
csrf.exempt(register)

# @auth.route('/register', methods=['POST'])
# def register():
#     data = request.get_json()
#     employee_name = data.get('employee_name')
#     email = data.get('employee_email')
#     password = data.get('password')
#     country = data.get('country')  # <-- New

#     if not employee_name or not email or not password or not country:
#         return jsonify({'success': False, 'message': 'Name, email, password, and country are required'}), 400

#     try:
#         conn = get_db_connection()
#         cursor = conn.cursor(dictionary=True)

#         cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
#         if cursor.fetchone():
#             return jsonify({'success': False, 'message': 'Email already exists'}), 409

#         hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')

#         cursor.execute("""
#             INSERT INTO users (
#                 employee_name, email, country, password,
#                 login_attempts, locked_until, last_login,
#                 created_at, updated_at
#             ) VALUES (%s, %s, %s, %s, %s, %s, %s, NOW(), NOW())
#         """, (employee_name, email, country, hashed_password, 0, None, None))

#         conn.commit()
#         return jsonify({'success': True, 'message': 'User registered successfully'}), 201

#     except Exception as e:
#         traceback.print_exc()
#         return jsonify({'success': False, 'message': str(e)}), 500

#     finally:
#         conn.close()
@auth.route('/countries', methods=['GET'])
def get_countries():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id, name FROM countries")
        countries = cursor.fetchall()
        conn.close()
        return jsonify(countries)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
# @auth.route('/countries', methods=['GET'])
# @jwt_required()
# def get_user_country():
#     """
#     Returns the country (or list of countries) assigned to the currently logged-in user.
#     """
#     try:
#         conn = get_db_connection()
#         cursor = conn.cursor(dictionary=True)

#         email = get_jwt_identity()
#         cursor.execute("SELECT country FROM users WHERE email = %s", (email,))
#         user = cursor.fetchone()

#         if not user:
#             return jsonify([])

#         # Optionally fetch country name from countries table if only ID is stored
#         cursor.execute("SELECT id, name FROM countries WHERE name = %s", (user['country'],))
#         country = cursor.fetchone()

#         conn.close()
#         return jsonify([country] if country else [])

#     except Exception as e:
#         return jsonify({'error': str(e)}), 500
    
@auth.route('/countries', methods=['POST'])
def add_country():
    raw_data = request.get_json()
    data = sanitize_input(raw_data)  # ✅ Sanitize all input
    name = data.get('name')

    if not name:
        return jsonify({'success': False, 'message': 'Country name is required'}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Optional: Check if country already exists and active
        cursor.execute("SELECT id FROM countries WHERE LOWER(name) = %s AND flag = 1", (name.lower(),))
        if cursor.fetchone():
            return jsonify({'success': False, 'message': 'Country already exists'}), 409

        cursor.execute("INSERT INTO countries (name, flag) VALUES (%s, %s)", (name, 1))
        conn.commit()

        return jsonify({
            'success': True,
            'message': 'Country added successfully',
            'id': cursor.lastrowid,
            'name': name
        }), 201

    except Exception as e:
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        cursor.close()
        conn.close()
csrf.exempt(add_country)        
        # ✅ Update Country
@auth.route('/countries/<int:country_id>', methods=['PUT'])
def update_country(country_id):
    raw_data = request.get_json()
    data = sanitize_input(raw_data)  # ✅ Sanitize all input
    name = data.get('name')

    if not name:
        return jsonify({'success': False, 'message': 'Country name is required'}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE countries SET name = %s WHERE id = %s AND flag = 1", (name, country_id))
        conn.commit()
        return jsonify({'success': True, 'message': 'Country updated'}), 200
    except Exception as e:
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        cursor.close()
        conn.close()

csrf.exempt(update_country)

# ✅ Delete (Soft Delete) Country
@auth.route('/countries/<int:country_id>', methods=['DELETE'])
def delete_country(country_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE countries SET flag = 0 WHERE id = %s", (country_id,))
        conn.commit()
        return jsonify({'success': True, 'message': 'Country deleted'}), 200
    except Exception as e:
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        cursor.close()
        conn.close()


# ✅ Get all active roles
@auth.route('/roles', methods=['GET'])
def get_roles():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id, name FROM roles WHERE flag = 1")
        roles = cursor.fetchall()
        return jsonify(roles)
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        conn.close()

# ✅ Add a new role
@auth.route('/roles', methods=['POST'])
def add_role():
    raw_data = request.get_json()
    data = sanitize_input(raw_data)  # ✅ Sanitize all input
    name = data.get('name')

    if not name:
        return jsonify({'success': False, 'message': 'Role name is required'}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Check if role already exists
        cursor.execute("SELECT id FROM roles WHERE LOWER(name) = %s AND flag = 1", (name.lower(),))
        if cursor.fetchone():
            return jsonify({'success': False, 'message': 'Role already exists'}), 409

        cursor.execute("INSERT INTO roles (name, flag) VALUES (%s, 1)", (name,))
        conn.commit()

        return jsonify({
            'success': True,
            'message': 'Role added successfully',
            'id': cursor.lastrowid,
            'name': name
        }), 201

    except Exception as e:
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        cursor.close()
        conn.close()
csrf.exempt(add_role)
# ✅ Update existing role
@auth.route('/roles/<int:role_id>', methods=['PUT'])
def update_role(role_id):
    raw_data = request.get_json()
    data = sanitize_input(raw_data)  # ✅ Sanitize all input
    name = data.get('name')

    if not name:
        return jsonify({'success': False, 'message': 'Role name is required'}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE roles SET name = %s WHERE id = %s AND flag = 1", (name, role_id))
        conn.commit()
        return jsonify({'success': True, 'message': 'Role updated successfully'}), 200
    except Exception as e:
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        cursor.close()
        conn.close()
csrf.exempt(update_role)
# ✅ Soft delete a role
@auth.route('/roles/<int:role_id>', methods=['DELETE'])
def delete_role(role_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE roles SET flag = 0 WHERE id = %s", (role_id,))
        conn.commit()
        return jsonify({'success': True, 'message': 'Role deleted successfully'}), 200
    except Exception as e:
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        cursor.close()
        conn.close()
csrf.exempt(delete_role)
# ===================
# ✅ Login Route
# ===================



@auth.route('/login', methods=['POST'])
def login():
    raw_data = request.get_json()
    data = sanitize_input(raw_data)  # ✅ Sanitize all inputs at once

    email = data.get('email')
    password = data.get('password')

    if not email or not password:
        return jsonify({'success': False, 'message': 'Email and password required'}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user_data = cursor.fetchone()

        if not user_data:
            return jsonify({'success': False, 'message': 'Invalid email or password'}), 401

        if user_data['locked_until'] and user_data['locked_until'] > datetime.now():
            remaining = (user_data['locked_until'] - datetime.now()).seconds // 60
            return jsonify({'success': False, 'message': f'Account locked. Try again in {remaining} minutes.'}), 423

        if bcrypt.check_password_hash(user_data['password'], password):
            cursor.execute("""
                UPDATE users SET login_attempts = 0, locked_until = NULL, last_login = NOW()
                WHERE id = %s
            """, (user_data['id'],))

            cursor.execute("""
                INSERT INTO login_history (user_id, ip_address, login_time, created_at, status)
                VALUES (%s, %s, NOW(), NOW(), 1)
            """, (user_data['id'], request.remote_addr))

            conn.commit()

            session['employee_name'] = user_data.get('employee_name') or user_data.get('full_name') or "unknown"
            session['user_id'] = user_data['id']

            payload = {
                "user_id": user_data['id'],
                "email": user_data['email'],
                "exp": datetime.utcnow() + timedelta(hours=2)
            }
            token = jwt.encode(payload, SECRET_KEY, algorithm="HS256")

            return jsonify({
                'success': True,
                'message': 'Login successful',
                'token': token,
                'user_id': user_data.get("id"),
                'employee_name': session['employee_name'],
                "country": user_data.get("country"),
                'full_name': session['employee_name'],
                'role_name': user_data.get('role'),
                'location': user_data.get("location")
            }), 200

        else:
            new_attempts = user_data['login_attempts'] + 1
            locked_until = datetime.now() + timedelta(minutes=5) if new_attempts >= 3 else None

            cursor.execute("""
                UPDATE users SET login_attempts = %s, locked_until = %s WHERE id = %s
            """, (new_attempts, locked_until, user_data['id']))

            conn.commit()

            if new_attempts >= 3:
                return jsonify({'success': False, 'message': 'Account locked for 5 minutes'}), 423
            else:
                return jsonify({'success': False, 'message': f'Invalid password. {3 - new_attempts} attempts remaining.'}), 401

    except Exception as e:
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500

    finally:
        conn.close()

# ✅ Exempt this route from CSRF check
csrf.exempt(login)

# ===================
# ✅ Logout Route
# ===================
@auth.route('/logout', methods=['POST'])
def logout():
    if current_user.is_authenticated:
        conn = get_db_connection()
        cursor = conn.cursor()

        try:
            cursor.execute("""
                UPDATE login_history
                SET logout_time = NOW(), status = 0
                WHERE id = (
                    SELECT id FROM (
                        SELECT id FROM login_history
                        WHERE user_id = %s AND logout_time IS NULL
                        ORDER BY login_time DESC
                        LIMIT 1
                    ) AS subquery
                )
            """, (current_user.id,))
            conn.commit()

            if cursor.rowcount == 0:
                return jsonify({'success': False, 'message': 'No active session found for user'}), 400

        except Exception as e:
            conn.rollback()
            return jsonify({'success': False, 'message': 'Logout failed', 'error': str(e)}), 500

        finally:
            conn.close()

        logout_user()

    return jsonify({'success': True, 'message': 'Logged out successfully'}), 200



@auth.route('/Role/get_users', methods=['GET'])
def get_users():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id, employee_name, email, country, role, location, last_login, created_at FROM users WHERE flag = 1")

        users = cursor.fetchall()
        conn.close()

        return jsonify({'success': True, 'results': users}) if users else jsonify({'success': False, 'message': 'No users found'}), 200

    except Exception as e:
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500

@auth.route('/Role/get_user', methods=['GET'])
def get_user_by_id():
    try:
        user_id = request.args.get('id')
        if not user_id:
            return jsonify({'success': False, 'message': 'User ID is required'}), 400

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT id, employee_name, email, country, role, location FROM users WHERE id = %s", (user_id,))
        user = cursor.fetchone()
        conn.close()

        if user:
            return jsonify({'success': True, 'user': user}), 200
        else:
            return jsonify({'success': False, 'message': 'User not found'}), 404

    except Exception as e:
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500


@auth.route('/Role/delete', methods=['DELETE'])
def delete_user():
    try:
        user_id = request.args.get('id')
        if not user_id:
            return jsonify({'success': False, 'message': 'User ID is required'}), 400

        conn = get_db_connection()
        cursor = conn.cursor()

        # Soft delete by setting flag to 0
        cursor.execute("UPDATE users SET flag = 0 WHERE id = %s", (user_id,))
        conn.commit()
        affected_rows = cursor.rowcount
        conn.close()

        if affected_rows == 0:
            return jsonify({'success': False, 'message': 'User not found'}), 404

        return jsonify({'success': True, 'message': 'User soft-deleted successfully'}), 200

    except Exception as e:
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500
csrf.exempt(delete_user)
@auth.route('/Role/update', methods=['PUT'])
def update_user():
    raw_data = request.get_json()
    data = sanitize_input(raw_data)  # ✅ Sanitize all input
    user_id = data.get('id')
    employee_name = data.get('employee_name')
    email = data.get('employee_email')
    password = data.get('password')
    country = data.get('country')
    role = data.get('role')
    location = data.get('location')

    if not user_id or not employee_name or not email or not country:
        return jsonify({'success': False, 'message': 'ID, name, email, and country are required'}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        if password:
            hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
            cursor.execute("""
                UPDATE users
                SET employee_name=%s, email=%s, password=%s, country=%s, role=%s, location=%s, updated_at=NOW()
                WHERE id=%s
            """, (employee_name, email, hashed_password, country, role, location, user_id))
        else:
            cursor.execute("""
                UPDATE users
                SET employee_name=%s, email=%s, country=%s, role=%s, location=%s, updated_at=NOW()
                WHERE id=%s
            """, (employee_name, email, country, role, location, user_id))

        conn.commit()
        return jsonify({'success': True, 'message': 'User updated successfully'})

    except Exception as e:
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)}), 500

    finally:
        conn.close()
csrf.exempt(update_user)
@auth.route('/user/profile', methods=['GET'])
def get_user_profile():
    user_id = request.args.get('id')  # or get from token if implemented

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("""
            SELECT 
                id, employee_name, email, country, location, role,
                CONVERT_TZ(NOW(), '+00:00', '+05:30') as current_time_ist
            FROM users
            WHERE id = %s AND flag = 1
        """, (user_id,))
        user = cursor.fetchone()
        conn.close()

        if not user:
            return jsonify({'success': False, 'message': 'User not found'}), 404

        return jsonify({'success': True, 'data': user}), 200

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


# =======================
# ✅ Save Dashboard
# =======================
def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        auth_header = request.headers.get('Authorization', None)
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header[7:]
        
        if not token:
            return jsonify({'success': False, 'message': 'Token is missing!'}), 401
        
        try:
            data = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
            user_id = data.get('user_id') or data.get('user_id')  # Adjust key if needed
            if not user_id:
                return jsonify({'success': False, 'message': 'Invalid token payload!'}), 401
            
            # Load user from DB or session here — for example:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
            user = cursor.fetchone()
            conn.close()
            
            if not user:
                return jsonify({'success': False, 'message': 'User not found!'}), 401
            
            # Store user info in flask.g to access inside your route
            g.current_user = user

        except jwt.ExpiredSignatureError:
            return jsonify({'success': False, 'message': 'Token expired!'}), 401
        except jwt.InvalidTokenError as e:
            return jsonify({'success': False, 'message': 'Invalid token!', 'error': str(e)}), 401
        except Exception as e:
            return jsonify({'success': False, 'message': 'Token verification failed', 'error': str(e)}), 401

        return f(*args, **kwargs)
    return decorated


@auth.route('/dashboard/save', methods=['POST'])
@token_required
def save_dashboard():
    try:
        data = request.get_json()
         
        
        charts = data.get('charts')
        layout = data.get('layout')
         
        assert isinstance(charts, list), "charts should be a list"
        assert isinstance(layout, list), "layout should be a list"

        # Then:
        json.dumps(charts)  # correct
        if not charts or not layout:
            return jsonify({'success': False, 'message': 'Charts and layout data are required'}), 400

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # Use g.current_user['id'] since we set user info in the decorator
        user_id = g.current_user['id']

        cursor.execute("SELECT id FROM user_dashboards WHERE user_id = %s", (user_id,))
        existing = cursor.fetchone()

        if existing:
            cursor.execute("""
                UPDATE user_dashboards 
                SET chart_data = %s, layout_data = %s, updated_at = NOW()
                WHERE user_id = %s
            """, (json.dumps(charts), json.dumps(layout), user_id))
        else:
            cursor.execute("""
                INSERT INTO user_dashboards (user_id, chart_data, layout_data)
                VALUES (%s, %s, %s)
            """, (user_id, json.dumps(charts), json.dumps(layout)))

        conn.commit()
        return jsonify({'success': True, 'message': 'Dashboard saved successfully'}), 200

    except Exception as e:
        traceback.print_exc()
        return jsonify({'success': False, 'message': 'Failed to save dashboard', 'error': str(e)}), 500

    finally:
        conn.close()
csrf.exempt(save_dashboard)
@auth.route('/dashboard/load', methods=['GET'])
@token_required
def load_dashboard():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        user_id = g.current_user['id']

        cursor.execute("SELECT chart_data, layout_data FROM user_dashboards WHERE user_id = %s", (user_id,))
        dashboard = cursor.fetchone()

        if not dashboard:
            # Return empty/default dashboard if none saved yet
            return jsonify({'success': True, 'charts': [], 'layout': []}), 200

        charts = json.loads(dashboard['chart_data'])
        layout = json.loads(dashboard['layout_data'])

        return jsonify({'success': True, 'charts': charts, 'layout': layout}), 200

    except Exception as e:
        traceback.print_exc()
        return jsonify({'success': False, 'message': 'Failed to load dashboard', 'error': str(e)}), 500

    finally:
        conn.close()
