# Beverage Wholesaling System

## 📌 Brief Description
The **Beverage Wholesaling System** is a web-based application designed to streamline the operations of a beverage distribution business. Based on the provided use case, the system manages customer orders, tracks sales performance, monitors inventory, and handles supplier replenishment based on sales trends and the availability of empty bottles (empties).

### **Key Features:**
*   **Order Management:** Customers can place orders and choose between GCash or Cash on Delivery (COD).
*   **Inventory Tracking:** Automatically updates stock levels and records sales data after successful transactions.
*   **Sales & Empties Monitoring:** Helps admins track high-demand products and available empty bottles to determine restocking needs.
*   **Supplier Restocking:** Facilitates communication with specific supplier agents (e.g., Coke, Pepsi, RC, Beer) for brand-specific restocking.
*   **Role-Based Access:** Features distinct roles for **Customers**, **Admins/Staff**, and **Supplier Agents**.
*   **Requisitions & Purchase Orders:** Internal tools for managing branch requisitions and formal purchase orders.

---

## 🛠️ Tech Stack
*   **Backend:** Python (Django Framework)
*   **Database:** SQLite3 (Default Development Database)
*   **Frontend:** HTML, CSS (Django Templates)
*   **Python Version:** 3.13 (based on the compiled `.pyc` files)

---

## 🚀 How to Set Up the Project

Follow these steps to run the project locally on your machine.

### **1. Prerequisites**
Make sure you have the following installed on your system:
*   [Python](https://www.python.org/downloads/) (Version 3.10 or higher is recommended, though the project was compiled with 3.13)
*   [Git](https://git-scm.com/) (optional, if you are cloning the repository)

### **2. Clone or Extract the Project**
If you received this as a zip file, extract it. If it is in a Git repository, clone it and navigate to the project root.
Open your terminal/command prompt and go to the directory containing `manage.py`:
```bash
cd System/main
```

### **3. Create a Virtual Environment**
It is highly recommended to use a virtual environment to manage dependencies.
*   **Windows:**
    ```bash
    python -m venv venv
    venv\Scripts\activate
    ```
*   **macOS/Linux:**
    ```bash
    python3 -m venv venv
    source venv/bin/activate
    ```

### **4. Install Dependencies**
Since a `requirements.txt` is not included in the structure, install Django directly:
```bash
pip install django
```
*(Note: If you add other libraries later, you can generate a requirements file using `pip freeze > requirements.txt`)*

### **5. Apply Database Migrations**
The project uses SQLite. You need to apply the existing migrations to set up your database tables. Run the following command:
```bash
python manage.py migrate
```

### **6. Create a Superuser (Admin Account)**
To access the Django Admin panel and manage the system data (Products, Branches, Orders, etc.), create an admin account:
```bash
python manage.py createsuperuser
```
*Follow the prompts to enter a username, email (optional), and password.*

### **7. Run the Development Server**
Start the local server by running:
```bash
python manage.py runserver
```

### **8. Access the Application**
*   **Main Application:** Open your web browser and go to `http://127.0.0.1:8000/`
*   **Admin Dashboard:** Go to `http://127.0.0.1:8000/admin/` and log in using the superuser credentials you just created.

---

## 📂 Project Structure Overview
*   `manage.py` - Django's command-line utility.
*   `main/` - The main project configuration folder (settings, URLs, WSGI).
*   `beverage_wholesaling/` - The core Django app containing:
    *   `models.py` - Database schemas (Products, Branches, Requisitions, Purchase Orders).
    *   `views.py` - Business logic.
    *   `forms.py` - Data entry forms.
    *   `templates/` - HTML files for the user interface.
*   `db.sqlite3` - The default database file.
