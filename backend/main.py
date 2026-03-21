from fastapi import FastAPI
import sqlite3

app = FastAPI()

conn = sqlite3.connect("food.db", check_same_thread=False)
cursor = conn.cursor()

# Create tables
cursor.execute("""
CREATE TABLE IF NOT EXISTS food (
    id INTEGER PRIMARY KEY,
    name TEXT,
    quantity TEXT,
    location TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS requests (
    id INTEGER PRIMARY KEY,
    food_name TEXT,
    user_name TEXT
)
""")

conn.commit()

@app.get("/")
def home():
    return {"message": "API running"}

@app.post("/add_food")
def add_food(name: str, quantity: str, location: str):
    cursor.execute(
        "INSERT INTO food (name, quantity, location) VALUES (?, ?, ?)",
        (name, quantity, location)
    )
    conn.commit()
    return {"message": "Food added"}

@app.get("/food_list")
def get_food():
    cursor.execute("SELECT * FROM food")
    return cursor.fetchall()

@app.post("/request_food")
def request_food(food_name: str, user_name: str):
    cursor.execute(
        "INSERT INTO requests (food_name, user_name) VALUES (?, ?)",
        (food_name, user_name)
    )
    conn.commit()
    return {"message": "Request sent"}