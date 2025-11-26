from flask import Flask, render_template, request, redirect, url_for, send_file
import sqlite3
import os
import xml.etree.ElementTree as ET
from xml.dom import minidom
import io
import json

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "products.db")

app = Flask(__name__)
app.config['SECRET_KEY'] = 'change-me-if-needed'

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS product (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        price REAL NOT NULL
    )
    """)
    conn.commit()
    conn.close()

init_db()

# ---------------- CRUD ----------------
@app.route('/')
def index():
    conn = get_db_connection()
    products = conn.execute("SELECT * FROM product ORDER BY id").fetchall()
    conn.close()
    return render_template('index.html', products=products)

@app.route('/add', methods=['POST'])
def add():
    name = request.form.get('name', '').strip()
    price = request.form.get('price', '0').strip()
    try:
        price = float(price)
    except:
        price = 0.0
    if name:
        conn = get_db_connection()
        conn.execute("INSERT INTO product (name, price) VALUES (?, ?)", (name, price))
        conn.commit()
        conn.close()
    return redirect(url_for('index'))

@app.route('/edit/<int:product_id>', methods=['GET','POST'])
def edit(product_id):
    conn = get_db_connection()
    cur = conn.cursor()
    if request.method == 'POST':
        name = request.form.get('name','').strip()
        price = request.form.get('price','0').strip()
        try:
            price = float(price)
        except:
            price = 0.0
        cur.execute("UPDATE product SET name=?, price=? WHERE id=?", (name, price, product_id))
        conn.commit()
        conn.close()
        return redirect(url_for('index'))
    product = conn.execute("SELECT * FROM product WHERE id=?", (product_id,)).fetchone()
    conn.close()
    if product is None:
        return redirect(url_for('index'))
    return render_template('edit.html', product=product)

@app.route('/delete/<int:product_id>', methods=['GET'])
def delete(product_id):
    conn = get_db_connection()
    conn.execute("DELETE FROM product WHERE id=?", (product_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('index'))

# ---------------- XML / Reports ----------------
def products_to_list():
    conn = get_db_connection()
    rows = conn.execute("SELECT id, name, price FROM product ORDER BY id").fetchall()
    conn.close()
    return [dict(id=row['id'], name=row['name'], price=float(row['price'])) for row in rows]

def dict_list_to_xml(dict_list, root_name='products', item_name='product'):
    root = ET.Element(root_name)
    for d in dict_list:
        item = ET.SubElement(root, item_name)
        for k, v in d.items():
            child = ET.SubElement(item, k)
            child.text = str(v)
    # pretty print
    rough = ET.tostring(root, 'utf-8')
    reparsed = minidom.parseString(rough)
    return reparsed.toprettyxml(indent="  ")

@app.route('/xml')
def xml_view():
    products = products_to_list()
    xml_str = dict_list_to_xml(products)
    return render_template('xml.html', xml_content=xml_str)

@app.route('/xml_tree')
def xml_tree_view():
    # show tree as nested list
    products = products_to_list()
    xml_str = dict_list_to_xml(products)
    # parse to element for traversal
    root = ET.fromstring(xml_str)
    # build a simple nested Python structure
    def node_to_dict(node):
        children = []
        for c in node:
            children.append({c.tag: node_to_dict(c) if list(c) else c.text})
        return children or node.text
    # but we can just render from products list in template
    return render_template('xml_tree.html', products=products)

@app.route('/xml_stats')
def xml_stats():
    products = products_to_list()
    total = sum(p['price'] for p in products)
    # avoid division by zero
    stats = []
    for p in products:
        percent = (p['price'] / total * 100) if total > 0 else 0
        stats.append({
            'id': p['id'],
            'name': p['name'],
            'price': p['price'],
            'percent': round(percent, 2)
        })
    return render_template('xml_stats.html', total=round(total,2), stats=stats)

@app.route('/download_xml')
def download_xml():
    products = products_to_list()
    xml_str = dict_list_to_xml(products)
    buf = io.BytesIO()
    buf.write(xml_str.encode('utf-8'))
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name='products.xml', mimetype='application/xml')

# Optional: endpoint that accepts JSON and returns XML (simple)
@app.route('/json_to_xml', methods=['POST'])
def json_to_xml_endpoint():
    try:
        payload = request.get_json(force=True)
    except:
        return {"error": "invalid json"}, 400
    # expect list of dicts
    if isinstance(payload, dict):
        # convert single dict to list
        payload = [payload]
    xml_str = dict_list_to_xml(payload)
    return app.response_class(xml_str, mimetype='application/xml')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=True)
