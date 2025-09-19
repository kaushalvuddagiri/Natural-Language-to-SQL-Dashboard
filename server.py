from flask import Flask, jsonify, request, render_template, send_from_directory
from flask_cors import CORS
import sqlite3
import os
import json
from datetime import datetime

app = Flask(__name__, template_folder='templates')
CORS(app)  # Enable CORS for all routes

# Ensure the templates directory exists
os.makedirs('templates', exist_ok=True)

# Database schema information for the LLM
DATABASE_SCHEMA = """
Table: customers
- id (TEXT): Unique identifier for the customer
- name (TEXT): Customer's name
- email (TEXT): Customer's email
- city (TEXT): Customer's city
- signup_date (TEXT): Date when the customer signed up (YYYY-MM-DD)

Table: products
- id (TEXT): Unique identifier for the product
- name (TEXT): Product name
- category (TEXT): Product category
- price (REAL): Product price
- stock (INTEGER): Available stock quantity

Table: orders
- id (INTEGER): Unique identifier for the order
- order_number (TEXT): Order number
- customer_id (TEXT): Foreign key to customers.id
- product_id (TEXT): Foreign key to products.id
- quantity (INTEGER): Quantity ordered
- order_date (TEXT): Date of the order (MM/DD/YYYY HH:MM)
- total (REAL): Total amount for the order

Table: sales
- id (INTEGER): Unique identifier for the sale
- order_id (TEXT): Foreign key to orders.id
- revenue (REAL): Revenue from the sale
- profit_margin (REAL): Profit margin percentage
- sales_date (TEXT): Date of the sale (YYYY-MM-DD)
"""

# Removed Hugging Face API integration

def get_db_connection():
    conn = sqlite3.connect('ecommerce.db')
    conn.row_factory = sqlite3.Row  # This enables name-based access to columns
    return conn

@app.route('/api/query', methods=['POST'])
def handle_query():
    data = request.json
    question = data.get('question', '').strip()
    
    if not question:
        return jsonify({'error': 'Question cannot be empty'}), 400
    
    try:
        # Map questions to predefined SQL queries
        question_lower = question.lower()
        
        # Default values
        sql_query = ""
        chart_type = 'bar'
        
        # Map questions to SQL queries
        if 'revenue by month' in question_lower:
            sql_query = """
                SELECT 
                    strftime('%Y-%m', order_date) as month,
                    SUM(total) as total_revenue
                FROM orders
                GROUP BY strftime('%Y-%m', order_date)
                ORDER BY month
            """
            chart_type = 'line'
            
        elif 'top selling products' in question_lower or 'best selling' in question_lower:
            sql_query = """
                SELECT 
                    p.name as product_name,
                    SUM(o.quantity) as total_quantity
                FROM orders o
                JOIN products p ON o.product_id = p.id
                GROUP BY p.name
                ORDER BY total_quantity DESC
                LIMIT 10
            """
            chart_type = 'bar'
            
        elif 'customer distribution' in question_lower or 'customers by city' in question_lower:
            sql_query = """
                SELECT 
                    city,
                    COUNT(DISTINCT id) as customer_count
                FROM customers
                GROUP BY city
                ORDER BY customer_count DESC
                LIMIT 10
            """
            chart_type = 'pie'
            
        else:
            # Default query if no match is found
            sql_query = """
                SELECT 
                    strftime('%Y-%m', order_date) as month,
                    SUM(total) as total_revenue
                FROM orders
                GROUP BY strftime('%Y-%m', order_date)
                ORDER BY month
            """
            chart_type = 'line'
        
        # Execute the SQL query
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(sql_query)
        
        # Get column names and data
        columns = [description[0] for description in cursor.description]
        rows = cursor.fetchall()
        
        # Convert rows to list of dictionaries
        results = []
        for row in rows:
            results.append(dict(zip(columns, row)))
        
        conn.close()
        
        # Generate a chart title based on the query
        chart_title = question[0].upper() + question[1:]
        if not chart_title.endswith('?'):
            chart_title += '?'
        
        return jsonify({
            'results': results,
            'sqlQuery': sql_query,
            'chartType': chart_type,
            'chartTitle': chart_title,
            'success': True
        })
        
    except Exception as e:
        return jsonify({
            'error': f'Error processing your request: {str(e)}',
            'success': False
        }), 400

@app.route('/api/kpis', methods=['GET'])
def get_kpis():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Total Revenue
        cursor.execute("SELECT SUM(total) as total_revenue FROM orders")
        total_revenue = cursor.fetchone()['total_revenue'] or 0
        
        # Total Orders
        cursor.execute("SELECT COUNT(DISTINCT order_number) as total_orders FROM orders")
        total_orders = cursor.fetchone()['total_orders'] or 0
        
        # Total Customers
        cursor.execute("SELECT COUNT(DISTINCT customer_id) as total_customers FROM orders")
        total_customers = cursor.fetchone()['total_customers'] or 0
        
        # Average Order Value
        avg_order_value = total_revenue / total_orders if total_orders > 0 else 0
        
        conn.close()
        
        return jsonify({
            'totalRevenue': round(total_revenue, 2),
            'totalOrders': total_orders,
            'totalCustomers': total_customers,
            'avgOrderValue': round(avg_order_value, 2)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/')
def index():
    return render_template('index.html')

if __name__ == '__main__':
    # Create the database if it doesn't exist
    if not os.path.exists('ecommerce.db'):
        print("Database not found. Make sure to run app2.py first to create the database.")
    app.run(debug=True, port=5000)
