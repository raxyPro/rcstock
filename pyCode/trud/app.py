from flask import Flask, request, jsonify
import mysql.connector
from flask_cors import CORS  


app = Flask(__name__)
CORS(app)  # This will allow all domains by default  

# Database Configuration
db_config = {
    "host": "localhost",
    "user": "root",
    "password": "512",
    "database": "stockdata"
}

def get_db_connection():
    return mysql.connector.connect(**db_config)

@app.route('/save_client', methods=['POST'])
def save_client():
    data = request.json
    required_fields = ["full_name", "dob", "name_of_poa"]
    
    # Validate required fields
    for field in required_fields:
        if field not in data or not data[field]:
            return jsonify({"error": f"{field} is required"}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        sql = """
            INSERT INTO clients (full_name, dob, nationality, gender, residential_status, 
                                 assign_poa, name_of_poa, phone_number, mobile_number, 
                                 email_address, id_verified)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        values = (
            data["full_name"], data["dob"], data.get("nationality"), data.get("gender"),
            data.get("residential_status"), data.get("assign_poa", False), data["name_of_poa"],
            data.get("phone_number"), data.get("mobile_number"), data.get("email_address"),
            data.get("id_verified", False)
        )
        
        cursor.execute(sql, values)
        conn.commit()
        cursor.close()
        conn.close()
        
        return jsonify({"message": "Client saved successfully"}), 201

    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True)
