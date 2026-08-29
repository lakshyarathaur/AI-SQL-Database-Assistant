"""
setup_database.py

Creates a small sample SQLite database (company.db) so the AI SQL
Database Assistant has something realistic to query.

Run this once before starting the assistant:
    python setup_database.py
"""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "company.db"

SCHEMA = """
CREATE TABLE departments (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    location TEXT NOT NULL
);

CREATE TABLE employees (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    department_id INTEGER NOT NULL,
    role TEXT NOT NULL,
    salary INTEGER NOT NULL,
    hire_date TEXT NOT NULL,
    FOREIGN KEY (department_id) REFERENCES departments(id)
);

CREATE TABLE projects (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    department_id INTEGER NOT NULL,
    budget INTEGER NOT NULL,
    status TEXT NOT NULL,
    FOREIGN KEY (department_id) REFERENCES departments(id)
);

CREATE TABLE employee_projects (
    employee_id INTEGER NOT NULL,
    project_id INTEGER NOT NULL,
    role_on_project TEXT NOT NULL,
    FOREIGN KEY (employee_id) REFERENCES employees(id),
    FOREIGN KEY (project_id) REFERENCES projects(id)
);
"""

DEPARTMENTS = [
    (1, "Engineering", "Hyderabad"),
    (2, "Sales", "Mumbai"),
    (3, "Marketing", "Bengaluru"),
    (4, "Human Resources", "Delhi"),
    (5, "Finance", "Pune"),
]

EMPLOYEES = [
    (1, "Ananya Rao", 1, "Software Engineer", 850000, "2022-03-14"),
    (2, "Rohan Mehta", 1, "Senior Software Engineer", 1450000, "2019-07-01"),
    (3, "Priya Nair", 1, "QA Engineer", 700000, "2023-01-10"),
    (4, "Karan Malhotra", 1, "Engineering Manager", 2100000, "2017-11-20"),
    (5, "Sneha Iyer", 2, "Sales Executive", 600000, "2021-05-18"),
    (6, "Vikram Singh", 2, "Sales Manager", 1600000, "2018-02-25"),
    (7, "Divya Shah", 3, "Marketing Analyst", 650000, "2022-09-05"),
    (8, "Arjun Kapoor", 3, "Marketing Manager", 1500000, "2020-06-15"),
    (9, "Neha Gupta", 4, "HR Executive", 550000, "2023-04-01"),
    (10, "Aditya Kumar", 4, "HR Manager", 1400000, "2019-10-11"),
    (11, "Ishita Desai", 5, "Financial Analyst", 750000, "2021-08-30"),
    (12, "Rahul Verma", 5, "Finance Manager", 1750000, "2016-12-01"),
    (13, "Meera Pillai", 1, "Software Engineer", 900000, "2023-06-19"),
    (14, "Sanjay Reddy", 1, "DevOps Engineer", 1100000, "2020-01-22"),
    (15, "Pooja Joshi", 2, "Sales Executive", 620000, "2022-11-07"),
]

PROJECTS = [
    (1, "Customer Portal Revamp", 1, 4500000, "In Progress"),
    (2, "Mobile App Launch", 1, 6000000, "In Progress"),
    (3, "Q3 Sales Campaign", 2, 1200000, "Completed"),
    (4, "Brand Refresh", 3, 2000000, "In Progress"),
    (5, "HR Self-Service Portal", 4, 900000, "Planning"),
    (6, "Internal Audit Automation", 5, 1500000, "Completed"),
]

EMPLOYEE_PROJECTS = [
    (1, 1, "Developer"),
    (2, 1, "Tech Lead"),
    (3, 1, "QA"),
    (13, 2, "Developer"),
    (14, 2, "DevOps"),
    (4, 2, "Manager"),
    (5, 3, "Sales Rep"),
    (6, 3, "Manager"),
    (7, 4, "Analyst"),
    (8, 4, "Manager"),
    (9, 5, "Coordinator"),
    (11, 6, "Analyst"),
    (12, 6, "Manager"),
]


def main():
    if DB_PATH.exists():
        DB_PATH.unlink()  # start fresh every time this script runs

    con = sqlite3.connect(DB_PATH)
    try:
        cursor = con.cursor()
        cursor.executescript(SCHEMA)
        cursor.executemany("INSERT INTO departments VALUES (?, ?, ?)", DEPARTMENTS)
        cursor.executemany(
            "INSERT INTO employees VALUES (?, ?, ?, ?, ?, ?)", EMPLOYEES
        )
        cursor.executemany("INSERT INTO projects VALUES (?, ?, ?, ?, ?)", PROJECTS)
        cursor.executemany(
            "INSERT INTO employee_projects VALUES (?, ?, ?)", EMPLOYEE_PROJECTS
        )
        con.commit()
        print(f"Created {DB_PATH} with {len(DEPARTMENTS)} departments, "
              f"{len(EMPLOYEES)} employees, {len(PROJECTS)} projects.")
    finally:
        con.close()


if __name__ == "__main__":
    main()
